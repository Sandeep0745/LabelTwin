"""Scorecard phase 5 (ADR-055): Greek EU labels through the market-extension overlay."""

from dataclasses import replace
from datetime import date

import pytest

from labeltwin.authoring.render import FONT, FONT_BOLD, WIDE, LayoutBlocked, render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, plan_variant
from labeltwin.compiler.changes import parse_change
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant, simulate_change
from labeltwin.domain.catalog import PhraseLibrary
from labeltwin.market_extension import with_extension
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.verification.verify import verify_label

BASE = load_dataset()
GREEK = with_extension(BASE)
ON = date(2026, 12, 9)


def drawn(ds: Dataset, lang: str, text: str | None = None) -> tuple[object, object]:
    rev = ds.baseline.revision
    ctx = VariantContext("CVC-7020-15-1L", "unit", "EU", lang)
    compiled = compile_variant(ds.family, rev, ctx, RuleSet.active(ds.rules), ON)
    facts = ds.family.fact_view(ctx.sku, rev, "unit")
    plan = plan_variant(ds, ds.family, compiled, facts)
    if text is not None:
        slots = tuple(replace(x, text=text) if x.kind == "phrase" else x for x in plan.slots)
        plan = replace(plan, slots=slots)
    r = render_label(plan, ds.templates["unit"])
    symbols = tuple(s.key for s in ds.library.symbols)
    return r, verify_label(
        r.pdf, plan, r.layout, compiled, facts, DEMO_PRODUCTION, known_symbols=symbols
    )


def blocking(report: object) -> set[tuple[str, str | None]]:
    return {(f.check_id, f.element_key) for f in report.findings if f.severity == "blocking"}  # type: ignore[attr-defined]


def test_the_overlay_adds_greek_eu_labels_and_leaves_the_frozen_family_alone() -> None:
    base = {(c["market"], c["language"]) for c in BASE.family.variant_contexts()}
    greek = {(c["market"], c["language"]) for c in GREEK.family.variant_contexts()}
    assert greek - base == {("EU", "el")} and ("EU", "el") not in base
    assert len(GREEK.family.variant_contexts()) == len(BASE.family.variant_contexts()) + 8
    assert len(load_dataset().family.variant_contexts()) == len(BASE.family.variant_contexts())


def test_greek_prints_in_noto_and_is_read_back_exactly_but_draft_wording_blocks() -> None:
    r, report = drawn(GREEK, "el")
    fonts = {p.element_key: p.font for p in r.layout.placed}  # type: ignore[attr-defined]
    assert fonts["SINGLE_USE_STATEMENT"] == WIDE
    assert fonts["UDI_DI"] in {FONT, FONT_BOLD}  # codes and Latin text keep Vera
    # Every Greek word read back as planned: the only blocking findings are the draft phrases.
    assert blocking(report) == {
        ("UNAPPROVED_PHRASE", "STERILE_INDICATION"),
        ("UNAPPROVED_PHRASE", "SINGLE_USE_STATEMENT"),
    }


def test_once_an_ra_approves_the_greek_wording_the_label_verifies_clean() -> None:
    raw = GREEK.library.model_dump(mode="json")
    for p in raw["phrases"]:
        if "el" in p["translations"]:
            p["translations"]["el"].update(status="APPROVED_FOR_DEMO", reviewed_by="test RA")
    approved = GREEK.__class__(**{**vars(GREEK), "library": PhraseLibrary.model_validate(raw)})
    _, report = drawn(approved, "el")
    assert blocking(report) == set()


def test_latin_labels_keep_their_fonts() -> None:
    r, _ = drawn(BASE, "de")
    assert {p.font for p in r.layout.placed} <= {FONT, FONT_BOLD}  # type: ignore[attr-defined]


def test_a_script_no_bundled_font_covers_blocks_instead_of_printing_boxes() -> None:
    with pytest.raises(LayoutBlocked, match="no bundled font"):
        drawn(BASE, "de", text="滅菌済み")


def test_a_change_reaches_the_greek_labels_too() -> None:
    change = parse_change(
        {"type": "facts", "skus": "all", "set": {"sterilization_method": "RADIATION"}}
    )
    base = simulate_change(BASE, change, ON).as_dict()["affected"]
    greek = simulate_change(GREEK, change, ON).as_dict()["affected"]
    el = [v for v in greek if v["variant_id"].endswith("EU-el")]
    assert len(el) == 8 and len(greek) == len(base) + 8
