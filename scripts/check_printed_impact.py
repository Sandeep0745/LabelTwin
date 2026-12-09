"""Replay the three frozen printed-impact cases against the pre-fix and working engines."""

import argparse
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import replace
from datetime import date
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
CASES = FIXTURES / "printed_impact_challenge" / "cases.json"
FROZEN = "819a7f16f176800b837f5310632efbc14d6528a8ecebf427d6f7cec320b9ab26"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_artwork(label, symbols):
    """Use placement boxes for location, PDF text and pixels for the field values."""
    from labeltwin.domain.gs1 import AIS, parse_hri
    from labeltwin.verification.barcode import decode_gs1_datamatrix

    try:
        from labeltwin.verification.symbol_image import read_symbol
    except ImportError:  # the pre-fix engine draws the older cell patterns (ADR-022)
        from labeltwin.authoring.symbols import identify
        from labeltwin.verification.verify import read_symbol_pattern

        def picture_at(page, slot):
            return identify(read_symbol_pattern(page, slot.bbox[0], slot.bbox[1]), symbols)
    else:

        def picture_at(page, slot):
            keys = sorted(symbols)
            return next((k for k in keys if read_symbol(page, k, slot.symbol_bbox).matches), None)

    fields = {}
    with pymupdf.open(stream=label.pdf, filetype="pdf") as doc:
        page = doc[0]
        words = page.get_text("words")
        for slot in label.layout.placed:
            box = pymupdf.Rect(slot.bbox)
            text = " ".join(
                w[4] for w in words if (pymupdf.Rect(w[:4]).tl + pymupdf.Rect(w[:4]).br) / 2 in box
            )
            key = slot.element_key
            if slot.kind == "barcode":
                decoded = decode_gs1_datamatrix(label.png).elements
                assert decoded and parse_hri(text.replace(" ", "")) == decoded, (key, text, decoded)
                for ai, value in decoded.items():
                    fields[key, f"Barcode {AIS[ai].name.lower()} ({ai})"] = value
            else:
                fields[
                    key, "Printed header" if key == "DEVICE_IDENTIFICATION" else "Printed text"
                ] = text
            if slot.kind == "symbol":
                picture = picture_at(page, slot)
                assert picture is not None, (key, box)
                fields[key, "Printed symbol"] = picture
    return fields


def field_changes(old, new):
    result = {}
    for element, field in sorted(old.keys() | new.keys()):
        before, after = old.get((element, field)), new.get((element, field))
        if before != after:
            result.setdefault(element, {})[field] = [before, after]
    return result


def observe(source, plan):
    # The old and new workers run in separate interpreters with the same installed dependencies.
    sys.path[:0] = [str(source / "packages"), str(source / "apps" / "api")]
    from labeltwin.compiler.changes import apply_change, parse_change
    from labeltwin.compiler.model import RuleSet, VariantContext
    from labeltwin.compiler.simulate import simulate_change
    from labeltwin.domain.catalog import BaselineLabels, ProductFamily
    from labeltwin.rules.loader import cross_validate, load_dataset, load_yaml
    from labeltwin_api.services.labels import author

    for fn in (simulate_change, author):
        assert Path(sys.modules[fn.__module__].__file__).resolve().is_relative_to(source)
    base = load_dataset(ROOT / "data")
    ruler = FIXTURES / "wr83_rename"
    families = {
        "CVC-7020": base,
        "WR-83": replace(
            base,
            family=ProductFamily.model_validate(load_yaml(ruler / "family.yaml")),
            baseline=BaselineLabels.model_validate(load_yaml(ruler / "baseline.yaml")),
        ),
    }
    rev = plan["revision"]
    on = date.fromisoformat(plan["effective_on"])
    rows = []
    for case in plan["cases"]:
        ds = families[case["family"]]
        if "setup" in case:
            family, rules = apply_change(ds.family, ds.rules, rev, parse_change(case["setup"]))
            ds = replace(ds, family=family, rules=rules)
        assert not cross_validate(ds)
        change = parse_change(case["change"])
        after_family, after_rules = apply_change(ds.family, ds.rules, rev, change)
        report = simulate_change(ds, change, on).as_dict()
        affected = {v["variant_id"]: v for v in report["affected"]}
        ctxs = [VariantContext(**v) for v in ds.family.variant_contexts()]
        ids = sorted(ctx.variant_id for ctx in ctxs)
        assert len(set(ids)) == case["universe"]
        assert sorted([*affected, *report["unaffected_variant_ids"]]) == ids
        symbols = [s.key for s in ds.library.symbols]
        for ctx in ctxs:
            labels = []
            for family, rules in ((ds.family, ds.rules), (after_family, after_rules)):
                draft = author(ds, family, RuleSet.active(rules), ctx, on)
                assert draft.rendered is not None, (ctx.variant_id, draft.blocked_reason)
                labels.append(draft.rendered)
            old, new = labels
            delta = field_changes(read_artwork(old, symbols), read_artwork(new, symbols))
            impact = affected.get(ctx.variant_id, {})
            rows.append(
                {
                    "case": case["id"],
                    "variant": ctx.variant_id,
                    "flagged": bool(impact),
                    "pdf_before": old.artifact_hash,
                    "pdf_after": new.artifact_hash,
                    "pdf_changed": old.pdf != new.pdf,
                    "observed_field_changes": delta,
                    "reported_field_changes": impact.get("printed_changes", {}),
                    "rule_deltas": {
                        k: impact[k]
                        for k in ("created", "retired", "value_changed", "justification_changed")
                        if impact.get(k)
                    },
                }
            )
    code_paths = [
        p
        for directory in ("packages/labeltwin", "apps/api/labeltwin_api")
        for p in (source / directory).rglob("*.py")
    ]
    hashes = {p.relative_to(source).as_posix(): digest(p) for p in code_paths}
    return {
        "code_sha256": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
        "variants": rows,
    }


