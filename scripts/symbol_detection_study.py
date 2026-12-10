"""How well does the blind symbol finder hold up on damaged pictures? (phase 6, ADR-057)

Usage:  uv run python scripts/symbol_detection_study.py [--labels 8] [--out DIR]

Renders baseline labels of the CVC-7020 family, damages the pictures (blur, noise, turn, shrink,
JPEG, all together), and asks `labeltwin.verification.symbol_find` which symbols it sees. Truth is
what the renderer placed. Reports per damage: recall (right symbol, right place), wrong symbol at a
true place, false hits per label, and the time. A second control blanks each symbol out and checks
the finder stops reporting it. Pictures are SIMULATED damage of our own exports, not photos.
"""

import argparse
import io
import json
import math
import random
import sys
import time
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from labeltwin.authoring.render import PREVIEW_DPI, render_label
from labeltwin.authoring.slots import plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import DATA_DIR, load_dataset
from labeltwin.verification.symbol_find import MIN_SCORE, Hit, find

OUT = DATA_DIR.parent / "artifacts" / "symbol_detection"
DESKEW = (
    True  # --no-deskew reproduces the finder as it was on 9 Dec, for a like-for-like comparison
)
SKU = "CVC-7020-15-1L"
VARIANTS = [
    ("unit", "US", "en"),
    ("unit", "EU", "de"),
    ("shelf", "EU", "fr"),
    ("shelf", "US", "en"),
    ("unit", "EU", "en"),
    ("shelf", "EU", "de"),
    ("unit", "EU", "fr"),
    ("shelf", "EU", "en"),
]
PT_TO_PX = PREVIEW_DPI / 72


Truth = list[tuple[str, tuple[float, float, float, float]]]  # symbol key, box in px


def labels(n: int) -> list[tuple[str, Image.Image, Truth]]:
    ds = load_dataset()
    rev = ds.baseline.revision
    out = []
    for pack, market, lang in VARIANTS[:n]:
        ctx = VariantContext(SKU, pack, market, lang)
        compiled = compile_variant(ds.family, rev, ctx, RuleSet.active(ds.rules), date(2026, 12, 9))
        plan = plan_variant(ds, ds.family, compiled, ds.family.fact_view(SKU, rev, pack))
        rendered = render_label(plan, ds.templates[pack])
        by_key = {s.element_key: s for s in plan.slots}
        truth: Truth = []
        for p in rendered.layout.placed:
            slot = by_key.get(p.element_key)
            if p.symbol_bbox and slot and slot.symbol_key:
                x0, t, x1, b = (v * PT_TO_PX for v in p.symbol_bbox)
                truth.append((slot.symbol_key, (x0, t, x1, b)))
        image = Image.open(io.BytesIO(rendered.png)).convert("RGB")
        out.append((f"{pack}:{market}-{lang}", image, truth))
    return out


def rotate_box(box: tuple[float, ...], angle: float, size: tuple[int, int]) -> tuple[float, ...]:
    """Centre of a box after PIL's counter-clockwise rotation about the picture centre."""
    cx, cy = size[0] / 2, size[1] / 2
    x, y = (box[0] + box[2]) / 2 - cx, (box[1] + box[3]) / 2 - cy
    a = math.radians(angle)
    nx, ny = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
    w, h = box[2] - box[0], box[3] - box[1]
    return (cx + nx - w / 2, cy + ny - h / 2, cx + nx + w / 2, cy + ny + h / 2)


