"""Scorecard phase 3 (ADR-056): MDR 23.2(a) and 23.2(b) as proposed rules."""

import dataclasses
from datetime import date

from labeltwin.authoring.render import render_label
from labeltwin.authoring.slots import plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import load_dataset, load_proposed_rule

BASE = load_dataset()
DS = dataclasses.replace(
    BASE,
    rules=[
        *BASE.rules,
        load_proposed_rule("eu-device-name.yaml"),
        load_proposed_rule("eu-package-contents.yaml"),
    ],
)


def plan(pack: str):  # type: ignore[no-untyped-def]
    rev = DS.baseline.revision
    ctx = VariantContext("CVC-7020-15-1L", pack, "EU", "de")
    compiled = compile_variant(DS.family, rev, ctx, RuleSet.active(DS.rules), date(2026, 12, 9))
    return plan_variant(DS, DS.family, compiled, DS.family.fact_view(ctx.sku, rev, pack))


def test_the_name_rule_justifies_the_header_instead_of_printing_the_name_twice() -> None:
    p = plan("unit")
    header = p.slots[0]
    assert header.element_key == "DEVICE_IDENTIFICATION" and header.obligation
    assert header.justifications == ("EU-DEVICE-NAME@1.0",)
    assert sum("CentraLine Demo CVC" in s.text for s in p.slots) == 1
    assert p.issues == ()


def test_the_shelf_pack_says_what_it_holds_in_a_way_every_language_reads() -> None:
    p = plan("shelf")
    contents = next(s for s in p.slots if s.element_key == "PACKAGE_CONTENTS")
    assert contents.text == "5 × CentraLine Demo CVC" and contents.value == 5
    assert all(s.element_key != "PACKAGE_CONTENTS" for s in plan("unit").slots)
    render_label(p, DS.templates["shelf"])  # fits the shelf template


def test_neither_rule_is_active_on_its_own() -> None:
    active = {r.key for r in BASE.rules}
    assert {"EU-DEVICE-NAME@1.0", "EU-PACKAGE-CONTENTS@1.0"}.isdisjoint(active)


def test_a_custom_made_device_gets_the_words_in_each_language_and_loses_the_ce_mark() -> None:
    family = DS.family.model_copy(
        update={"family_facts": {**DS.family.family_facts, "custom_made_device": True}}
    )
    custom = dataclasses.replace(
        DS, family=family, rules=[*DS.rules, load_proposed_rule("eu-custom-made.yaml")]
    )
    rev = custom.baseline.revision
    texts = {}
    for lang in ("en", "de", "fr"):
        ctx = VariantContext("CVC-7020-15-1L", "unit", "EU", lang)
        compiled = compile_variant(
            custom.family, rev, ctx, RuleSet.active(custom.rules), date(2026, 12, 9)
        )
        facts = custom.family.fact_view(ctx.sku, rev, "unit")
        p = plan_variant(custom, custom.family, compiled, facts)
        slot = next(s for s in p.slots if s.element_key == "CUSTOM_MADE_STATEMENT")
        texts[lang] = (slot.text, slot.phrase_status)
        assert "CE_MARK" not in {s.element_key for s in p.slots}
    assert texts == {
        "en": ("custom-made device", "DRAFT_PENDING_REVIEW"),
        "de": ("Sonderanfertigung", "DRAFT_PENDING_REVIEW"),
        "fr": ("dispositif sur mesure", "DRAFT_PENDING_REVIEW"),
    }