def score(plan, rows):
    scores = {}
    for case in plan["cases"]:
        expected = {vid: group["fields"] for group in case["expected"] for vid in group["ids"]}
        actual = {r["variant"]: r for r in rows if r["case"] == case["id"]}
        assert expected.keys() <= actual.keys() and len(actual) == case["universe"]
        flagged = {vid for vid, r in actual.items() if r["flagged"]}
        scores[case["id"]] = {
            "expected": len(expected),
            "flagged": len(flagged),
            "missed": sorted(expected.keys() - flagged),
            "false_alarms": sorted(flagged - expected.keys()),
            "wrong_or_incomplete_printed_reasons_on_flagged": sorted(
                vid
                for vid in flagged
                if actual[vid]["reported_field_changes"] != expected.get(vid, {})
            ),
            "artwork_disagreements": sorted(
                vid
                for vid, r in actual.items()
                if r["pdf_changed"] != (vid in expected)
                or r["observed_field_changes"] != expected.get(vid, {})
            ),
        }
    return scores


def worker(source):
    args = [sys.executable, "-I", str(Path(__file__).resolve()), "--source", str(source)]
    return json.loads(subprocess.check_output(args))  # noqa: S603


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help=argparse.SUPPRESS)
    parser.add_argument(
        "--output", type=Path, help="Save per-variant observations to a new JSON file"
    )
    args = parser.parse_args()
    if digest(CASES) != FROZEN:
        raise ValueError("Case manifest differs from the pre-run SHA-256")
    plan = json.loads(CASES.read_bytes())
    if args.source:
        print(json.dumps(observe(args.source.resolve(), plan)))
        return
    git = shutil.which("git")
    if not git:
        raise RuntimeError("Git is required to load the pre-fix engine")
    archive = subprocess.check_output(  # noqa: S603
        [git, "archive", "--format=zip", plan["baseline_commit"], "packages", "apps/api"],
        cwd=ROOT,
    )
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            z.extractall(tmp)
        old = worker(Path(tmp))
    new = worker(ROOT)
    documents = [CASES, *(FIXTURES / "wr83_rename").glob("*.yaml")]
    for folder in (
        "synthetic_products",
        "baseline_labels",
        "templates",
        "curated_rules",
        "sources",
        "approved_demo_phrases",
    ):
        documents.extend(p for p in (ROOT / "data" / folder).rglob("*") if p.is_file())
    results = {
        "case_manifest_sha256": FROZEN,
        "baseline_commit": plan["baseline_commit"],
        "input_sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(documents)},
        "baseline": old,
        "current": new,
    }
    for version in (old, new):
        version["scores"] = score(plan, version["variants"])
    if args.output:
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(results, out, indent=2)
            out.write("\n")
    for name, result in (("baseline", old), ("current", new)):
        print(name, json.dumps(result["scores"], indent=2))
    for result in (old, new):
        assert all(not s["artwork_disagreements"] for s in result["scores"].values())
    assert all(
        not (
            s["missed"] or s["false_alarms"] or s["wrong_or_incomplete_printed_reasons_on_flagged"]
        )
        for s in new["scores"].values()
    )


if __name__ == "__main__":
    main()
