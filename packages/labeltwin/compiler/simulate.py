"""Change simulation: full recompute of every in-scope variant, before vs after (system_design §3.3;
FR-23, FR-24). Full recompute is the correctness oracle; no pruning (FR-26 is stretch).

Impact includes obligation deltas and printable content changes beyond the original frozen key.
Pure: reads the Dataset, never mutates it, and never touches a database.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from labeltwin.authoring.slots import plan_variant
from labeltwin.compiler.changes import ChangeSpec, apply_change
from labeltwin.compiler.closure import closure_diff
from labeltwin.compiler.compile import compile_obligations
from labeltwin.compiler.model import (
    ClosureReport,
    CompiledSet,
    LabelElement,
    LabelState,
    RuleSet,
    VariantContext,
    values_equal,
)
from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.enums import FactResolution
from labeltwin.domain.hashing import content_hash
from labeltwin.rules.loader import Dataset
from labeltwin.rules.schema import Rule

OBLIGATION_CHANGE = "OBLIGATION_CHANGE"
VALUE_CHANGE = "VALUE_CHANGE"
JUSTIFICATION_CHANGE = "JUSTIFICATION_CHANGE"
CLOSURE_ISSUE = "CLOSURE_ISSUE"
HEADER_CHANGE = "HEADER_CHANGE"
BARCODE_CONTENT_CHANGE = "BARCODE_CONTENT_CHANGE"
PRINTED_FIELD_CHANGE = "PRINTED_FIELD_CHANGE"
IMPACT_CATEGORIES = (
    OBLIGATION_CHANGE,
    VALUE_CHANGE,
    JUSTIFICATION_CHANGE,
    CLOSURE_ISSUE,
    HEADER_CHANGE,
    BARCODE_CONTENT_CHANGE,
    PRINTED_FIELD_CHANGE,
)
OBLIGATION_LEVEL = frozenset({OBLIGATION_CHANGE, VALUE_CHANGE, JUSTIFICATION_CHANGE, CLOSURE_ISSUE})


def printed_category(field: str) -> str:
    """Map a printable-field name from SlotPlan.printable_fields to its category."""
    if field.startswith("Barcode"):
        return BARCODE_CONTENT_CHANGE
    if field == "Printed header":
        return HEADER_CHANGE
    return PRINTED_FIELD_CHANGE


_DERIVED = frozenset({"impact_categories", "explanations"})


def _hashed(d: dict[str, Any]) -> dict[str, Any]:
    # impact_categories is derived from the other fields; keep it out of the hash so impact hashes
    # recorded before it existed (benchmark runs, ledger) stay comparable.
    return {k: v for k, v in d.items() if k not in _DERIVED}


@dataclass(frozen=True)
class VariantImpact:
    context: VariantContext
    created: tuple[str, ...]
    retired: tuple[str, ...]
    value_changed: tuple[str, ...]
    justification_changed: tuple[str, ...]
    closure_before: ClosureReport
    closure_after: ClosureReport
    new_issues: tuple[tuple[str, str], ...]  # (class, key) present after, not before
    pre_existing: tuple[tuple[str, str], ...]  # present before and after
    resolved: tuple[tuple[str, str], ...]  # present before, gone after
    before: CompiledSet
    after: CompiledSet
    printed_changes: dict[str, dict[str, tuple[str | None, str | None]]]

    @property
    def impact_categories(self) -> tuple[str, ...]:
        """Why this variant is flagged, as structured categories (D-005): obligation-level changes
        are kept apart from printed-only changes so a reviewer can see which kind of 'affected'
        applies. Derived from the fields above; adds no new decision."""
        cats: set[str] = set()
        if self.created or self.retired:
            cats.add(OBLIGATION_CHANGE)
        if self.value_changed:
            cats.add(VALUE_CHANGE)
        if self.justification_changed:
            cats.add(JUSTIFICATION_CHANGE)
        if self.new_issues:
            cats.add(CLOSURE_ISSUE)
        for fields in self.printed_changes.values():
            for field in fields:
                cats.add(printed_category(field))
        return tuple(c for c in IMPACT_CATEGORIES if c in cats)

    def explanations(self) -> list[dict[str, Any]]:
        """One row per reason, in plain terms, for the impact report (category, element, detail)."""
        rows: list[dict[str, Any]] = []
        for k in self.created:
            rows.append(
                {"category": OBLIGATION_CHANGE, "element_key": k, "detail": "newly required"}
            )
        for k in self.retired:
            rows.append(
                {"category": OBLIGATION_CHANGE, "element_key": k, "detail": "no longer required"}
            )
        for k in self.value_changed:
            rows.append(
                {"category": VALUE_CHANGE, "element_key": k, "detail": "required value changed"}
            )
        for k in self.justification_changed:
            rows.append(
                {
                    "category": JUSTIFICATION_CHANGE,
                    "element_key": k,
                    "detail": "justifying rules changed",
                }
            )
        for cls, k in self.new_issues:
            rows.append({"category": CLOSURE_ISSUE, "element_key": k, "detail": cls})
        for k, fields in sorted(self.printed_changes.items()):
            for field, (old, new) in sorted(fields.items()):
                rows.append(
                    {
                        "category": printed_category(field),
                        "element_key": k,
                        "detail": field,
                        "old": old,
                        "new": new,
                    }
                )
        return rows

    @property
    def impacted(self) -> bool:
        return bool(
            self.created
            or self.retired
            or self.value_changed
            or self.justification_changed
            or self.new_issues
            or self.printed_changes
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "variant_id": self.context.variant_id,
            **self.context.as_dict(),
            "impacted": self.impacted,
            "created": list(self.created),
            "retired": list(self.retired),
            "value_changed": list(self.value_changed),
            "justification_changed": list(self.justification_changed),
            "closure_before": self.closure_before.nonempty(),
            "closure_after": self.closure_after.nonempty(),
            "new_issues": [list(p) for p in self.new_issues],
            "pre_existing": [list(p) for p in self.pre_existing],
            "resolved": [list(p) for p in self.resolved],
            "why": _why(self),
            **({"printed_changes": self.printed_changes} if self.printed_changes else {}),
            "impact_categories": list(self.impact_categories),
            "explanations": self.explanations(),
        }


@dataclass(frozen=True)
class ImpactReport:
    change: Mapping[str, Any]
    baseline_revision: str
    before_ruleset_hash: str
    after_ruleset_hash: str
    variants: tuple[VariantImpact, ...]

    @property
    def impacted(self) -> list[VariantImpact]:
        return [v for v in self.variants if v.impacted]

    @property
    def unaffected_ids(self) -> list[str]:
        return [v.context.variant_id for v in self.variants if not v.impacted]

    @property
    def requires_human_review(self) -> bool:
        review = {"UNKNOWN", "JUDGMENT_REQUIRED", "CONFLICT", "ORPHAN_REVIEW"}
        return any(c in review for v in self.impacted for c, _ in v.closure_after.pairs())

    def as_dict(self) -> dict[str, Any]:
        return {
            "change": dict(self.change),
            "baseline_revision": self.baseline_revision,
            "before_ruleset_hash": self.before_ruleset_hash,
            "after_ruleset_hash": self.after_ruleset_hash,
            "variant_count": len(self.variants),
            "affected": [v.as_dict() for v in self.impacted],
            "unaffected_variant_ids": self.unaffected_ids,
            "requires_human_review": self.requires_human_review,
            "impact_hash": self.impact_hash,
        }

    @property
    def impact_hash(self) -> str:
        """Deterministic hash of the whole result (I-8); no timings or IDs inside."""
        return content_hash(
            {
                "change": dict(self.change),
                "variants": [
                    {**_hashed(v.as_dict()), "after_hash": v.after.content_hash}
                    for v in self.variants
                ],
                "rulesets": [self.before_ruleset_hash, self.after_ruleset_hash],
            }
        )


def baseline_label_states(ds: Dataset) -> dict[str, LabelState]:
    """The approved labels as printed at the baseline revision (ADR-012). Per-SKU values are
    resolved ONCE from the baseline facts; later fact changes never alter what is printed."""
    out: dict[str, LabelState] = {}
    rev = ds.baseline.revision
    for c in ds.family.variant_contexts():
        ctx = VariantContext(**c)
        (label_set,) = ds.baseline.set_for(ctx.market, ctx.pack_level, ctx.language)
        facts = ds.family.fact_view(ctx.sku, rev, ctx.pack_level)
        elements = {
            el.key: LabelElement(
                key=el.key,
                element_type=el.element_type,
                value=el.value.resolve(facts, ctx.language),
                justified_by=frozenset(el.justified_by),
                linked_facts=frozenset(el.linked_facts),
            )
            for el in label_set.elements
        }
        out[ctx.variant_id] = LabelState(variant=ctx, revision=rev, elements=elements)
    return out


def compile_variant(
    family: ProductFamily, revision: str, ctx: VariantContext, ruleset: RuleSet, on: date
) -> CompiledSet:
    facts = family.fact_view(ctx.sku, revision, ctx.pack_level)
    conflicts = frozenset(
        k
        for k, f in family.resolved_facts(ctx.sku, revision).items()
        if f.resolution == FactResolution.CONFLICT
    )
    return compile_obligations(facts, conflicts, ctx, ruleset, on)


def _printed_changes(
    ds: Dataset,
    family: ProductFamily,
    after_family: ProductFamily,
    before: CompiledSet,
    after: CompiledSet,
) -> dict[str, dict[str, tuple[str | None, str | None]]]:
    ctx = before.context
    rev = ds.baseline.revision
    old = plan_variant(ds, family, before, family.fact_view(ctx.sku, rev, ctx.pack_level))
    new = plan_variant(
        ds, after_family, after, after_family.fact_view(ctx.sku, rev, ctx.pack_level)
    )
    old_fields, new_fields = old.printable_fields(), new.printable_fields()
    changes: dict[str, dict[str, tuple[str | None, str | None]]] = {}
    for key, field in sorted(old_fields.keys() | new_fields.keys()):
        values = old_fields.get((key, field)), new_fields.get((key, field))
        if values[0] != values[1]:
            changes.setdefault(key, {})[field] = values
    return changes


@dataclass(frozen=True)
class StartingPoint:
    """The facts and rules a change starts from (ADR-021): the seeded data plus earlier committed
    changes, already applied. `in_effect_from` is the latest of those changes' effective dates;
    None means each SKU's snapshot date (the seeded state)."""

    family: ProductFamily
    rules: tuple[Rule, ...]
    in_effect_from: date | None = None