def noisy(img: Image.Image, sigma: float, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    a = np.asarray(img, dtype=np.float64) + rng.normal(0, sigma, (img.height, img.width, 3))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def jpeg(img: Image.Image, quality: int) -> Image.Image:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


# name -> (damage function, rotation angle it applies, scale it applies)
def damages() -> dict[str, tuple[Any, float, float]]:
    def rot(img: Image.Image, a: float) -> Image.Image:
        return img.rotate(a, resample=Image.Resampling.BICUBIC, fillcolor=(255, 255, 255))

    def shrink(img: Image.Image, k: float) -> Image.Image:
        return img.resize((round(img.width * k), round(img.height * k)), Image.Resampling.BILINEAR)

    return {
        "clean": (lambda i: i, 0.0, 1.0),
        "blur 1.5 px": (lambda i: i.filter(ImageFilter.GaussianBlur(1.5)), 0.0, 1.0),
        "noise (sd 25)": (lambda i: noisy(i, 25, 1), 0.0, 1.0),
        "turned 3 degrees": (lambda i: rot(i, 3), 3.0, 1.0),
        # added 10 Dec 2026 with the deskew step; the rows above are unchanged
        "turned -5 degrees": (lambda i: rot(i, -5), -5.0, 1.0),
        "turned 8 degrees": (lambda i: rot(i, 8), 8.0, 1.0),
        "shrunk to 40%": (lambda i: shrink(i, 0.4), 0.0, 0.4),
        "JPEG quality 30": (lambda i: jpeg(i, 30), 0.0, 1.0),
        "all together": (
            lambda i: jpeg(noisy(rot(i, 2).filter(ImageFilter.GaussianBlur(1.0)), 15, 2), 45),
            2.0,
            1.0,
        ),
    }


def score(
    hits: list[Hit], truth: Truth, size: tuple[int, int], angle: float, k: float
) -> dict[str, int]:
    w, h = size
    found = wrong = 0
    used: set[int] = set()
    for key, box in truth:
        tb = (
            tuple(v * k for v in rotate_box(box, angle, (round(w / k), round(h / k))))
            if k != 1
            else rotate_box(box, angle, size)
        )
        cx, cy = (tb[0] + tb[2]) / 2, (tb[1] + tb[3]) / 2
        near = [
            (i, hit)
            for i, hit in enumerate(hits)
            if abs((hit.box[0] + hit.box[2]) / 2 * w - cx) < (tb[2] - tb[0]) * 0.6
            and abs((hit.box[1] + hit.box[3]) / 2 * h - cy) < (tb[3] - tb[1]) * 0.8
        ]
        if not near:
            continue
        used.update(i for i, _ in near)
        if any(hit.symbol == key for _, hit in near):
            found += 1
        else:
            wrong += 1
    return {"truth": len(truth), "found": found, "wrong": wrong, "false": len(hits) - len(used)}


def blank(img: Image.Image, box: tuple[float, ...]) -> Image.Image:
    out = img.copy()
    ImageDraw.Draw(out).rectangle(
        [v for v in (box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3)], fill=(255, 255, 255)
    )
    return out


def run(n: int) -> dict[str, Any]:
    items = labels(n)
    rows = []
    for name, (fn, angle, k) in damages().items():
        tot = {"truth": 0, "found": 0, "wrong": 0, "false": 0}
        started = time.perf_counter()
        for _, image, truth in items:
            damaged = fn(image)
            s = score(find(damaged, deskew=DESKEW), truth, damaged.size, angle, k)
            for key in tot:
                tot[key] += s[key]
        seconds = (time.perf_counter() - started) / len(items)
        rows.append(
            {
                "damage": name,
                **tot,
                "recall": round(tot["found"] / tot["truth"], 3),
                "false_per_label": round(tot["false"] / len(items), 2),
                "seconds_per_label": round(seconds, 1),
            }
        )
        print(rows[-1], flush=True)
    removed = still = 0
    for _, image, truth in items[:3]:
        for key, box in truth:
            hits = find(blank(image, box), deskew=DESKEW)
            removed += 1
            still += any(
                h.symbol == key
                and abs((h.box[0] + h.box[2]) / 2 * image.width - (box[0] + box[2]) / 2)
                < (box[2] - box[0])
                for h in hits
            )
    return {
        "meta": {
            "run_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "labels": [name for name, _, _ in items],
            "min_score": MIN_SCORE,
            "symbols_in_truth": rows[0]["truth"],
            "removed_still_reported": still,
            "removed_total": removed,
            "random_seed_note": "noise uses fixed seeds; the finder is deterministic",
        },
        "rows": rows,
    }


def markdown(d: dict[str, Any]) -> str:
    m = d["meta"]
    out = [
        "# Blind symbol finder on damaged pictures",
        "",
        f"Run {m['run_at_utc']}. {len(m['labels'])} labels of one SKU, {m['symbols_in_truth']} "
        f"placed symbols per condition, threshold {m['min_score']}. The pictures are simulated "
        "damage of our own exports.",
        "",
        "| Damage | Placed | Found | Wrong symbol | False hits / label | Recall | s / label |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in d["rows"]:
        out.append(
            f"| {r['damage']} | {r['truth']} | {r['found']} | {r['wrong']} | "
            f"{r['false_per_label']} | {r['recall']:.0%} | {r['seconds_per_label']} |"
        )
    out += [
        "",
        f"Control: with a symbol painted out, it was still reported {m['removed_still_reported']} "
        f"of {m['removed_total']} times.",
        "",
        "Not shown: real photos, a creased pouch, perspective, glare, or the licensed ISO "
        "symbol artwork. The finder knows only this project's own schematic drawings.",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", type=int, default=6)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--no-deskew", action="store_true")
    args = ap.parse_args()
    global DESKEW
    DESKEW = not args.no_deskew
    random.seed(0)
    d = run(args.labels)
    d["meta"]["deskew"] = DESKEW
    suffix = "" if DESKEW else "-NO-DESKEW"
    folder = args.out / (datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + suffix)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "results.json").write_text(json.dumps(d, indent=2), "utf-8")
    (folder / "results.md").write_text(markdown(d), "utf-8")
    print(f"wrote {folder}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
