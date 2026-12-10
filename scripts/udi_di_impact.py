# ruff: noqa: E501  (long report strings)
"""Run the new-UDI-DI check on the 22 frozen change events and compare with the hand-written expectation.

Usage:  uv run python scripts/udi_di_impact.py [--out artifacts/udi_di_impact]

The expectation (`data/udi_di/expected_v2.yaml`; v1 is kept) was written by hand from MDR Annex VI Part C 3.9 before the
check existed. A disagreement is a finding about the check or about the expectation, never silently fixed.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from labeltwin.compiler.changes import parse_change
from labeltwin.rules.loader import DATA_DIR, load_dataset
from labeltwin.udi_di import impact

ORACLE = DATA_DIR / "oracle_manifests" / "change_events_v1.yaml"
EXPECTED = DATA_DIR / "udi_di" / "expected_v2.yaml"  # v1 kept with its 10 Dec result
OUT = DATA_DIR.parent / "artifacts" / "udi_di_impact"


def run() -> dict[str, Any]:
    ds = load_dataset()
    expected = yaml.safe_load(EXPECTED.read_text(encoding="utf-8"))
    events = yaml.safe_load(ORACLE.read_text(encoding="utf-8"))["events"]
    rows, disagreements = [], []
    for e in events:
        findings = impact(ds, parse_change(e["change"]))
        statuses = sorted({f.status for f in findings})
        want = expected["flagged"].get(e["id"])
        ok = (
            (want is None and not findings)
            if want is None
            else (statuses == [want["status"]] and len(findings) == want["pairs"])
        )
        rows.append(
            {
                "event": e["id"],
                "title": e["title"],
                "pairs": len(findings),
                "statuses": statuses,
                "expected": want["status"] if want else "none",
                "matches": ok,
            }
        )
        if not ok:
            disagreements.append(e["id"])
    return {
        "run_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "events": len(rows),
        "matching": sum(r["matches"] for r in rows),
        "disagreements": disagreements,
        "rows": rows,
    }


def markdown(d: dict[str, Any]) -> str:
    out = [
        "# New UDI-DI check on the 22 frozen change events",
        "",
        f"Run {d['run_at_utc']}. Compared with the expectation written by hand from MDR Annex VI Part C 3.9 before the check existed "
        f"(`data/udi_di/expected_v1.yaml`): **{d['matching']} of {d['events']} events match**.",
        "",
        "| Event | Pairs flagged | Status | Expected | Match |",
        "|---|---|---|---|---|",
        *(
            f"| {r['event']} | {r['pairs']} | {', '.join(r['statuses']) or '-'} | {r['expected']} | {'yes' if r['matches'] else 'NO'} |"
            for r in d["rows"]
        ),
        "",
        "Pairs = (SKU, pack level); the family has 4 SKUs x 2 pack levels = 8. The key was written by the AI assistant that "
        "also wrote the check, so a match shows the check does what the key says, not that the key is right. Not reviewed by a "
        "regulatory professional.",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    d = run()
    folder = args.out / datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "results.json").write_text(json.dumps(d, indent=2), "utf-8")
    (folder / "results.md").write_text(markdown(d), "utf-8")
    print(
        f"{d['matching']} of {d['events']} events match; disagreements: {d['disagreements'] or 'none'}\nwrote {folder}"
    )
    return 0 if not d["disagreements"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
