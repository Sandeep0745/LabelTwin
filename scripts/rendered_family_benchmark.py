"""Freeze and time the production optimizer against exact released six-pouch proof bytes."""

import argparse
import io
import json
import platform
import time
from functools import cache
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pymupdf
from scripts.evaluation_freeze import save, seal, verified

from labeltwin.domain.hashing import bytes_hash
from labeltwin.domain.perception import Artwork
from labeltwin.evaluation.artwork_features import extract
from labeltwin.evidence.pack import verify_pack
from labeltwin_api.services.family_design import evaluate_family
from labeltwin_api.services.sibling_impact import IDENTITY, header_spans


def inputs(pack):
    if verify_pack(pack):
        raise ValueError("invalid release evidence")
    with ZipFile(io.BytesIO(pack)) as z:
        report = json.loads(z.read("design/comparison.json"))
        decision = json.loads(z.read("design/decision.json"))
        layout = decision["selected_layout"]
        if len(layout) != 6:
            raise ValueError("requires six released shelf positions")
        proofs = report["proofs"]
        pdf = {k: z.read(f"design/proofs/{k}.pdf") for k, v in proofs.items() if v["pdf_hash"]}
    if any(bytes_hash(v) != proofs[k]["pdf_hash"] for k, v in pdf.items()):
        raise ValueError("proof mismatch")
    keys = {
        s: tuple(
            k
            for style in ("original", "large", "extra")
            for k, p in proofs.items()
            if p["sku"] == s and k.endswith("_" + style)
        )
        for s in sorted(layout)
    }
    base = {}
    for s, domain in keys.items():
        p = proofs[domain[0]]
        with pymupdf.open(stream=pdf[domain[0]], filetype="pdf") as doc:
            m = IDENTITY.search(" ".join(span["text"] for span in header_spans(doc[0])))
        if not m:
            raise ValueError("unreadable original identity")
        gauge, length, lumen = map(int, m.groups())
        base[s] = dict(
            pdf_hash=p["pdf_hash"], french_size=gauge, length_cm=length, lumen_count=lumen
        )
    return report, layout, proofs, pdf, keys, base


def execute(pack, plan):
    if bytes_hash(pack) != plan["pack_hash"]:
        raise ValueError("wrong release ZIP")
    report, expected, proofs, pdf, keys, base = inputs(pack)
    if expected != plan["expected_layout"]:
        raise ValueError("frozen layout mismatch")
    times = []
    for iteration in range(plan["runs"] + 1):

        @cache
        def measure(key):
            p = proofs[key]
            if p["blocking"]:
                return dict(blocking=p["blocking"])
            art = Artwork(**{k: p[k] for k in Artwork.model_fields})
            record, _, _ = extract(
                pdf[key], art, report["comparison_hash"], f"{base[art.sku]['french_size']} Fr"
            )
            return dict(
                blocking=[],
                header_pt=record.values["font_pt"],
                ink_height_pt=record.values["ink_height_pt"],
            )

        start = time.perf_counter()
        result = evaluate_family(base, keys, proofs, report["sku"]["id"], measure)
        if iteration:
            times.append(1000 * (time.perf_counter() - start))
        if result["layout"] != expected:
            raise ValueError("geometry optimizer differs from frozen release selection")
    whole = len(base) - 1
    return dict(
        pack_hash=plan["pack_hash"],
        runs=len(times),
        machine=platform.node(),
        cpu=platform.processor(),
        platform=platform.platform(),
        latency_ms=dict(
            p50=float(np.median(times)), p95=float(np.percentile(times, 95)), samples=times
        ),
        reopened=len(result["reopened"]),
        whole_family_existing_revisions=whole,
        revisions_avoided=whole - len(result["reopened"]),
        result=result,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["freeze", "run"])
    p.add_argument("pack", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("--runs", type=int, default=20)
    p.add_argument("--pin")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    pack = a.pack.read_bytes()
    if a.action == "freeze":
        _, layout, *_ = inputs(pack)
        if a.runs < 2:
            raise ValueError("at least two timed runs")
        obj = seal(
            "benchmark",
            dict(
                pack_hash=bytes_hash(pack),
                expected_layout=layout,
                runs=a.runs,
                scope="rendered geometry search; one warmup; approval lookup excluded",
            ),
        )
        save(a.plan, obj)
        print(obj["pin"])
    else:
        plan = verified(a.plan, a.pin, "benchmark")
        if not a.out:
            p.error("--out required")
        save(a.out, execute(pack, plan) | dict(plan_pin=a.pin))


if __name__ == "__main__":
    main()