def simulate_change(
    ds: Dataset,
    change: ChangeSpec,
    effective_on: date,
    labels: Mapping[str, LabelState] | None = None,
    start: StartingPoint | None = None,
) -> ImpactReport:
    """Without `start` this is the seeded state, exactly as the frozen benchmark runs it."""
    rev = ds.baseline.revision
    labels = labels if labels is not None else baseline_label_states(ds)
    family = start.family if start else ds.family
    rules = list(start.rules) if start else list(ds.rules)
    from_date = start.in_effect_from if start else None
    after_family, after_rules = apply_change(family, rules, rev, change)
    before_set, after_set = RuleSet.active(rules), RuleSet.active(after_rules)
    variants = []
    for c in family.variant_contexts():  # FULL recompute: every in-scope variant
        ctx = VariantContext(**c)
        on_before = family.snapshot(ctx.sku, rev).effective_at.date()
        if from_date is not None:
            on_before = max(on_before, from_date)
        before = compile_variant(family, rev, ctx, before_set, on_before)
        after = compile_variant(after_family, rev, ctx, after_set, effective_on)
        label = labels[ctx.variant_id]
        cb, ca = closure_diff(before, label), closure_diff(after, label)
        b, a = before.obligations, after.obligations
        both = set(b) & set(a)
        variants.append(
            VariantImpact(
                context=ctx,
                created=tuple(sorted(set(a) - set(b))),
                retired=tuple(sorted(set(b) - set(a))),
                value_changed=tuple(
                    sorted(
                        k
                        for k in both
                        if not values_equal(b[k].required_value, a[k].required_value)
                    )
                ),
                justification_changed=tuple(
                    sorted(k for k in both if b[k].justifications != a[k].justifications)
                ),
                closure_before=cb,
                closure_after=ca,
                new_issues=tuple(sorted(ca.pairs() - cb.pairs())),
                pre_existing=tuple(sorted(ca.pairs() & cb.pairs())),
                resolved=tuple(sorted(cb.pairs() - ca.pairs())),
                before=before,
                after=after,
                printed_changes=_printed_changes(ds, family, after_family, before, after),
            )
        )
    return ImpactReport(
        change=change.model_dump(mode="json"),
        baseline_revision=rev,
        before_ruleset_hash=before_set.hash,
        after_ruleset_hash=after_set.hash,
        variants=tuple(variants),
    )


def _why(v: VariantImpact) -> list[dict[str, Any]]:
    """Rule references behind every created / changed obligation (the 'why' of PROJECT.md §6.1)."""
    keys = set(v.created) | set(v.value_changed) | set(v.justification_changed)
    return [
        {
            "element_key": k,
            "rules": sorted(v.after.obligations[k].justifications),
            "citations": [c for _, c in v.after.obligations[k].cited],
            "fact_keys": list(v.after.obligations[k].fact_keys),
        }
        for k in sorted(keys)
        if k in v.after.obligations
    ]
