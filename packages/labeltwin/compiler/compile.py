"""Engine 1: the obligation compiler (system_design.md §3.2; FR-20, FR-21).

compile(facts, conflicting facts, context, rule set) -> required obligations + unresolved items.
It never receives, reads or queries an existing label (invariant I-1): what is required is derived
from facts and rules alone, so an element that exists on no label can still be required.
"""

from collections.abc import Mapping
from datetime import date
from typing import Any

from labeltwin.compiler.model import (
    CompiledSet,
    Obligation,
    RuleSet,
    Unresolved,
    UnresolvedKind,
    VariantContext,
    values_equal,
)
from labeltwin.domain.hashing import content_hash
from labeltwin.rules.schema import Outcome


def compile_obligations(
    facts: Mapping[str, Any],
    conflicting_facts: frozenset[str],
    ctx: VariantContext,
    ruleset: RuleSet,
    on: date,
) -> CompiledSet:
    required: dict[str, Obligation] = {}
    rule_conflicts: dict[str, set[str]] = {}
    unresolved: list[Unresolved] = []

    # A fact whose source systems disagree blocks every variant of its SKU (FR-04).
    for fact in sorted(conflicting_facts):
        unresolved.append(Unresolved(UnresolvedKind.CONFLICT, fact, "source systems disagree"))

    for rule in ruleset.active_for(ctx, on):
        blocked = sorted(rule.facts_used() & conflicting_facts)
        if blocked:
            # Never evaluate a rule on a fact we cannot trust; the CONFLICT above already blocks.
            continue
        result = rule.evaluate(facts, ctx.as_dict())
        if result.outcome == Outcome.UNKNOWN:
            unresolved.append(Unresolved(UnresolvedKind.UNKNOWN, rule.key, "applicability unknown"))
            continue
        if result.outcome == Outcome.NOT_APPLICABLE:
            continue
        for inst in result.obligations:
            if inst.value_unknown:
                unresolved.append(
                    Unresolved(
                        UnresolvedKind.UNKNOWN, rule.key, f"value of {inst.element_key} unknown"
                    )
                )
                continue
            ob = Obligation(
                element_key=inst.element_key,
                element_type=inst.element_type,
                required_value=inst.required_value,
                value_source=inst.value_source,
                constraint=inst.constraint,
                severity=inst.severity.value,
                judgment_required=inst.judgment_required,
                justifications=frozenset({rule.key}),
                cited=((rule.key, inst.justification.citation),),
                fact_keys=tuple(inst.justification.fact_keys),
            )
            key = ob.element_key
            if key in rule_conflicts:
                rule_conflicts[key].add(rule.key)
            elif key not in required:
                required[key] = ob
            elif values_equal(required[key].required_value, ob.required_value):
                prev = required[key]
                # Compatible rules: keep every justification (FR-21).
                required[key] = Obligation(
                    element_key=key,
                    element_type=prev.element_type,
                    required_value=prev.required_value,
                    value_source=prev.value_source,
                    constraint=prev.constraint or ob.constraint,
                    severity=min(prev.severity, ob.severity, key=_severity_rank),
                    judgment_required=prev.judgment_required or ob.judgment_required,
                    justifications=prev.justifications | ob.justifications,
                    cited=tuple(sorted(set(prev.cited) | set(ob.cited))),
                    fact_keys=tuple(sorted(set(prev.fact_keys) | set(ob.fact_keys))),
                )
            else:
                # Incompatible mandatory values: no arbitrary winner (FR-21).
                rule_conflicts[key] = set(required.pop(key).justifications) | {rule.key}

    for key, rules in sorted(rule_conflicts.items()):
        unresolved.append(
            Unresolved(
                UnresolvedKind.CONFLICT,
                key,
                "rules require different values: " + ", ".join(sorted(rules)),
            )
        )
    for key, ob in sorted(required.items()):
        if ob.judgment_required:
            unresolved.append(
                Unresolved(
                    UnresolvedKind.JUDGMENT_REQUIRED,
                    key,
                    "needs human judgment: " + ", ".join(sorted(ob.justifications)),
                )
            )

    return CompiledSet(
        context=ctx,
        obligations=dict(sorted(required.items())),
        unresolved=tuple(unresolved),
        ruleset_hash=ruleset.hash,
        facts_hash=content_hash({k: facts[k] for k in sorted(facts)}),
    )


def _severity_rank(severity: str) -> int:
    return {"blocking": 0, "review": 1, "info": 2}.get(severity, 0)
