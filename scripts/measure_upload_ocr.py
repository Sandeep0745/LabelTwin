"""Measure the uploaded-label OCR fallback (fix 4, 7 Dec 2026). DEV measurement, not the frozen
benchmark: the expected outcome of every case comes from how the case was built (a clean label, or
one element deliberately removed), never from checker output.

For every variant of the synthetic family: render the project label, rasterise it at 300 dpi into
an image-only PDF (a 'scan'), and run the uploaded-label check with OCR on.
  * clean scans: share of required text elements OCR confirms (FOUND); everything else must be
    UNKNOWN, and the verdict must be REVIEW_REQUIRED (a scan never passes);
  * each text element removed in turn: it must NEVER be FOUND (a false pass) and never BLOCK.

Degraded scans (added 7 Dec, upload-check 0.3.0): the clean scan rotated 2 degrees, blurred, and
at reduced contrast; each is measured the same way (confirmation rate on clean, false passes with an
element removed).

Usage: uv run python scripts/measure_upload_ocr.py --tag <name> [--english-only] [--no-degraded]
       writes artifacts/evaluation/<date>-upload-ocr-<tag>; refuses to overwrite an existing run.
       --english-only reproduces the 0.2.0 setting (English model for every language).
"""

import argparse
import io
import json
import sys
import time
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

import pymupdf
from PIL import Image, ImageEnhance, ImageFilter

from labeltwin.authoring.render import render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import load_dataset
from labeltwin.verification import upload_check
from labeltwin.verification.upload_check import CHECKER_VERSION, check_upload

ON = date(2026, 12, 5)
ROOT = Path(__file__).resolve().parent.parent
TEXT_KINDS = {"text", "phrase"}


PASSED = "SELECTED_CHECKS_PASSED"  # the checker's passing verdict (0.2.0 script compared "PASS")


def _degrade(png: bytes, how: str) -> bytes:
    if how == "none":
        return png
    im = Image.open(io.BytesIO(png)).convert("L")
    if how == "rotate2":
        im = im.rotate(2, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=255)
    elif how == "blur":
        im = im.filter(ImageFilter.GaussianBlur(1.2))
    elif how == "low_contrast":
        im = ImageEnhance.Contrast(im).enhance(0.45)
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def image_only(pdf: bytes, how: str = "none") -> bytes:
    with pymupdf.open(stream=pdf) as src:
        page = src[0]
        png = _degrade(page.get_pixmap(dpi=300).tobytes("png"), how)
        rect = page.rect
    doc = pymupdf.open()
    doc.new_page(width=rect.width, height=rect.height).insert_image(rect, stream=png)
    return bytes(doc.tobytes())


def measure(ds, rules, how: str) -> dict:  # type: ignore[no-untyped-def]
    found, total, by_lang = 0, 0, Counter[str]()
    lang_total = Counter[str]()
    false_pass, false_block, removed_cases, scan_pass = [], [], 0, []
    review_clean, secs = 0, []
    for v in ds.family.variant_contexts():
        ctx = VariantContext(v["sku"], v["pack_level"], v["market"], v["language"])
        compiled = compile_variant(ds.family, ds.baseline.revision, ctx, rules, ON)
        facts = ds.family.fact_view(v["sku"], ds.baseline.revision, v["pack_level"])
        plan = plan_variant(ds, ds.family, compiled, facts)
        rendered = render_label(plan, ds.templates[v["pack_level"]])
        kw = {
            "known_symbols": [s.key for s in ds.library.symbols],
            "library": ds.library,
            "lot": DEMO_PRODUCTION.lot,
            "expiry": DEMO_PRODUCTION.expiry(facts["shelf_life_months"]),
        }
        vid = f"{v['sku']}:{v['pack_level']}:{v['market']}-{v['language']}"
        t = time.perf_counter()
        r = check_upload(image_only(rendered.pdf, how), plan, compiled, facts, **kw)
        secs.append(time.perf_counter() - t)
        assert r.text_source in ("ocr", "none"), vid
        if r.verdict == PASSED:
            scan_pass.append(vid)
        st = {e.element_key: e.status for e in r.elements}
        text_keys = [s.element_key for s in plan.slots if s.kind in TEXT_KINDS]
        if any(st.get(k) != "FOUND" for k in text_keys):
            review_clean += 1
        for k in text_keys:
            total += 1
            lang_total[v["language"]] += 1
            if st.get(k) == "FOUND":
                found += 1
                by_lang[v["language"]] += 1
        for k in text_keys:
            if k == "DEVICE_IDENTIFICATION":
                continue  # header: not a removable obligation in the mutation library
            removed_cases += 1
            bad = M.remove_element(rendered.pdf, rendered.layout, k)
            rr = check_upload(image_only(bad, how), plan, compiled, facts, **kw)
            s = {e.element_key: e.status for e in rr.elements}.get(k)
            if s == "FOUND" or rr.verdict == PASSED:
                false_pass.append(f"{vid}/{k}")
            if rr.verdict == "BLOCKED":
                false_block.append(f"{vid}/{k}")
    secs.sort()
    return {
        "clean_scans": {
            "text_elements_confirmed_by_ocr": f"{found}/{total}",
            "confirmation_rate": round(found / total, 4) if total else None,
            "by_language": {k: f"{by_lang[k]}/{lang_total[k]}" for k in sorted(lang_total)},
            "scans_with_any_unconfirmed_text": f"{review_clean}/{len(secs)}",
            "scans_that_passed": scan_pass,
            "seconds_per_scan_median": round(secs[len(secs) // 2], 3),
            "seconds_per_scan_p95": round(secs[min(len(secs) - 1, int(len(secs) * 0.95))], 3),
        },
        "removed_element_scans": {
            "cases": removed_cases,
            "false_passes": false_pass,
            "blocked_on_ocr": false_block,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--english-only", action="store_true")
    ap.add_argument("--no-degraded", action="store_true")
    a = ap.parse_args()
    out = ROOT / "artifacts/evaluation" / f"{date.today():%Y%m%d}-upload-ocr-{a.tag}"
    if out.exists():
        print(f"{out} exists: choose another --tag (earlier runs are never overwritten)")
        return 2
    if a.english_only:
        upload_check.OCR_LANGUAGES = {}
    ds = load_dataset()
    rules = RuleSet.active(ds.rules)
    t0 = time.time()
    conditions = ["none"] if a.no_degraded else ["none", "rotate2", "blur", "low_contrast"]
    by_condition = {how: measure(ds, rules, how) for how in conditions}
    result = {
        "kind": "DEV_SELF_TEST",
        "checker_version": CHECKER_VERSION,
        "ocr_models": {"en": "eng"} if a.english_only else dict(upload_check.OCR_LANGUAGES),
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "variants": len(ds.family.variant_contexts()),
        "conditions": by_condition,
        "seconds": round(time.time() - t0, 1),
        "limits": "synthetic 300-dpi rasters of the project's own renders (degraded by software), "
        "not scans or photographs of printed stock; written and run by the developer",
    }
    out.mkdir(parents=True)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", "utf-8", newline="\n")
    print(json.dumps(result, indent=2))
    bad = any(
        c["removed_element_scans"]["false_passes"] or c["clean_scans"]["scans_that_passed"]
        for c in by_condition.values()
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
