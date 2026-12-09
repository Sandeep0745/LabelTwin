"""IFU impact of the 22 frozen change events, scored against the hand-written key (scorecard
phase 7, ADR-054).

Usage:  uv run python scripts/ifu_impact.py [--out artifacts/ifu_impact]

No database, no network, no AI. Writes results.json and results.md to a new run folder.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from labeltwin import ifu
from labeltwin.compiler.changes import parse_change
from labeltwin.rules.loader import DATA_DIR, load_dataset, load_yaml

EVENTS = DATA_DIR / "oracle_manifests" / "change_events_v1.yaml"
KEY = ifu.IFU_DIR / "expected_impact_v1.yaml"
OUT = DATA_DIR.parent / "artifacts" / "ifu_impact"
FIELDS = ("created", "retired", "value_changed", "closure_after")


def expected_for(key: dict[str, Any], event: str, docs: list[str]) -> dict[str, dict[str, Any]]:
    entry = key["events"].get(event)
    if entry is None:
        return {}
    if "all_documents" in entry:
        return dict.fromkeys(docs, entry["all_documents"])
    return {d: entry["eu_only"] for d in docs if d.startswith("EU-")}


def run() -> dict[str, Any]:
    ds = load_dataset()
    key = load_yaml(KEY)
    docs = list(ifu.documents(ds.family))
    rows = []
    for e in load_yaml(EVENTS)["events"]:
        got = {d.document: d.as_dict() for d in ifu.impact(ds, parse_change(e["change"]))}
        want = expected_for(key, e["id"], docs)
        wrong = []
        for doc in sorted(set(got) | set(want)):
            g, w = got.get(doc), want.get(doc)
            if g is None or w is None:
                wrong.append(f"{doc}: {'not expected' if w is None else 'missed'}")
                continue
            wrong += [f"{doc}.{f}: got {g[f]}, expected {w[f]}" for f in FIELDS if g[f] != w[f]]
        rows.append(
            {
                "event": e["id"],
                "split": e["split"],
                "title": e["title"],
                "documents_affected": sorted(got),
                "sections": sorted(
                    {
                        s
                        for d in got.values()
                        for f in ("created", "retired", "value_changed")
                        for s in d[f]
                    }
                ),
                "correct": not wrong,
                "mismatches": wrong,
                "impact": got,
            }
        )
    return {
        "meta": {
            "run_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "sections": str(ifu.SECTIONS.relative_to(DATA_DIR.parent)),
            "baseline": str(ifu.BASELINE.relative_to(DATA_DIR.parent)),
            "key": str(KEY.relative_to(DATA_DIR.parent)),
            "events": len(rows),
            "correct": sum(r["correct"] for r in rows),
            "events_affecting_an_ifu": sum(bool(r["documents_affected"]) for r in rows),
        },
        "events": rows,
    }


def markdown(d: dict[str, Any]) -> str:
    m = d["meta"]
    out = [
        "# IFU impact of the 22 frozen change events",
        "",
        f"Run {m['run_at_utc']}. Sections `{m['sections']}`, approved IFU `{m['baseline']}`, key "
        f"`{m['key']}` (hand-written by the same author before the first run). "
        f"**{m['correct']} of {m['events']} events match the key**; "
        f"{m['events_affecting_an_ifu']} events change at least one IFU.",
        "",
        "| Event | Change | IFUs affected | Sections | Matches key |",
        "|---|---|---|---|---|",
    ]
    for r in d["events"]:
        out.append(
            f"| {r['event']} | {r['title']} | {', '.join(r['documents_affected']) or '-'} | "
            f"{', '.join(r['sections']) or '-'} | {'yes' if r['correct'] else 'NO'} |"
        )
    bad = [r for r in d["events"] if not r["correct"]]
    if bad:
        out += ["", "## Mismatches", ""]
        out += [f"- {r['event']}: {x}" for r in bad for x in r["mismatches"]]
    out += [
        "",
        "A synthetic family and a section list written by an AI; not reviewed by a regulatory "
        "professional. 'Not affected' means not affected under this list.",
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
    (folder / "results.json").write_text(json.dumps(d, indent=2, ensure_ascii=False), "utf-8")
    (folder / "results.md").write_text(markdown(d), "utf-8")
    print(f"{d['meta']['correct']}/{d['meta']['events']} match the key; wrote {folder}")
    return 0 if d["meta"]["correct"] == d["meta"]["events"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
