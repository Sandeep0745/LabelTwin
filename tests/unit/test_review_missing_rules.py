"""Missing requirements from the outside RA review (Q12), 10 Dec 2026: 23.2(k), (m) and (q)."""

import dataclasses
import json
from datetime import date

import pytest

from labeltwin.authoring.render import LayoutBlocked, render_label
from labeltwin.authoring.slots import plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import DATA_DIR, Dataset, load_dataset, load_proposed_rule

BASE = load_dataset()
ON = date(2026, 12, 10)
EARLIER = [
    "eu-mfr-name-address.yaml",
    "eu-authorised-rep.yaml",
    "eu-use-by-date.yaml",
    "eu-md-indication.yaml",
    "eu-device-name.yaml",
]


def with_rules(*files: str) -> Dataset:
    return dataclasses.replace(BASE, rules=[*BASE.rules, *[load_proposed_rule(f) for f in files]])


def plan_for(ds: Dataset, sku: str, pack: str, lang: str, market: str = "EU"):  # type: ignore[no-untyped-def]
    ctx = VariantContext(sku, pack, market, lang)
    compiled = compile_variant(ds.family, ds.baseline.revision, ctx, RuleSet.active(ds.rules), ON)
    facts = ds.family.fact_view(sku, ds.baseline.revision, pack)
    return compiled, plan_variant(ds, ds.family, compiled, facts)


def fits(ds: Dataset, pack: str) -> bool:
    _, plan = plan_for(ds, "CVC-7020-15-1L", pack, "de")
    try:
        render_label(plan, ds.templates[pack])
    except LayoutBlocked:
        return False
    return True


def test_each_rule_quotes_text_that_is_in_the_saved_regulation() -> None:
    saved = json.loads((DATA_DIR / "sources" / "eu-mdr-2017-745.json").read_text("utf-8"))
    text = " ".join(saved["excerpts"]["Annex I 23.2"].replace("‘", "").replace("’", "").split())
    for file, fragment in [
        (
            "eu-storage-conditions.yaml",
            "any special storage and/or handling condition that applies",
        ),
        (
            "eu-immediate-warning.yaml",
            "brought to the immediate attention of the user of the device",
        ),
        ("eu-investigational-wording.yaml", "the words exclusively for clinical investigation"),
    ]:
        rule = load_proposed_rule(file)
        assert fragment in text and fragment in (rule.source.verification_notes or "").replace(
            "'", ""
        )
        assert rule.review.reviewer_kind == "ai_provisional" and rule.source.is_verified


def test_the_new_phrases_exist_in_three_languages_as_unreviewed_drafts() -> None:
    for key in ("STORAGE_CONDITIONS", "IMMEDIATE_WARNING", "INVESTIGATION_ONLY"):
        phrase = BASE.library.phrase(key)
        assert phrase is not None and set(phrase.translations) == {"en", "de", "fr"}
        assert all(t.status == "DRAFT_PENDING_REVIEW" for t in phrase.translations.values())
        assert all(t.reviewed_by is None for t in phrase.translations.values())


def test_storage_and_warning_reach_eu_labels_only_in_the_label_language() -> None:
    ds = with_rules("eu-storage-conditions.yaml", "eu-immediate-warning.yaml")
    _, de = plan_for(ds, "CVC-7020-15-1L", "shelf", "de")
    texts = {s.element_key: s.text for s in de.slots}
    assert texts["STORAGE_CONDITIONS_STATEMENT"] == "Bei 15 bis 25 °C lagern. Trocken halten."
    assert texts["IMMEDIATE_WARNING_STATEMENT"].startswith("Warnung:")
    compiled_us, _ = plan_for(ds, "CVC-7020-15-1L", "shelf", "en", market="US")
    assert "STORAGE_CONDITIONS_STATEMENT" not in compiled_us.obligations  # EU rules, EU labels only


def test_the_unit_pouch_cannot_carry_every_known_eu_requirement() -> None:
    """A limit the review uncovered: the pouch template has no room for one more line."""
    five = with_rules(*EARLIER)
    storage = with_rules(*EARLIER, "eu-storage-conditions.yaml")
    both = with_rules(*EARLIER, "eu-storage-conditions.yaml", "eu-immediate-warning.yaml")
    assert fits(five, "unit") and fits(storage, "unit")
    assert not fits(both, "unit")  # refused, not shrunk below 6 pt (FR-31)
    assert fits(both, "shelf")  # the larger shelf box still fits


def test_investigational_wording_applies_to_no_sku_today_and_to_one_that_is() -> None:
    ds = with_rules("eu-investigational-wording.yaml")
    compiled, _ = plan_for(ds, "CVC-7020-15-1L", "unit", "de")
    assert "INVESTIGATIONAL_ONLY_STATEMENT" not in compiled.obligations
    family = ds.family.model_copy(
        update={"operator_facts": {**ds.family.operator_facts, "investigational_device": True}}
    )
    inv = dataclasses.replace(ds, family=family)
    for lang, words in [
        ("en", "Exclusively for clinical investigation"),
        ("de", "Ausschließlich für klinische Prüfungen"),
        ("fr", "Exclusivement pour investigation clinique"),
    ]:
        compiled, plan = plan_for(inv, "CVC-7020-15-1L", "unit", lang)
        slot = next(s for s in plan.slots if s.element_key == "INVESTIGATIONAL_ONLY_STATEMENT")
        assert slot.text == words and slot.phrase_status == "DRAFT_PENDING_REVIEW"


@pytest.mark.xfail(
    reason="KNOWN GAP (open): EU-CE-MARK is active and frozen with the benchmark",
    strict=True,
)
def test_an_investigational_device_should_not_get_a_ce_mark() -> None:
    ds = with_rules("eu-investigational-wording.yaml")
    family = ds.family.model_copy(
        update={"operator_facts": {**ds.family.operator_facts, "investigational_device": True}}
    )
    compiled, _ = plan_for(dataclasses.replace(ds, family=family), "CVC-7020-15-1L", "unit", "en")
    assert "CE_MARK" not in compiled.obligations


# Second round (10 Dec 2026): 23.2(j) date of manufacture and 801.109(b)(2) method of use.


def test_manufacture_date_applies_only_without_a_use_by_date() -> None:
    rule = load_proposed_rule("eu-manufacture-date.yaml")
    ds = with_rules("eu-manufacture-date.yaml")
    compiled, _ = plan_for(ds, "CVC-7020-15-1L", "unit", "de")
    assert "MANUFACTURE_DATE" not in compiled.obligations  # the family has a use-by date
    assert rule.source.citation.endswith("23.2(j)")
    assert {f.expected for f in rule.fixtures} >= {"REQUIRED", "NOT_APPLICABLE", "UNKNOWN"}


def test_method_of_use_stays_unknown_until_surgical_status_is_known() -> None:
    rule = load_proposed_rule("us-method-of-use.yaml")
    ds = with_rules("us-method-of-use.yaml")
    compiled, _ = plan_for(ds, "CVC-7020-15-1L", "unit", "en", market="US")
    assert "METHOD_OF_USE_STATEMENT" not in compiled.obligations
    assert [(u.kind.value, u.key) for u in compiled.unresolved] == [
        ("UNKNOWN", "US-METHOD-OF-USE@1.0")
    ]
    assert rule.source.citation == "21 CFR 801.109(b)(2)"
    eu, _ = plan_for(ds, "CVC-7020-15-1L", "unit", "en", market="EU")
    assert "METHOD_OF_USE_STATEMENT" not in eu.obligations  # US rule, US labels only
