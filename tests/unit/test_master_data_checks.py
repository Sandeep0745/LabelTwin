"""RA review Q2 and Q6: a printed name or representative must equal the approved master data."""

import dataclasses
from dataclasses import replace
from datetime import date

import pytest

from labeltwin.authoring.render import render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import load_dataset, load_proposed_rule
from labeltwin.verification.verify import verify_label

BASE = load_dataset()
DS = dataclasses.replace(
    BASE,
    rules=[
        *BASE.rules,
        load_proposed_rule("eu-device-name.yaml"),
        load_proposed_rule("eu-authorised-rep.yaml"),
    ],
)


def verify_against(altered: dict[str, str]) -> set[tuple[str, str]]:
    """Draw the true label, then check that drawing against a plan whose text for some elements
    differs from what was printed (as if the master data said something else)."""
    rev = DS.baseline.revision
    ctx = VariantContext("CVC-7020-15-1L", "unit", "EU", "de")
    compiled = compile_variant(DS.family, rev, ctx, RuleSet.active(DS.rules), date(2026, 12, 10))
    facts = DS.family.fact_view(ctx.sku, rev, "unit")
    plan = plan_variant(DS, DS.family, compiled, facts)
    drawn = render_label(plan, DS.templates["unit"])
    slots = tuple(replace(s, text=altered.get(s.element_key, s.text)) for s in plan.slots)
    report = verify_label(
        drawn.pdf,
        replace(plan, slots=slots),
        drawn.layout,
        compiled,
        facts,
        DEMO_PRODUCTION,
        known_symbols=tuple(s.key for s in DS.library.symbols),
    )
    return {(f.check_id, f.element_key or "") for f in report.findings if f.severity == "blocking"}


def test_the_label_as_drawn_matches_its_master_data() -> None:
    assert verify_against({}) == set()


@pytest.mark.parametrize("element", ["DEVICE_IDENTIFICATION", "AUTHORISED_REP_NAME"])
def test_a_printed_value_that_differs_from_the_master_is_blocked(element: str) -> None:
    blocked = verify_against({element: "Some Other Name Ltd"})
    assert any(el == element for _, el in blocked), blocked
