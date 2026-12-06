"""FR-47 (ADR-031): translation check of EN/DE/FR label text.

Written before the checker. It checks consistency (terms, numbers, units, codes, coverage,
approval), never meaning; glossary findings go to review because the glossary is AI-provisional.
"""

from dataclasses import replace
from datetime import date

import pytest

from labeltwin.authoring.slots import SlotPlan, plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.verification.translation import (
    Glossary,
    TranslationReport,
    check_candidate,
    check_label_set,
    check_library,
    figures,
    languages_needed,
    load_glossary,
)
from tests.integration.test_authoring_verification import drafted

ON = date(2026, 12, 5)
SKU = "CVC-7020-20-1L"
STERILE_DE = "Steril. Sterilisiert mit Ethylenoxid."


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


@pytest.fixture(scope="module")
def glossary() -> Glossary:
    return load_glossary()


def plan(ds: Dataset, market: str, lang: str, sku: str = SKU) -> SlotPlan:
    ctx = VariantContext(sku, "unit", market, lang)
    compiled = compile_variant(ds.family, ds.baseline.revision, ctx, RuleSet.active(ds.rules), ON)
    facts = ds.family.fact_view(sku, ds.baseline.revision, "unit")
    return plan_variant(ds, ds.family, compiled, facts)


def eu_set(ds: Dataset) -> dict[str, SlotPlan]:
    return {lang: plan(ds, "EU", lang) for lang in ("en", "de", "fr")}


def edit(p: SlotPlan, key: str, **changes: object) -> SlotPlan:
    return replace(
        p, slots=tuple(replace(s, **changes) if s.element_key == key else s for s in p.slots)
    )


def found(report: TranslationReport) -> set[tuple[str, str | None, str]]:
    return {(f.check_id, f.language, f.item) for f in report.findings}


# ---- reading numbers, units and codes ----


def test_figures_read_numbers_units_and_codes() -> None:
    f = figures("CentraLine Demo CVC · 7 Fr · 20 cm · 1-lumen · REF CVC7020-20-1L", "en")
    assert f.numbers == {("7", "Fr"): 1, ("20", "cm"): 1, ("1", None): 1}
    assert f.codes == {"CVC7020-20-1L": 1}


@pytest.mark.parametrize(
    "en,other,lang",
    [
        ("Diameter 1.5 mm", "Durchmesser 1,5 mm", "de"),
        ("9 Fr catheter", "cathéter 9 Ch", "fr"),  # Charrière = French gauge
        ("Store at 2-8 °C", "Bei 2–8°C lagern", "de"),
        ("Use within 6 months", "Utiliser dans les 6 mois", "fr"),
    ],
)
def test_same_figures_written_the_local_way_match(en: str, other: str, lang: str) -> None:
    assert figures(en, "en") == figures(other, lang)


def test_different_figures_do_not_match() -> None:
    assert figures("Store at 2-8 °C", "en") != figures("Bei 2-25 °C lagern", "de")
    assert figures("7 Fr", "en") != figures("7 cm", "de")


# ---- candidate translation ----


def test_good_candidate_passes(ds: Dataset, glossary: Glossary) -> None:
    report = check_candidate(ds.library, glossary, "STERILE_EO", "de", STERILE_DE)
    assert report.verdict == "SELECTED_CHECKS_PASSED", report.as_dict()


def test_candidate_with_non_preferred_term_goes_to_review(ds: Dataset, glossary: Glossary) -> None:
    report = check_candidate(
        ds.library, glossary, "STERILE_EO", "de", "Steril. Sterilisiert mit Ethylenoxyd."
    )
    assert report.verdict == "REVIEW_REQUIRED"
    codes = {f.check_id for f in report.findings}
    assert codes == {"GLOSSARY_TERM_MISSING", "GLOSSARY_AVOIDED_TERM"}
    missing = next(f for f in report.findings if f.check_id == "GLOSSARY_TERM_MISSING")
    assert missing.expected == ["Ethylenoxid"] and missing.severity == "review"


