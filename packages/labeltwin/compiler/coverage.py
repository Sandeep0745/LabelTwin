"""Requirements the project already knows about but has not put in force (ADR-038).

Rules in curated_rules/proposed/ carry a checked citation but are not active, so a label can pass
every active check and still miss something a regulation asks for. That must be said next to the
result, not only in the documentation. Nothing here changes what a label has to contain.

Rules whose basis is project policy (`basis: demo`) are not regulatory gaps and are left out.
"""

from dataclasses import dataclass
from datetime import date

from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.domain.catalog import ProductFamily
from labeltwin.rules.loader import DatasetError, load_proposed_rule, proposed_rule_files
from labeltwin.rules.schema import Rule


@dataclass(frozen=True)
class CoverageGap:
    rule: str
    title: str
    citation: str
    elements: tuple[str, ...]  # what the label would also need


def _candidates(in_force: set[str], market: str, on: date) -> list[Rule]:
    out = []
    for name in proposed_rule_files():
        try:
            rule = load_proposed_rule(name)
        except DatasetError:
            continue  # not reviewed: GET /rules/proposed lists it with the reason
        if (
            rule.id not in in_force
            and rule.source.basis == "regulation"
            and rule.jurisdiction.value == market
            and rule.effective_from <= on
        ):
            out.append(rule)
    return out


def coverage_gaps(
    family: ProductFamily, revision: str, ctx: VariantContext, rules: RuleSet, on: date
) -> list[CoverageGap]:
    """Reviewed regulatory rules that apply to this variant, or may apply because a product fact
    is unknown, but are not in force for it."""
    now = compile_variant(family, revision, ctx, rules, on)
    open_now = {(u.kind, u.key) for u in now.unresolved}
    gaps = []
    for rule in _candidates({r.id for r in rules.rules}, ctx.market, on):
        then = compile_variant(family, revision, ctx, RuleSet.active([*rules.rules, rule]), on)
        new = set(then.obligations) - set(now.obligations)
        undecided = any((u.kind, u.key) not in open_now for u in then.unresolved)
        if undecided:
            new |= {o.element_key for o in rule.obligations} - set(now.obligations)
        if new:
            gaps.append(CoverageGap(rule.key, rule.title, rule.source.citation, tuple(sorted(new))))
    return gaps
