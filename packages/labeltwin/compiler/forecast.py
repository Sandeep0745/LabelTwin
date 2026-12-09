"""Change forecast: which labels in effect would fail if a rule or the product changed? (FR-80,
ADR-050; case study approach #8).

Every row is one possible change, run through the ordinary simulation against the labels in effect:
  NEW_RULE   a reviewed rule that is not in effect yet is added (and all of one market together)
  RULE_TEXT  a rule in effect asks for other content than today. What the new text will say is not
             known, so everything the rule requires now counts as out of date
  PRODUCT    a product fact with a fixed list of values takes another value of that list
Not machine learning and not a probability: it says what would happen, never how likely it is.
Pure: reads the Dataset and the labels, changes nothing.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Any, Literal

from labeltwin.compiler.changes import ChangeError, parse_change
from labeltwin.compiler.closure import closure_diff
from labeltwin.compiler.model import (
    UNMET,
    VALUE_DRIFT,
    CompiledSet,
    LabelState,
    RuleSet,
    VariantContext,
)
from labeltwin.compiler.simulate import (
    ImpactReport,
    StartingPoint,
    compile_variant,
    simulate_change,
)
from labeltwin.domain.catalog import ProductFamily
from labeltwin.rules.loader import Dataset
from labeltwin.rules.schema import Rule

Kind = Literal["NEW_RULE", "RULE_TEXT", "PRODUCT"]
State = Literal["FAILS", "REVIEW", "SAME"]
Pair = tuple[str, str]  # (closure class, key)
OTHER_CONTENT = {"changed_by_forecast": True}  # equal to nothing a label can carry


@dataclass(frozen=True)
class Cell:
    """What one change means for one label."""

    missing: tuple[str, ...] = ()  # required, but not on the label
    outdated: tuple[str, ...] = ()  # on the label, but with other content than required
    review: tuple[Pair, ...] = ()  # a person has to look, e.g. print that no rule asks for now
    reprint: tuple[str, ...] = ()  # only the print changes, e.g. a date in the barcode

    @property
    def state(self) -> State:
        if self.missing or self.outdated:
            return "FAILS"
        return "REVIEW" if self.review or self.reprint else "SAME"

    def as_dict(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "missing": list(self.missing),
            "outdated": list(self.outdated),
            "review": [list(p) for p in self.review],
            "reprint": list(self.reprint),
        }


@dataclass(frozen=True)
class Row:
    id: str
    kind: Kind
    title: str
    cells: Mapping[str, Cell]  # variant id -> cell, every label
    rules: tuple[str, ...] = ()
    market: str | None = None
    citations: tuple[str, ...] = ()
    change: Mapping[str, Any] | None = None  # for POST /changes/simulate; None: not a real change
    report: ImpactReport | None = None

    def count(self, state: State) -> int:
        return sum(c.state == state for c in self.cells.values())


@dataclass(frozen=True)
class Forecast:
    on: date
    today: Mapping[str, Cell]  # what is open before any change
    rows: tuple[Row, ...]
    skipped: tuple[tuple[str, str], ...]  # (title, why it could not be calculated)


def _cell(pairs: Iterable[Pair], required: CompiledSet, reprint: Iterable[str] = ()) -> Cell:
    """Only what blocks a release fails a label; everything else is for a person to look at."""
    out: dict[str, list[str]] = {UNMET: [], VALUE_DRIFT: []}
    review: list[Pair] = []
    for cls, key in sorted(pairs):
        ob = required.obligations.get(key)
        if cls in out and ob is not None and ob.severity == "blocking":
            out[cls].append(key)
        else:
            review.append((cls, key))
    named = {*out[UNMET], *out[VALUE_DRIFT], *(k for _, k in review)}
    return Cell(
        tuple(out[UNMET]),
        tuple(out[VALUE_DRIFT]),
        tuple(review),
        tuple(sorted(set(reprint) - named)),
    )


def _proposals(waiting: Sequence[tuple[str, Rule]]) -> list[dict[str, Any]]:
    """One row per reviewed rule that is not in effect, and one per market for all of them."""
    rows = []
    for market in sorted({r.jurisdiction.value for _, r in waiting}):
        here = [(name, r) for name, r in waiting if r.jurisdiction.value == market]
        refs = [{"rule_file": name, "content_hash": r.content_hash} for name, r in here]
        groups: list[tuple[list[Rule], dict[str, Any]]] = [
            ([r], {"type": "rule_add", **ref}) for (_, r), ref in zip(here, refs, strict=True)
        ]
        if len(here) > 1:
            groups.insert(0, ([r for _, r in here], {"type": "rules_add", "rules": refs}))
        for members, change in groups:
            alone = members[0] if len(members) == 1 else None
            rows.append(
                {
                    "id": f"new-rule:{alone.id if alone else market}",
                    "kind": "NEW_RULE",
                    "title": alone.title if alone else f"All {len(members)} new {market} rules",
                    "rules": tuple(r.key for r in members),
                    "market": market,
                    "citations": tuple(r.source.citation for r in members),
                    "change": change,
                }
            )
    return rows


def _product_changes(family: ProductFamily, revision: str) -> list[dict[str, Any]]:
    """Every other value of the facts that have a fixed list of values."""
    rows = []
    for key, spec in family.fact_vocabulary.items():
        now = {
            fact.value
            for sku in family.skus
            if (fact := family.resolved_facts(sku.id, revision).get(key)) is not None
        }
        for value in spec.allowed or ():
            if now and now != {value}:
                name = spec.description.split(" (")[0].split(",")[0]
                rows.append(
                    {
                        "id": f"product:{key}={value}",
                        "kind": "PRODUCT",
                        "title": f"{name}: {value}",
                        "change": {"type": "facts", "skus": "all", "set": {key: value}},
                    }
                )
    return rows


def _rule_text(rule: Rule, compiled: CompiledSet) -> CompiledSet:
    """The same requirements, but everything this rule asks for has other content."""
    return replace(
        compiled,
        obligations={
            k: replace(ob, required_value=OTHER_CONTENT) if rule.key in ob.justifications else ob
            for k, ob in compiled.obligations.items()
        },
    )


def forecast(
    ds: Dataset,
    start: StartingPoint,
    labels: Mapping[str, LabelState],
    proposed: Sequence[tuple[str, Rule]],
    on: date,
) -> Forecast:
    """`proposed`: (file name, rule) of the reviewed rules in curated_rules/proposed/."""
    rev, family = ds.baseline.revision, start.family
    ruleset = RuleSet.active(start.rules)
    now: dict[str, CompiledSet] = {}
    for c in family.variant_contexts():
        ctx = VariantContext(**c)
        now[ctx.variant_id] = compile_variant(family, rev, ctx, ruleset, on)
    open_now = {vid: closure_diff(s, labels[vid]).pairs() for vid, s in now.items()}

    rows: list[Row] = []
    skipped: list[tuple[str, str]] = []
    known = {r.id for r in start.rules}
    waiting = []
    for name, rule in proposed:
        unknown = sorted(rule.facts_used() - set(family.all_vocabulary))
        if unknown:
            skipped.append((rule.title, f"the product data has no {', '.join(unknown)}"))
        elif rule.id not in known:
            waiting.append((name, rule))
    for plan in [*_proposals(waiting), *_product_changes(family, rev)]:
        try:
            report = simulate_change(ds, parse_change(plan["change"]), on, labels, start)
        except ChangeError as exc:
            skipped.append((plan["title"], str(exc)))
            continue
        cells = {
            v.context.variant_id: _cell(v.new_issues, v.after, v.printed_changes)
            for v in report.variants
        }
        rows.append(Row(**plan, cells=cells, report=report))
    for rule in ruleset.rules:
        if not rule.in_effect(on):
            continue
        cells = {}
        for vid, compiled in now.items():
            after = _rule_text(rule, compiled)
            cells[vid] = _cell(closure_diff(after, labels[vid]).pairs() - open_now[vid], after)
        rows.append(
            Row(
                id=f"rule-text:{rule.id}",
                kind="RULE_TEXT",
                title=rule.title,
                cells=cells,
                rules=(rule.key,),
                market=rule.jurisdiction.value,
                citations=(rule.source.citation,),
            )
        )
    order = {"NEW_RULE": 0, "RULE_TEXT": 1, "PRODUCT": 2}
    rows.sort(key=lambda r: (order[r.kind], -r.count("FAILS"), -r.count("REVIEW")))
    today = {vid: _cell(open_now[vid], now[vid]) for vid in now}
    return Forecast(on, today, tuple(rows), tuple(skipped))
