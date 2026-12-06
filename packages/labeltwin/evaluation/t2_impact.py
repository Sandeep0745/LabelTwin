"""T2 change-impact suite (benchmark.md §1, §3, §6): LabelTwin (F) vs where-used (B2) and, added
post-hoc on 22 Nov, rules on present fields (B3), against the frozen, hand-written answer key.

Unit of scoring is a (event, variant, element) pair per class. Primary metric (pre-declared):
recall of NEWLY UNMET pairs = closure_after UNMET minus the variant's baseline UNMET. B2 can only
revisit elements that already exist on a label, so it is also scored where it can compete:
which variants need attention, and which EXISTING elements need attention.
"""

import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from labeltwin.compiler.changes import parse_change
from labeltwin.compiler.model import CLOSURE_CLASSES
from labeltwin.compiler.simulate import baseline_label_states, simulate_change
from labeltwin.evaluation.baselines import rules_on_present_fields, where_used
from labeltwin.evaluation.oracle import DELTAS, OracleEvent
from labeltwin.rules.loader import Dataset

ON = date(2026, 11, 25)
Pair = tuple[str, str, str]  # (event, variant, element-or-key)


@dataclass
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def add(self, expected: set[Pair], predicted: set[Pair]) -> None:
        self.tp += len(expected & predicted)
        self.fp += len(predicted - expected)
        self.fn += len(expected - predicted)

    def as_dict(self) -> dict[str, int]:
        return {"tp": self.tp, "fp": self.fp, "fn": self.fn}


@dataclass
class T2Result:
    oracle_rows: list[dict[str, Any]]
    full_rows: list[dict[str, Any]]
    where_used_rows: list[dict[str, Any]]
    full: dict[str, Counts]  # metric -> counts
    where_used: dict[str, Counts]
    disagreements: list[str]
    impact_hashes: dict[str, list[str]]
    timings_ms: dict[str, float]
    ablations: dict[str, dict[str, Counts]] = field(default_factory=dict)
    rules_present_rows: list[dict[str, Any]] = field(default_factory=list)
    rules_present: dict[str, Counts] = field(default_factory=dict)  # B3 (post-hoc)
    # "<F|B2|B3>:<metric>" -> event -> counts, for cluster-aware intervals (clusters = events)
    by_event: dict[str, dict[str, Counts]] = field(default_factory=dict)


# Pre-declared ablations (benchmark.md §3): each removes one detection component from F's output.
ABLATIONS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # name: (delta fields removed, closure classes removed from new issues)
    "minus_unmet": (frozenset({"created"}), frozenset({"UNMET"})),
    "minus_orphan": (frozenset({"retired"}), frozenset({"ORPHAN_REVIEW"})),
    "minus_justification_drift": (
        frozenset({"justification_changed"}),
        frozenset({"JUSTIFICATION_DRIFT"}),
    ),
}
ABLATION_METRICS = ("newly_unmet", "variants_impacted", "existing_elements")
BASELINE_METRICS = ABLATION_METRICS  # where B2 and B3 are scored


def _rows(kind: str, pairs: Iterable[Pair], cls: str) -> list[dict[str, Any]]:
    return [
        {"source": kind, "event": e, "variant": v, "class": cls, "key": k}
        for e, v, k in sorted(pairs)
    ]


