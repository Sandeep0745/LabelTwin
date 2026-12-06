"""Prepare independent recall forms, reconcile ratings and record third-party decisions."""

import argparse
import json
from pathlib import Path

from scripts.study_statistics import agreement

from labeltwin.domain.hashing import content_hash
from labeltwin.evaluation.stats import rate

CLASSES = ("A", "B", "C", "D", "E", "indeterminate")
LEVELS = ("confirmed", "possible", "indeterminate")


def form(cases, reviewer):
    ids = [c["event_id"] for c in cases]
    if not ids or len(ids) != len(set(ids)) or not reviewer.strip():
        raise ValueError("Expected unique cases and a named reviewer")
    for c in cases:
        if not all(c[k].strip() for k in ("event_id", "source", "narrative")):
            raise ValueError("Missing case details")
    return dict(
        reviewer=reviewer.strip(),
        cohort_hash=content_hash(cases),
        ratings=[dict(**c, category="", visual_cause="", rationale="") for c in cases],
    )


def reconcile(cases, first, second, decisions=None):
    ratings = []
    people = set()
    for sheet in (first, second):
        name = sheet["reviewer"].strip().casefold()
        template = form(cases, name)
        rows = sheet["ratings"]
        if (
            name in people
            or template["cohort_hash"] != sheet["cohort_hash"]
            or [{k: row[k] for k in case} for case, row in zip(cases, rows, strict=True)] != cases
        ):
            raise ValueError("Reviewer or frozen cohort mismatch")
        people.add(name)
        for row in rows:
            validate(row)
            ratings.append(dict(event_id=row["event_id"], rater=name, **{"class": row["category"]}))
    stats = agreement(ratings)
    conflicts, final = [], []
    for a, b in zip(first["ratings"], second["ratings"], strict=True):
        if (a["category"], a["visual_cause"]) == (b["category"], b["visual_cause"]):
            final.append(a)
        else:
            conflicts.append(dict(event_id=a["event_id"], first=a, second=b))
    binding = content_hash([first, second])
    if decisions is not None:
        judge = decisions["reviewer"].strip().casefold()
        rows = decisions["resolutions"]
        if (
            not judge
            or judge in people
            or decisions["ratings_hash"] != binding
            or sorted(r["event_id"] for r in rows) != sorted(c["event_id"] for c in conflicts)
        ):
            raise ValueError("Expected a third reviewer and one resolution per frozen disagreement")
        for row in rows:
            validate(row)
            final.append(row)
    complete = len(final) == len(cases)
    prevalence = {}
    if complete:
        for source in sorted({c["source"] for c in cases}):
            ids = {c["event_id"] for c in cases if c["source"] == source}
            group = [r for r in final if r["event_id"] in ids]
            prevalence[source] = {
                k: {v: rate(sum(r[k] == v for r in group), len(group)) for v in values}
                for k, values in (("category", CLASSES), ("visual_cause", LEVELS))
            }
    return dict(
        complete=complete,
        agreement=stats,
        conflicts=conflicts,
        adjudication=decisions,
        ratings_hash=binding,
        prevalence=prevalence,
    )


def validate(row):
    if (
        row["category"] not in CLASSES
        or row["visual_cause"] not in LEVELS
        or (row["visual_cause"] == "confirmed") != (row["category"] == "E")
        or not row["rationale"].strip()
    ):
        raise ValueError("Expected a supported classification, visual cause and rationale")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("form")
    p.add_argument("cases", type=Path)
    p.add_argument("reviewer")
    p = sub.add_parser("compare")
    for key in ("cases", "first", "second"):
        p.add_argument(key, type=Path)
    p.add_argument("--decisions", type=Path)
    for p in sub.choices.values():
        p.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()

    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))

    cases = read(args.cases)
    result = (
        form(cases, args.reviewer)
        if args.cmd == "form"
        else reconcile(
            cases,
            read(args.first),
            read(args.second),
            read(args.decisions) if args.decisions else None,
        )
    )
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)


if __name__ == "__main__":
    main()
