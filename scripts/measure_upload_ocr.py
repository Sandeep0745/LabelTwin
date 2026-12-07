"""Measure the uploaded-label OCR fallback (fix 4, 7 Dec 2026). DEV measurement, not the frozen
benchmark: the expected outcome of every case comes from how the case was built (a clean label, or
one element deliberately removed), never from checker output.

For every variant of the synthetic family: render the project label, rasterise it at 300 dpi into
an image-only PDF (a 'scan'), and run the uploaded-label check with OCR on.
  * clean scans: share of required text elements OCR confirms (FOUND); everything else must be
    UNKNOWN, and the verdict must be REVIEW_REQUIRED (a scan never passes);
  * each text element removed in turn: it must NEVER be FOUND (a false pass) and never BLOCK.

Usage: uv run python scripts/measure_upload_ocr.py   (writes artifacts/evaluation/<date>-upload-ocr)
"""

import json
import sys
import time
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

import pymupdf

from labeltwin.authoring.render import render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import load_dataset
from labeltwin.verification.upload_check import CHECKER_VERSION, check_upload

ON = date(2026, 12, 5)
ROOT = Path(__file__).resolve().parent.parent
TEXT_KINDS = {"text", "phrase"}


def image_only(pdf: bytes) -> bytes:
    with pymupdf.open(stream=pdf) as src:
        page = src[0]
        png = page.get_pixmap(dpi=300).tobytes("png")
        rect = page.rect
    doc = pymupdf.open()
    doc.new_page(width=rect.width, height=rect.height).insert_image(rect, stream=png)
    return bytes(doc.tobytes())


def main() -> int:
    ds = load_dataset()
    rules = RuleSet.active(ds.rules)
    found, total, by_lang = 0, 0, Counter[str]()
    lang_total = Counter[str]()
    false_pass, false_block, removed_cases, scan_pass = [], [], 0, []
    t0 = time.time()
    variants = ds.family.variant_contexts()
    for v in variants:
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
        r = check_upload(image_only(rendered.pdf), plan, compiled, facts, **kw)
        assert r.text_source == "ocr", vid
        if r.verdict == "PASS":
            scan_pass.append(vid)
        st = {e.element_key: e.status for e in r.elements}
        text_keys = [s.element_key for s in plan.slots if s.kind in TEXT_KINDS]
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
            rr = check_upload(image_only(bad), plan, compiled, facts, **kw)
            s = {e.element_key: e.status for e in rr.elements}.get(k)
            if s == "FOUND" or rr.verdict == "PASS":
                false_pass.append(f"{vid}/{k}")
            if rr.verdict == "BLOCKED":
                false_block.append(f"{vid}/{k}")
    result = {
        "kind": "DEV_SELF_TEST",
        "checker_version": CHECKER_VERSION,
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "variants": len(variants),
        "clean_scans": {
            "text_elements_confirmed_by_ocr": f"{found}/{total}",
            "by_language": {k: f"{by_lang[k]}/{lang_total[k]}" for k in sorted(lang_total)},
            "scans_that_passed": scan_pass,
        },
        "removed_element_scans": {
            "cases": removed_cases,
            "false_passes": false_pass,
            "blocked_on_ocr": false_block,
        },
        "seconds": round(time.time() - t0, 1),
        "limits": "English Tesseract model only; synthetic 300-dpi rasters, not real scans",
    }
    out = ROOT / "artifacts/evaluation" / f"{date.today():%Y%m%d}-upload-ocr"
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", "utf-8", newline="\n")
    print(json.dumps(result, indent=2))
    return 0 if not false_pass and not scan_pass else 1


if __name__ == "__main__":
    sys.exit(main())
