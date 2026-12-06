"""Read the frozen answer key and compare an ImpactReport against it (benchmark.md §2).

This module only READS the oracle. It never writes expectations, and nothing here may be used to
generate an answer key from compiler output (CLAUDE.md §6).
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from labeltwin.compiler.model import CLOSURE_CLASSES
from labeltwin.compiler.simulate import ImpactReport
from labeltwin.rules.loader import Dataset

DELTAS = ("created", "retired", "value_changed", "justification_changed")


@dataclass(frozen=True)
class OracleEvent:
    id: str
    split: str
    title: str
    change: dict[str, Any]
    expected: dict[str, dict[str, Any]]  # variant_id -> {deltas..., closure_after}
    baseline: dict[str, dict[str, list[str]]] = field(default_factory=dict)  # closure_before


def _expand(ds: Dataset, select: dict[str, Any]) -> list[str]:
    skus = set(select.get("skus") or [s.id for s in ds.family.skus])
    return [
        f"{c['sku']}:{c['pack_level']}:{c['market']}-{c['language']}"
        for c in ds.family.variant_contexts()
        if c["market"] == select["market"]
        and c["pack_level"] in select["pack_levels"]
        and c["sku"] in skus
    ]


def load_oracle(ds: Dataset, path: Path, splits: set[str]) -> list[OracleEvent]:
    with path.open(encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    baseline: dict[str, dict[str, list[str]]] = {}
    for block in doc["baseline_closure"]:
        for vid in _expand(ds, block["select"]):
            baseline[vid] = block["closure"]
    events = []
    for e in doc["events"]:
        if e["split"] not in splits:
            continue
        expected: dict[str, dict[str, Any]] = {}
        for vid, closure in baseline.items():  # unlisted variants: not impacted, closure unchanged
            expected[vid] = {**{d: [] for d in DELTAS}, "closure_after": closure, "listed": False}
        for block in e["expected"]:
            for vid in _expand(ds, block["select"]):
                expected[vid] = {
                    **{d: block.get(d, []) for d in DELTAS},
                    "closure_after": block.get("closure_after", {}),
                    "listed": True,
                }
        events.append(
            OracleEvent(e["id"], e["split"], e["title"], e["change"], expected, dict(baseline))
        )
    return events


def compare(report: ImpactReport, event: OracleEvent) -> list[str]:
    """Every disagreement between the report and the answer key (empty list = full agreement)."""
    problems = []
    for v in report.variants:
        vid = v.context.variant_id
        exp = event.expected[vid]
        actual = {
            "created": v.created,
            "retired": v.retired,
            "value_changed": v.value_changed,
            "justification_changed": v.justification_changed,
        }
        for d in DELTAS:
            if sorted(actual[d]) != sorted(exp[d]):
                problems.append(f"{vid} {d}: expected {sorted(exp[d])}, got {sorted(actual[d])}")
        for cls in CLOSURE_CLASSES:
            want = sorted(exp["closure_after"].get(cls, []))
            got = sorted(v.closure_after.issues[cls])
            if want != got:
                problems.append(f"{vid} closure {cls}: expected {want}, got {got}")
        if exp["listed"] != v.impacted:
            problems.append(f"{vid} impacted: expected {exp['listed']}, got {v.impacted}")
    return problems