def test_candidate_identical_to_english_is_untranslated(ds: Dataset, glossary: Glossary) -> None:
    en = ds.library.phrase("SINGLE_USE").translations["en"].text  # type: ignore[union-attr]
    report = check_candidate(ds.library, glossary, "SINGLE_USE", "fr", en)
    assert "UNTRANSLATED" in {f.check_id for f in report.findings}
    lot = check_candidate(ds.library, glossary, "LOT_LABEL", "de", "LOT")
    assert lot.verdict == "SELECTED_CHECKS_PASSED"  # 'LOT' is the same in every language


def test_candidate_with_different_number_blocks(glossary: Glossary) -> None:
    from labeltwin.verification.translation import compare_texts

    findings = compare_texts("STORAGE", "Store at 2-8 °C", "Bei 2-25 °C lagern", "de", glossary)
    f = next(f for f in findings if f.check_id == "NUMBER_UNIT_MISMATCH")
    assert f.severity == "blocking" and f.language == "de"


def test_candidate_for_unknown_phrase_or_language_is_refused(
    ds: Dataset, glossary: Glossary
) -> None:
    with pytest.raises(KeyError):
        check_candidate(ds.library, glossary, "NO_SUCH_PHRASE", "de", "x")
    with pytest.raises(ValueError):
        check_candidate(ds.library, glossary, "STERILE_EO", "en", "Sterile.")
    with pytest.raises(ValueError):
        check_candidate(ds.library, glossary, "STERILE_EO", "de", "   ")


# ---- library coverage ----


def test_library_needed_languages_come_from_the_label_variants(
    ds: Dataset, glossary: Glossary
) -> None:
    plans = [
        (c["language"], plan(ds, c["market"], c["language"], c["sku"]))
        for c in ds.family.variant_contexts()
    ]
    needed = languages_needed(plans)
    assert needed["RX_ONLY"] == {"en"}  # US only
    assert needed["SINGLE_USE"] == {"en", "de", "fr"}
    report = check_library(ds.library, glossary, needed)
    assert report.verdict == "SELECTED_CHECKS_PASSED", report.as_dict()["findings"]
    assert report.matrix["RX_ONLY"]["de"] == "NOT_TRANSLATED"  # not needed by any label today
    assert report.matrix["SINGLE_USE"]["fr"] == "APPROVED_FOR_DEMO"


def test_library_missing_needed_translation_blocks(ds: Dataset, glossary: Glossary) -> None:
    report = check_library(ds.library, glossary, {"RX_ONLY": {"en", "de"}})
    assert report.verdict == "BLOCKED"
    assert ("MISSING_TRANSLATION", "de", "RX_ONLY") in found(report)


def test_library_unapproved_needed_translation_blocks(ds: Dataset, glossary: Glossary) -> None:
    report = check_library(drafted(ds.library), glossary, {"SINGLE_USE": {"en", "de", "fr"}})
    assert report.verdict == "BLOCKED"
    assert ("NOT_APPROVED", "de", "SINGLE_USE") in found(report)


# ---- label set: one SKU, pack level and market in every language ----


def test_eu_label_set_today_flags_only_the_untranslated_french_header(
    ds: Dataset, glossary: Glossary
) -> None:
    """The header is the family's English description on every label: French 'lumen' is
    'lumière' in the glossary (review). German 'Lumen' is the same word."""
    report = check_label_set(eu_set(ds), glossary)
    assert report.verdict == "REVIEW_REQUIRED", report.as_dict()["findings"]
    assert found(report) == {("GLOSSARY_TERM_MISSING", "fr", "DEVICE_IDENTIFICATION")}
    assert report.languages == ("en", "de", "fr")
    assert {r["element_key"] for r in report.rows} >= {"SINGLE_USE_STATEMENT", "UDI_DI"}


def test_header_finding_says_the_header_is_not_localised(ds: Dataset, glossary: Glossary) -> None:
    """FR-47: the header comes from product data, not the phrase library, so the finding says
    the English word is printed on the French label and why (judges read it), not just that a
    term is missing."""
    (finding,) = check_label_set(eu_set(ds), glossary).findings
    assert finding.severity == "review"
    assert "'lumen' is printed on the fr label" in finding.message
    assert "'lumière'" in finding.message
    assert "not localised in this prototype" in finding.message


