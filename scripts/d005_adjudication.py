"""D-005 adjudication kit: list every (event, variant) the current engine flags that frozen answer
key v1 does not, with the structured reason, for an independent reviewer to classify.

    python scripts/d005_adjudication.py sheet [--out <sheet.csv>]
    python scripts/d005_adjudication.py score  <filled.csv>

`sheet` never reads or writes the frozen key; it writes a CSV whose `classification` column is
empty. The reviewer fills `classification` with one of VALID_ADDITIONAL, INCORRECT_DETECTION,
KEY_OMISSION, AMBIGUOUS_REQUIREMENT plus `reviewer_id` and `notes`. `score` validates a filled
sheet against a freshly generated one (same rows, same engine reasons) and prints the tally; it
refuses sheets with missing or unknown classifications. Classifications are the reviewer's, never
the engine's or the team's.
"""

import argparse
import csv
import hashlib
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages"))

from labeltwin.compiler.changes import parse_change  # noqa: E402
from labeltwin.compiler.simulate import (  # noqa: E402
    OBLIGATION_LEVEL,
    baseline_label_states,
    simulate_change,
)
from labeltwin.evaluation.oracle import load_oracle  # noqa: E402
from labeltwin.evaluation.t2_impact import ON  # noqa: E402
from labeltwin.rules.loader import load_dataset  # noqa: E402

KEY_V1 = ROOT / "data" / "oracle_manifests" / "change_events_v1.yaml"
DEFAULT_OUT = ROOT / "docs" / "answer-key-v2" / "d005_adjudication_sheet.csv"
CLASSES = ("VALID_ADDITIONAL", "INCORRECT_DETECTION", "KEY_OMISSION", "AMBIGUOUS_REQUIREMENT")
COLUMNS = [
    "event",
    "variant",
    "impact_categories",
    "obligation_level",
    "engine_reasons",
    "classification",
    "reviewer_id",
    "notes",
]


def extra_rows() -> list[dict[str, str]]:
    ds = load_dataset()
    labels = baseline_label_states(ds)
    rows = []
    for ev in load_oracle(ds, KEY_V1, {"heldout", "dev", "demo"}):
        report = simulate_change(ds, parse_change(ev.change), ON, labels)
        for v in report.impacted:
            vid = v.context.variant_id
            if ev.expected[vid]["listed"]:
                continue  # key v1 also lists this variant: not part of D-005
            reasons = "; ".join(
                f"{r['category']}:{r['element_key']}:{r['detail']}"
                + (f" [{r.get('old')} -> {r.get('new')}]" if "old" in r else "")
                for r in v.explanations()
            )
            cats = v.impact_categories
            rows.append(
                {
                    "event": ev.id,
                    "variant": vid,
                    "impact_categories": "|".join(cats),
                    "obligation_level": "yes" if set(cats) & OBLIGATION_LEVEL else "no",
                    "engine_reasons": reasons,
                    "classification": "",
                    "reviewer_id": "",
                    "notes": "",
                }
            )
    return rows


def _provenance() -> str:
    try:
        commit = subprocess.run(  # noqa: S603
            ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607
            cwd=ROOT,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except OSError:
        commit = "unknown"
    key_hash = hashlib.sha256(KEY_V1.read_bytes()).hexdigest()
    return f"# generated from commit {commit} (+ working tree); key v1 sha256:{key_hash}"


def cmd_sheet(out: Path) -> None:
    rows = extra_rows()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        f.write(_provenance() + "\n")
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    by_event = Counter(r["event"] for r in rows)
    print(f"{len(rows)} rows beyond key v1 -> {out}")
    for ev, n in sorted(by_event.items()):
        cats = Counter(r["impact_categories"] for r in rows if r["event"] == ev)
        print(f"  {ev}: {n}  {dict(cats)}")


def cmd_score(path: Path) -> int:
    fresh = {(r["event"], r["variant"]): r for r in extra_rows()}
    with path.open(encoding="utf-8") as f:
        filled = list(csv.DictReader(line for line in f if not line.startswith("#")))
    errors = []
    seen = set()
    for r in filled:
        k = (r["event"], r["variant"])
        seen.add(k)
        if k not in fresh:
            errors.append(f"{k}: not flagged by the current engine")
        elif fresh[k]["engine_reasons"] != r["engine_reasons"]:
            errors.append(f"{k}: engine reasons changed since the sheet was generated")
        if r["classification"] not in CLASSES:
            errors.append(f"{k}: classification {r['classification']!r} not in {CLASSES}")
        if not r["reviewer_id"].strip():
            errors.append(f"{k}: reviewer_id missing")
    errors += [f"{k}: missing from the filled sheet" for k in sorted(set(fresh) - seen)]
    if errors:
        print("\n".join(errors[:50]))
        print(f"REJECTED: {len(errors)} problem(s)")
        return 1
    tally = Counter(r["classification"] for r in filled)
    print(f"{len(filled)} rows adjudicated by {sorted({r['reviewer_id'] for r in filled})}")
    for c in CLASSES:
        print(f"  {c}: {tally[c]}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet")
    s.add_argument("--out", type=Path, default=DEFAULT_OUT)
    sc = sub.add_parser("score")
    sc.add_argument("filled", type=Path)
    a = ap.parse_args()
    if a.cmd == "sheet":
        cmd_sheet(a.out)
        return 0
    return cmd_score(a.filled)


if __name__ == "__main__":
    raise SystemExit(main())
