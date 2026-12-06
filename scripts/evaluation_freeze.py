"""Freeze and verify VariantSafe pre-collection evaluation inputs."""

import argparse
import json
import math
from itertools import permutations
from pathlib import Path

from labeltwin.domain.hashing import bytes_hash, content_hash


def read(path):
    return json.loads(Path(path).read_bytes())


def save(path, obj):
    with Path(path).open("x", encoding="utf8") as f:
        json.dump(obj, f, indent=2, allow_nan=False)


def seal(kind, data):
    body = dict(version=1, kind=kind, data=data)
    return dict(**body, pin=content_hash(body))


def verified(path, pin, kind):
    obj = read(path)
    if obj != seal(kind, obj["data"]) or obj["pin"] != pin:
        raise ValueError("Frozen input or external pin mismatch")
    return obj["data"]


def baselines(study, spec):
    protocol = {k: v for k, v in study.items() if k not in ("sessions", "observations")}
    if study.get("observations"):
        raise ValueError("freeze before collecting responses")
    pairs = {}
    for f in protocol["families"]:
        if not f["held_out"]:
            continue
        sizes = spec["sizes"][f["family"]["family_id"]]
        for layout in f["layouts"].values():
            if set(sizes) != set(layout) or any(
                type(v) not in (int, float) or not math.isfinite(v) for v in sizes.values()
            ):
                raise ValueError("supply numeric sizes for every SKU")
            order = sorted(set(sizes.values()))
            for a, b in permutations(layout.values(), 2):
                key = (a["pdf_hash"], b["pdf_hash"])
                val = int(abs(order.index(sizes[a["sku"]]) - order.index(sizes[b["sku"]])) == 1)
                if key in pairs and pairs[key] != val:
                    raise ValueError("ambiguous artwork pair")
                pairs[key] = val
    if not pairs:
        raise ValueError("no held-out pairs")
    external = {}
    if "dreamsim" in spec:
        model = spec["dreamsim"]
        if not all(
            model.get(k) for k in ("model_version", "weights_hash", "preprocessing", "producer")
        ):
            raise ValueError("missing external model provenance")
        for r in model["scores"]:
            key = r["target_hash"], r["alternative_hash"]
            if (
                key in external
                or not isinstance(r["similarity"], (float, int))
                or not math.isfinite(r["similarity"])
            ):
                raise ValueError("invalid external score")
            external[key] = r["similarity"]
        if external.keys() != pairs.keys():
            raise ValueError("external coverage differs from held-out pairs")
    matches = {}
    for row in spec.get("matched_pairs", []):
        key = row["target_hash"], row["alternative_hash"]
        if (
            key not in pairs
            or key in matches
            or type(row["flagged"]) is not bool
            or not row["match_id"].strip()
        ):
            raise ValueError("invalid frozen flagged/control pair")
        matches[key] = dict(flagged=row["flagged"], match_id=row["match_id"])
    for group in {r["match_id"] for r in matches.values()}:
        if {r["flagged"] for r in matches.values() if r["match_id"] == group} != {True, False}:
            raise ValueError("matched set requires flagged and control pairs")
    return dict(
        run_id=content_hash(protocol),
        spec=spec,
        rows=[
            dict(
                target_hash=a,
                alternative_hash=b,
                adjacency_score=v,
                **matches.get((a, b), {}),
                **({"dreamsim_similarity": external[a, b]} if external else {}),
            )
            for (a, b), v in sorted(pairs.items())
        ],
    )


def recall(frame, plan):
    if not plan["queries"] or not str(plan["seed"]).strip():
        raise ValueError("supply queries and seed")
    seen, duplicates, excluded = {}, [], []
    for r in frame:
        key = (r["source"], r["event_id"])
        if key in seen:
            if seen[key] != r:
                raise ValueError("conflicting duplicate event")
            duplicates.append(key)
        else:
            seen[key] = r
    groups = {}
    for (source, event), r in sorted(seen.items()):
        if source not in ("recall", "MAUDE") or not event.strip() or not r["stratum"].strip():
            raise ValueError("invalid source, stratum or event ID")
        if r.get("exclude_reason"):
            excluded.append(r)
            continue
        if not r["narrative"].strip():
            raise ValueError("empty eligible narrative")
        groups.setdefault((source, r["stratum"]), []).append(dict(r, event_id=source + "/" + event))
    if set(plan["recall_quotas"]) != {s for src, s in groups if src == "recall"}:
        raise ValueError("quotas must cover every recall stratum")
    cases, remainder, counts = [], [], []
    for (source, stratum), rows in sorted(groups.items()):
        rows.sort(key=lambda r: content_hash([plan["seed"], r["event_id"]]))
        n = len(rows) if source == "MAUDE" else plan["recall_quotas"][stratum]
        if type(n) is not int or not 0 < n <= len(rows):
            raise ValueError("invalid stratum quota")
        cases.extend(rows[:n])
        remainder.extend(rows[n:])
        counts.append(dict(source=source, stratum=stratum, eligible=len(rows), sampled=n))
    n = plan["practice_count"]
    if not cases or type(n) is not int or not 0 <= n <= len(remainder):
        raise ValueError("insufficient practice reserve")
    remainder.sort(key=lambda r: content_hash([plan["seed"], "practice", r["event_id"]]))
    return dict(
        frame_hash=content_hash(frame),
        plan=plan,
        counts=counts,
        duplicates=duplicates,
        exclusions=excluded,
        cases=cases,
        practice=remainder[:n],
    )