def test_phrase_finding_keeps_the_translation_wording(ds: Dataset, glossary: Glossary) -> None:
    """FR-47: a phrase-library wording is a translation, so its finding keeps the 'should appear
    as' wording and does not mention the header."""
    report = check_candidate(
        ds.library, glossary, "STERILE_EO", "de", "Steril. Sterilisiert mit Ethylenoxyd."
    )
    missing = [f for f in report.findings if f.check_id == "GLOSSARY_TERM_MISSING"]
    assert missing and all("should appear as" in f.message for f in missing)
    assert not any("not localised" in f.message for f in missing)


def test_label_set_number_in_one_language_differs(ds: Dataset, glossary: Glossary) -> None:
    plans = eu_set(ds)
    header = next(s.text for s in plans["de"].slots if s.element_key == "DEVICE_IDENTIFICATION")
    plans["de"] = edit(plans["de"], "DEVICE_IDENTIFICATION", text=header.replace("7 Fr", "9 Fr"))
    report = check_label_set(plans, glossary)
    assert report.verdict == "BLOCKED"
    assert ("NUMBER_UNIT_MISMATCH", "de", "DEVICE_IDENTIFICATION") in found(report)


def test_label_set_missing_element_and_code_mismatch_block(ds: Dataset, glossary: Glossary) -> None:
    plans = eu_set(ds)
    plans["fr"] = replace(
        plans["fr"],
        slots=tuple(s for s in plans["fr"].slots if s.element_key != "SINGLE_USE_STATEMENT"),
    )
    plans["de"] = edit(plans["de"], "CE_NOTIFIED_BODY_ID", text="NB-DEMO-0001")
    report = check_label_set(plans, glossary)
    assert ("MISSING_IN_LANGUAGE", "fr", "SINGLE_USE_STATEMENT") in found(report)
    assert ("CODE_MISMATCH", "de", "CE_NOTIFIED_BODY_ID") in found(report)
    assert report.verdict == "BLOCKED"


def test_label_set_barcode_data_must_match(ds: Dataset, glossary: Glossary) -> None:
    plans = eu_set(ds)
    barcode = next(s for s in plans["fr"].slots if s.kind == "barcode")
    assert barcode.gs1 is not None
    plans["fr"] = edit(plans["fr"], barcode.element_key, gs1={**barcode.gs1, "10": "OTHER-LOT"})
    report = check_label_set(plans, glossary)
    assert ("CODE_MISMATCH", "fr", barcode.element_key) in found(report)


def test_label_set_unapproved_or_untranslated_phrase(ds: Dataset, glossary: Glossary) -> None:
    plans = eu_set(ds)
    en_text = next(s.text for s in plans["en"].slots if s.element_key == "SINGLE_USE_STATEMENT")
    plans["fr"] = edit(plans["fr"], "SINGLE_USE_STATEMENT", text=en_text)
    plans["de"] = edit(plans["de"], "STERILE_INDICATION", phrase_status="DRAFT_PENDING_REVIEW")
    report = check_label_set(plans, glossary)
    assert ("UNTRANSLATED", "fr", "SINGLE_USE_STATEMENT") in found(report)
    assert ("NOT_APPROVED", "de", "STERILE_INDICATION") in found(report)
    assert report.verdict == "BLOCKED"


def test_label_set_carries_planning_issues(ds: Dataset, glossary: Glossary) -> None:
    plans = eu_set(ds)
    plans["de"] = replace(plans["de"], issues=(("MR_STATEMENT", "no approved de wording"),))
    report = check_label_set(plans, glossary)
    assert ("PLAN_ISSUE", "de", "MR_STATEMENT") in found(report)


def test_single_language_market_says_there_is_nothing_to_compare(
    ds: Dataset, glossary: Glossary
) -> None:
    report = check_label_set({"en": plan(ds, "US", "en")}, glossary)
    assert {f.check_id for f in report.findings} == {"SINGLE_LANGUAGE"}
    assert report.verdict == "SELECTED_CHECKS_PASSED"


def test_glossary_is_marked_ai_provisional(glossary: Glossary) -> None:
    assert glossary.reviewer_kind == "ai_provisional"
    assert "LOT" in glossary.invariant
    assert all(t.en and t.forms.get("de") and t.forms.get("fr") for t in glossary.terms)
