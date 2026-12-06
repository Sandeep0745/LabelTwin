"""Baselines B2 (where-used) and B3 (rules on present fields) over EXISTING label content
(benchmark.md §3). B3 was added after the Phase 7 freeze (user decision, 22 Nov): POST-HOC.

B2: where-used search.

Input contract (fixed before any results):
  MAY use   existing label elements, each element's recorded links to product attributes
            (`linked_facts`), each element's recorded rule references (`justified_by`), and the
            change event (which attributes / pack GTIN / rule changed, for which SKUs).
  MAY NOT   evaluate rules or call the compiler.

So B2 can say "these existing elements, on these labels, are linked to what changed; revisit them",
but it cannot name an element that is on no label yet. That limitation is exactly what the primary
comparison measures (newly UNMET obligations). B2 is not crippled: it uses every link stored.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from labeltwin.compiler.changes import (
    ChangeSpec,
    FactsChange,
    ObservationsChange,
    PackGtinChange,
    RuleVersionChange,
    apply_change,
)
from labeltwin.compiler.model import LabelState, RuleSet, VariantContext, values_equal
from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.enums import FactResolution
from labeltwin.rules.loader import Dataset
from labeltwin.rules.schema import Outcome, Rule


@dataclass(frozen=True)
class WhereUsedResult:
    flagged: Mapping[str, tuple[str, ...]]  # variant_id -> existing element keys to revisit

    @property
    def variant_ids(self) -> list[str]:
        return sorted(self.flagged)


def where_used(labels: Mapping[str, LabelState], change: ChangeSpec) -> WhereUsedResult:
    flagged: dict[str, tuple[str, ...]] = {}
    for vid, label in sorted(labels.items()):
        v = label.variant
        hits: set[str] = set()
        for el in label.elements.values():
            if isinstance(change, FactsChange):
                in_scope = change.skus == "all" or v.sku in change.skus
                if in_scope and el.linked_facts & set(change.set):
                    hits.add(el.key)
            elif isinstance(change, ObservationsChange):
                if v.sku == change.sku and change.field_key in el.linked_facts:
                    hits.add(el.key)
            elif isinstance(change, PackGtinChange):
                if (
                    v.sku == change.sku
                    and v.pack_level == change.pack_level.value
                    and "approved_gtin" in el.linked_facts
                ):
                    hits.add(el.key)
            elif isinstance(change, RuleVersionChange) and any(
                ref.split("@")[0] == change.rule_id for ref in el.justified_by
            ):
                hits.add(el.key)
        if hits:
            flagged[vid] = tuple(sorted(hits))
    return WhereUsedResult(flagged)


# ---- B3: rules on present fields ----
#
# Input contract (fixed before any B3 result, 22 Nov; benchmark.md §3):
#   MAY use   the elements already on each label and the rules THOSE elements cite
#             (`justified_by`), evaluated on the facts before and after the change (rule
#             versions from the change, effective dates as the compiler uses them).
#   MAY NOT   evaluate any rule an existing element does not cite, compile the full obligation
#             set, or run closure. So, like B2, it can never name an element no label has yet.
#
# An existing element is flagged when, across the rules it cites: it stops being required
# (retired), its required value changes, the set of rule versions requiring it changes, or a
# cited rule can no longer be evaluated (UNKNOWN, unknown value, or a conflicting fact).

_Required = dict[str, Any]  # rule key -> required value for this element
_UNEVALUABLE = "UNEVALUABLE"


def _facts(
    family: ProductFamily, revision: str, ctx: VariantContext
) -> tuple[dict[str, Any], set[str]]:
    facts = family.fact_view(ctx.sku, revision, ctx.pack_level)
    conflicts = {
        k
        for k, f in family.resolved_facts(ctx.sku, revision).items()
        if f.resolution == FactResolution.CONFLICT
    }
    return facts, conflicts


def _requirement(
    key: str, rules: list[Rule], facts: Mapping[str, Any], conflicts: set[str], ctx: VariantContext
) -> _Required | str:
    required: _Required = {}
    for rule in rules:
        if rule.facts_used() & conflicts:
            return _UNEVALUABLE
        result = rule.evaluate(facts, ctx.as_dict())
        if result.outcome == Outcome.UNKNOWN:
            return _UNEVALUABLE
        for inst in result.obligations:
            if inst.element_key != key:
                continue
            if inst.value_unknown:
                return _UNEVALUABLE
            required[rule.key] = inst.required_value
    return required


def rules_on_present_fields(
    ds: Dataset, labels: Mapping[str, LabelState], change: ChangeSpec, effective_on: date
) -> WhereUsedResult:
    rev = ds.baseline.revision
    after_family, after_rules = apply_change(ds.family, list(ds.rules), rev, change)
    before_set, after_set = RuleSet.active(ds.rules), RuleSet.active(after_rules)
    flagged: dict[str, tuple[str, ...]] = {}
    for vid, label in sorted(labels.items()):
        ctx = label.variant
        on_before = ds.family.snapshot(ctx.sku, rev).effective_at.date()
        before_rules = {r.id: r for r in before_set.active_for(ctx, on_before)}
        after_by_id = {r.id: r for r in after_set.active_for(ctx, effective_on)}
        facts_b, conflicts_b = _facts(ds.family, rev, ctx)
        facts_a, conflicts_a = _facts(after_family, rev, ctx)
        hits: set[str] = set()
        for el in label.elements.values():
            cited = sorted({ref.split("@")[0] for ref in el.justified_by})
            if not cited:
                continue  # no rule to re-evaluate: B3 says nothing about this element
            before = _requirement(
                el.key,
                [before_rules[i] for i in cited if i in before_rules],
                facts_b,
                conflicts_b,
                ctx,
            )
            after = _requirement(
                el.key,
                [after_by_id[i] for i in cited if i in after_by_id],
                facts_a,
                conflicts_a,
                ctx,
            )
            if isinstance(after, str) or isinstance(before, str):
                if before != after:
                    hits.add(el.key)  # became (or stopped being) unevaluable: needs a look
            elif set(before) != set(after):
                hits.add(el.key)  # retired, newly required by a cited rule, or version moved
            elif any(not values_equal(before[k], after[k]) for k in before):
                hits.add(el.key)  # required value changed
        if hits:
            flagged[vid] = tuple(sorted(hits))
    return WhereUsedResult(flagged)