def run_t2(ds: Dataset, events: list[OracleEvent], repeats: int = 2) -> T2Result:
    labels = baseline_label_states(ds)
    metrics = ["newly_unmet", *CLOSURE_CLASSES, *DELTAS, "variants_impacted", "existing_elements"]
    full = {m: Counts() for m in metrics}
    wu = {m: Counts() for m in ("newly_unmet", "variants_impacted", "existing_elements")}
    res = T2Result([], [], [], full, wu, [], {}, {})
    res.ablations = {a: {m: Counts() for m in ABLATION_METRICS} for a in ABLATIONS}
    res.rules_present = {m: Counts() for m in BASELINE_METRICS}
    for ev in events:
        change = parse_change(ev.change)
        started = time.perf_counter()
        report = simulate_change(ds, change, ON, labels)
        res.timings_ms[ev.id] = (time.perf_counter() - started) * 1000
        res.impact_hashes[ev.id] = [report.impact_hash] + [
            simulate_change(ds, change, ON, labels).impact_hash for _ in range(repeats - 1)
        ]
        b2 = where_used(labels, change)
        b3 = rules_on_present_fields(ds, labels, change, ON)
        exp: dict[str, set[Pair]] = {m: set() for m in metrics}
        got: dict[str, set[Pair]] = {m: set() for m in metrics}
        for v in report.variants:
            vid = v.context.variant_id
            e = ev.expected[vid]
            base_unmet = set(ev.baseline.get(vid, {}).get("UNMET", []))
            exp["newly_unmet"] |= {
                (ev.id, vid, k) for k in set(e["closure_after"].get("UNMET", [])) - base_unmet
            }
            got["newly_unmet"] |= {(ev.id, vid, k) for c, k in v.new_issues if c == "UNMET"}
            for cls in CLOSURE_CLASSES:
                exp[cls] |= {(ev.id, vid, k) for k in e["closure_after"].get(cls, [])}
                got[cls] |= {(ev.id, vid, k) for k in v.closure_after.issues[cls]}
            actual = {
                "created": v.created,
                "retired": v.retired,
                "value_changed": v.value_changed,
                "justification_changed": v.justification_changed,
            }
            for d in DELTAS:
                exp[d] |= {(ev.id, vid, k) for k in e[d]}
                got[d] |= {(ev.id, vid, k) for k in actual[d]}
            if e["listed"]:
                exp["variants_impacted"].add((ev.id, vid, "*"))
            if v.impacted:
                got["variants_impacted"].add((ev.id, vid, "*"))
            # existing elements that need attention: retired, value or justification changed
            for d in ("retired", "value_changed", "justification_changed"):
                exp["existing_elements"] |= {(ev.id, vid, k) for k in e[d]}
                got["existing_elements"] |= {(ev.id, vid, k) for k in actual[d]}
        for name, (gone_deltas, gone_classes) in ABLATIONS.items():
            abl: dict[str, set[Pair]] = {m: set() for m in ABLATION_METRICS}
            for v in report.variants:
                vid = v.context.variant_id
                kept = {
                    "created": () if "created" in gone_deltas else v.created,
                    "retired": () if "retired" in gone_deltas else v.retired,
                    "value_changed": v.value_changed,
                    "justification_changed": ()
                    if "justification_changed" in gone_deltas
                    else v.justification_changed,
                }
                issues = [(c, k) for c, k in v.new_issues if c not in gone_classes]
                if "UNMET" not in gone_classes:
                    abl["newly_unmet"] |= {(ev.id, vid, k) for c, k in issues if c == "UNMET"}
                if any(kept.values()) or issues or v.printed_changes:
                    abl["variants_impacted"].add((ev.id, vid, "*"))
                for d in ("retired", "value_changed", "justification_changed"):
                    abl["existing_elements"] |= {(ev.id, vid, k) for k in kept[d]}
            for m in ABLATION_METRICS:
                res.ablations[name][m].add(exp[m], abl[m])
        b2_got = {
            "newly_unmet": set(),  # where-used cannot name an element no label has yet
            "variants_impacted": {(ev.id, vid, "*") for vid in b2.flagged},
            "existing_elements": {
                (ev.id, vid, k) for vid, keys in b2.flagged.items() for k in keys
            },
        }
        b3_got = {
            "newly_unmet": set(),  # like B2, it never names an element no label has yet
            "variants_impacted": {(ev.id, vid, "*") for vid in b3.flagged},
            "existing_elements": {
                (ev.id, vid, k) for vid, keys in b3.flagged.items() for k in keys
            },
        }
        for m in BASELINE_METRICS:
            for source, pairs in (("F", got[m]), ("B2", b2_got[m]), ("B3", b3_got[m])):
                res.by_event.setdefault(f"{source}:{m}", {}).setdefault(ev.id, Counts()).add(
                    exp[m], pairs
                )
            res.rules_present[m].add(exp[m], b3_got[m])
            res.rules_present_rows += _rows("rules_present", b3_got[m], m)
        for m in metrics:
            full[m].add(exp[m], got[m])
            res.oracle_rows += _rows("oracle", exp[m], m)
            res.full_rows += _rows("full", got[m], m)
            for pair in sorted(exp[m] - got[m]):
                res.disagreements.append(f"{ev.id} {m}: MISSED {pair[1]} {pair[2]}")
            for pair in sorted(got[m] - exp[m]):
                res.disagreements.append(f"{ev.id} {m}: EXTRA {pair[1]} {pair[2]}")
        for m, pairs in b2_got.items():
            wu[m].add(exp[m], pairs)
            res.where_used_rows += _rows("where_used", pairs, m)
    return res
