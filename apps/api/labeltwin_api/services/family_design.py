"""Bounded minimum-change search over verified, rendered family design alternatives."""

from collections.abc import Callable
from itertools import combinations, product
from math import prod
from typing import Any

LIMIT = 4096
MAX_ITERATIONS = 128


def inspect_layout(
    layout: dict[str, str],
    originals: dict[str, dict[str, Any]],
    proofs: dict[str, dict[str, Any]],
    measure: Callable[[str], dict[str, Any]],
    new_sku: str,
) -> dict[str, Any]:
    readings = {s: measure(k) for s, k in layout.items()}
    blocked = [s for s, m in readings.items() if m["blocking"]]
    conflicts = []
    for a, b in combinations(sorted(layout), 2):
        left, right = originals[a], originals[b]
        if (
            a in blocked
            or b in blocked
            or left["length_cm"] != right["length_cm"]
            or left["lumen_count"] != right["lumen_count"]
            or abs(left["french_size"] - right["french_size"]) > 2
        ):
            continue
        if (
            abs(readings[a]["header_pt"] - readings[b]["header_pt"]) < 2
            or abs(readings[a]["ink_height_pt"] - readings[b]["ink_height_pt"]) < 1
        ):
            conflicts.append([a, b])
    reopened = [
        s
        for s, k in layout.items()
        if s != new_sku and proofs[k]["pdf_hash"] != originals[s]["pdf_hash"]
    ]
    return dict(
        layout=layout,
        blocked=blocked,
        conflicts=conflicts,
        reopened=reopened,
        measurements=readings,
    )


def evaluate_family(
    originals: dict[str, dict[str, Any]],
    proof_keys: dict[str, tuple[str, ...]],
    proofs: dict[str, dict[str, Any]],
    new_sku: str,
    measure: Callable[[str], dict[str, Any]],
    shelf_gate: Callable[[dict[str, str]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    groups: dict[tuple[int, int], list[str]] = {}
    for s in sorted(originals):
        p = originals[s]
        group = (0, 0) if shelf_gate else (p["length_cm"], p["lumen_count"])
        groups.setdefault(group, []).append(s)
    chosen: dict[str, str] = {}
    searches = []
    for skus in groups.values():
        trials: list[dict[str, Any]] = []
        group_record: dict[str, Any] = {"skus": skus, "alternatives": trials, "status": "EXHAUSTED"}
        searches.append(group_record)
        domains = [proof_keys[s] for s in skus]
        if prod(map(len, domains)) > LIMIT:
            group_record["status"] = "SEARCH_SPACE_LIMIT"
            continue

        def rank(
            keys: tuple[str, ...], skus: list[str] = skus, domains: list[tuple[str, ...]] = domains
        ) -> tuple[int, int, tuple[str, ...]]:
            return (
                sum(
                    s != new_sku and proofs[k]["pdf_hash"] != originals[s]["pdf_hash"]
                    for s, k in zip(skus, keys, strict=True)
                ),
                sum(domain.index(k) for domain, k in zip(domains, keys, strict=True)),
                keys,
            )

        nogoods: set[frozenset[str]] = set()
        for keys in sorted(product(*domains), key=rank):
            if any(bad.issubset(keys) for bad in nogoods):
                continue
            if len(trials) >= MAX_ITERATIONS:
                group_record["status"] = "ITERATION_LIMIT"
                break
            layout = dict(zip(skus, keys, strict=True))
            trial = inspect_layout(layout, originals, proofs, measure, new_sku)
            trials.append(trial)
            rejected = [frozenset([layout[s]]) for s in trial["blocked"]]
            rejected.extend(frozenset(layout[s] for s in pair) for pair in trial["conflicts"])
            if not rejected and shelf_gate:
                trial["risk"] = shelf_gate(layout)
                if not trial["risk"]["accepted"]:
                    rejected.append(frozenset(keys))
            trial["exclusions"] = [sorted(bad) for bad in rejected]
            if not rejected:
                chosen.update(layout)
                group_record["status"] = "VERIFIED"
                break
            nogoods.update(rejected)
    ok = len(chosen) == len(originals)
    return dict(
        policy="us-unit-rendered-gauge-v2",
        pairs_checked=len(originals) * (len(originals) - 1) // 2,
        family_size=len(originals),
        family_layouts=prod(len(v) for v in proof_keys.values()),
        status="RECOMMEND" if ok else "ESCALATE",
        layout=chosen if ok else {},
        reopened=[
            s
            for s, k in chosen.items()
            if s != new_sku and proofs[k]["pdf_hash"] != originals[s]["pdf_hash"]
        ]
        if ok
        else [],
        groups=searches,
        iteration_limit=MAX_ITERATIONS,
        assignment_limit=LIMIT,
    )
