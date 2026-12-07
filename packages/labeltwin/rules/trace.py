"""Trace one label element: product facts -> rule -> required output (gate G0, FR-56 precursor).

Evaluates rules one at a time and reports each rule's lifecycle status, so it is honest about
rules that are not yet approved. Combining rules into a compiled obligation set (conflicts,
closure against an existing label) is the compiler's job in Phase 2.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

from labeltwin.domain.catalog import PACK_FACTS
from labeltwin.rules.loader import FAMILY_FILE, Dataset
from labeltwin.rules.schema import ObligationInstance, Outcome, Rule


@dataclass(frozen=True)
class FactLink:
    key: str
    value: Any
    resolution: str
    source_ref: str


@dataclass(frozen=True)
class TraceLink:
    rule: Rule
    outcome: Outcome
    obligation: ObligationInstance
    facts: list[FactLink]


@dataclass(frozen=True)
class TraceResult:
    context: dict[str, str]
    revision: str
    element_key: str
    links: list[TraceLink]
    undecided_rules: list[str]  # rules that could produce the element but returned UNKNOWN


def trace_element(
    ds: Dataset,
    *,
    sku: str,
    revision: str,
    market: str,
    pack_level: str,
    language: str,
    element_key: str,
) -> TraceResult:
    facts = ds.family.fact_view(sku, revision, pack_level)
    resolved = ds.family.resolved_facts(sku, revision)
    ctx = {"sku": sku, "market": market, "pack_level": pack_level, "language": language}
    on: date = ds.family.snapshot(sku, revision).effective_at.date()
    base = f"data/{FAMILY_FILE}"

    def fact_link(key: str) -> FactLink:
        if key in PACK_FACTS:
            return FactLink(key, facts.get(key), "RESOLVED", f"{base}#skus/{sku}/pack_levels")
        rf = resolved.get(key)
        if rf is None:
            return FactLink(key, None, "MISSING", f"{base} (not defined)")
        where = {
            "operator_facts": f"{base}#operator_facts/{key}",
            "family_facts": f"{base}#family_facts/{key}",
            "sku_snapshot": f"{base}#skus/{sku}/{revision}/{key}",
            "observations": f"{base}#observations/{sku}/{revision}/{key}",
        }[rf.origin]
        return FactLink(key, rf.value, rf.resolution.value, where)

    links: list[TraceLink] = []
    undecided: list[str] = []
    for rule in ds.rules:
        if rule.jurisdiction.value != market or not rule.in_effect(on):
            continue
        if not any(o.element_key == element_key for o in rule.obligations):
            continue
        result = rule.evaluate(facts, ctx)
        if result.outcome == Outcome.UNKNOWN:
            undecided.append(rule.key)
        for ob in result.obligations:
            if ob.element_key == element_key:
                links.append(
                    TraceLink(
                        rule, result.outcome, ob, [fact_link(k) for k in ob.justification.fact_keys]
                    )
                )
    return TraceResult(
        context=ctx,
        revision=revision,
        element_key=element_key,
        links=links,
        undecided_rules=undecided,
    )