def mappings(records, folder):
    ids = set()
    for row in records:
        if not all(
            isinstance(row.get(k), str) and row[k].strip()
            for k in ("id", "authority", "source_version", "section", "scope", "text", "test_id")
        ):
            raise ValueError("incomplete requirement record")
        if row["id"] in ids:
            raise ValueError("duplicate requirement")
        ids.add(row["id"])
        if not row["constraint_options"] or len(set(row["constraint_options"])) != len(
            row["constraint_options"]
        ):
            raise ValueError("invalid constraint options")
        for label in ("positive", "negative"):
            row[label + "_hash"] = bytes_hash((folder / row[label]).read_bytes())
        if row["positive_hash"] == row["negative_hash"]:
            raise ValueError("identical test artwork")
    if not ids:
        raise ValueError("empty mapping set")
    return records


def form(data, reviewer):
    if not reviewer.strip():
        raise ValueError("missing reviewer")
    return dict(
        reviewer=reviewer.strip(),
        records_hash=content_hash(data),
        ratings=[dict(id=r["id"], constraint="", rationale="") for r in data],
    )


def compare(data, sheets, verdict=None):
    from scripts.study_statistics import agreement

    cat = sorted({c for r in data for c in r["constraint_options"]})
    names = set()
    ratings = []
    columns = []
    for s in sheets:
        name = s["reviewer"].strip().casefold()
        if not name or name in names or s["records_hash"] != content_hash(data):
            raise ValueError("invalid reviewer or cohort")
        names.add(name)
        col = {}
        for r, v in zip(data, s["ratings"], strict=True):
            if (
                r["id"] != v["id"]
                or v["constraint"] not in r["constraint_options"]
                or not v["rationale"].strip()
            ):
                raise ValueError("invalid mapping")
            col[r["id"]] = v["constraint"]
            ratings.append(dict(event_id=r["id"], rater=name, **{"class": v["constraint"]}))
        columns.append(col)
    conflicts = [k for k in columns[0] if columns[0][k] != columns[1][k]]
    final = {k: v for k, v in columns[0].items() if k not in conflicts}
    pin = content_hash(sheets)
    if verdict is not None:
        judge = verdict["reviewer"].strip().casefold()
        if not judge or judge in names or verdict["ratings_hash"] != pin:
            raise ValueError("invalid adjudication")
        rows = verdict["resolutions"]
        if sorted(r["id"] for r in rows) != sorted(conflicts):
            raise ValueError("resolve every dispute once")
        opts = {r["id"]: r["constraint_options"] for r in data}
        for r in rows:
            if r["constraint"] not in opts[r["id"]] or not r["rationale"].strip():
                raise ValueError("invalid resolution")
            final[r["id"]] = r["constraint"]
    return dict(
        agreement=agreement(ratings, cat),
        disputed=conflicts,
        ratings_hash=pin,
        final=final,
        complete=len(final) == len(data),
        adjudication=verdict,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    for cmd, args in {
        "baseline": ["study", "spec"],
        "sample": ["frame", "plan"],
        "mapping": ["records"],
        "form": ["frozen", "pin", "reviewer"],
        "compare": ["frozen", "pin", "one", "two"],
        "extract": ["frozen", "pin", "part"],
    }.items():
        p = sub.add_parser(cmd)
        for a in args:
            p.add_argument(a)
        p.add_argument("out")
        if cmd == "compare":
            p.add_argument("--decisions")
    a = cli.parse_args()
    if a.cmd == "baseline":
        obj = seal("baseline", baselines(read(a.study), read(a.spec)))
    elif a.cmd == "sample":
        obj = seal("sample", recall(read(a.frame), read(a.plan)))
    elif a.cmd == "mapping":
        obj = seal("mapping", mappings(read(a.records), Path(a.records).parent))
    elif a.cmd == "extract":
        if a.part not in ("practice", "cases"):
            raise ValueError("choose cases or practice")
        obj = verified(a.frozen, a.pin, "sample")[a.part]
    else:
        data = verified(a.frozen, a.pin, "mapping")
        for record in data:
            for label in ("positive", "negative"):
                if (
                    bytes_hash((Path(a.frozen).parent / record[label]).read_bytes())
                    != record[label + "_hash"]
                ):
                    raise ValueError("changed mapping artwork")
        obj = (
            form(data, a.reviewer)
            if a.cmd == "form"
            else compare(
                data, [read(a.one), read(a.two)], read(a.decisions) if a.decisions else None
            )
        )
    save(a.out, obj)
    if isinstance(obj, dict) and "pin" in obj:
        print(obj["pin"])


if __name__ == "__main__":
    main()
