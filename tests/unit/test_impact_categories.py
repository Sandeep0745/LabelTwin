"""FR-23/FR-24, D-004, D-005: structured impact categories and printed-identity changes.

Expected sets come from the product matrix (SKU x pack x market-language), written before running
the engine; they are developer regression fixtures, not independent tests.
"""

from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from labeltwin.compiler.changes import (
    CatalogNumberChange,
    ChangeError,
    FactsChange,
    apply_change,
    parse_change,
)
from labeltwin.compiler.simulate import (
    BARCODE_CONTENT_CHANGE,
    HEADER_CHANGE,
    IMPACT_CATEGORIES,
    OBLIGATION_CHANGE,
    PRINTED_FIELD_CHANGE,
    printed_category,
    simulate_change,
)
from labeltwin.domain.catalog import BaselineLabels, ProductFamily
from labeltwin.rules.loader import Dataset, cross_validate, load_dataset, load_yaml

ON = date(2026, 11, 25)
WR83 = Path(__file__).resolve().parents[1] / "fixtures" / "wr83_rename"
LANES = ("US-en", "EU-en", "EU-de", "EU-fr")


def ids(*skus: str) -> set[str]:
    return {f"{s}:{p}:{lane}" for s in skus for p in ("unit", "shelf") for lane in LANES}


@pytest.fixture(scope="module")
def cvc() -> Dataset:
    return load_dataset()


@pytest.fixture(scope="module")
def wr83(cvc: Dataset) -> Dataset:
    ds = replace(
        cvc,
        family=ProductFamily.model_validate(load_yaml(WR83 / "family.yaml")),
        baseline=BaselineLabels.model_validate(load_yaml(WR83 / "baseline.yaml")),
    )
    assert cross_validate(ds) == []
    return ds


def affected(report_ids: list[str]) -> set[str]:
    return set(report_ids)


def test_printed_category_mapping() -> None:
    assert printed_category("Printed header") == HEADER_CHANGE
    assert printed_category("Barcode expiration date (17)") == BARCODE_CONTENT_CHANGE
    assert printed_category("Printed text") == PRINTED_FIELD_CHANGE
    assert printed_category("Printed symbol") == PRINTED_FIELD_CHANGE


def test_device_name_change_is_a_header_change_on_the_renamed_sku_only(wr83: Dataset) -> None:
    """D-004 regression: a printed device-name change flags the 8 WR-83-L labels only."""
    change = FactsChange(
        type="facts", skus=["WR-83-L"], set={"device_name": "FieldScale Long Measure"}
    )
    rep = simulate_change(wr83, change, ON)
    assert {v.context.variant_id for v in rep.impacted} == ids("WR-83-L")
    for v in rep.impacted:
        assert v.impact_categories == (HEADER_CHANGE,)
        rows = v.explanations()
        assert rows == [
            {
                "category": HEADER_CHANGE,
                "element_key": "DEVICE_IDENTIFICATION",
                "detail": "Printed header",
                "old": rows[0]["old"],
                "new": rows[0]["new"],
            }
        ]
        assert "FieldScale Long Ruler" in rows[0]["old"]
        assert "FieldScale Long Measure" in rows[0]["new"]


def test_device_name_resubmitted_unchanged_is_not_impact(wr83: Dataset) -> None:
    change = FactsChange(
        type="facts", skus=["WR-83-L"], set={"device_name": "FieldScale Long Ruler"}
    )
    assert simulate_change(wr83, change, ON).impacted == []


def test_catalogue_number_change_flags_only_that_sku(cvc: Dataset) -> None:
    """A REF change is printed in the header; it is not a device-name change."""
    change = CatalogNumberChange(
        type="catalog_no", sku="CVC-7020-15-1L", catalog_no="CVC7020-15-1L-B"
    )
    rep = simulate_change(cvc, change, ON)
    assert {v.context.variant_id for v in rep.impacted} == ids("CVC-7020-15-1L")
    for v in rep.impacted:
        assert v.impact_categories == (HEADER_CHANGE,)
        (row,) = v.explanations()
        assert "REF CVC7020-15-1L-B" in row["new"]
        assert "REF CVC7020-15-1L-B" not in row["old"]
    family, _ = apply_change(cvc.family, list(cvc.rules), cvc.baseline.revision, change)
    before = cvc.family.fact_view("CVC-7020-15-1L", cvc.baseline.revision, "unit")
    after = family.fact_view("CVC-7020-15-1L", cvc.baseline.revision, "unit")
    assert before.get("device_name") == after.get("device_name")


def test_catalogue_number_change_rejects_no_op_and_duplicates(cvc: Dataset) -> None:
    rev = cvc.baseline.revision
    same = cvc.family.sku("CVC-7020-15-1L").catalog_no
    with pytest.raises(ChangeError, match="already has"):
        apply_change(
            cvc.family,
            list(cvc.rules),
            rev,
            CatalogNumberChange(type="catalog_no", sku="CVC-7020-15-1L", catalog_no=same),
        )
    other = cvc.family.sku("CVC-7020-20-3L").catalog_no
    with pytest.raises(ChangeError, match="another SKU"):
        apply_change(
            cvc.family,
            list(cvc.rules),
            rev,
            CatalogNumberChange(type="catalog_no", sku="CVC-7020-15-1L", catalog_no=other),
        )
    with pytest.raises(ChangeError, match="unknown SKU"):
        apply_change(
            cvc.family,
            list(cvc.rules),
            rev,
            CatalogNumberChange(type="catalog_no", sku="NOPE", catalog_no="X1"),
        )


def test_catalogue_change_round_trips_through_the_parser() -> None:
    raw = {"type": "catalog_no", "sku": "CVC-7020-15-1L", "catalog_no": "CVC7020-15-1L-B"}
    assert isinstance(parse_change(raw), CatalogNumberChange)
    with pytest.raises(ValueError):
        parse_change({**raw, "catalog_no": "bad ref with spaces"})


def test_expiry_removal_is_barcode_content_not_an_obligation(cvc: Dataset) -> None:
    """D-005 class: dropping expiry printing changes GS1 AI (17) on every label (category
    BARCODE_CONTENT_CHANGE); the obligation set itself may not change."""
    change = FactsChange(type="facts", skus="all", set={"has_expiration_date": False})
    rep = simulate_change(cvc, change, ON)
    assert len(rep.impacted) == 32
    for v in rep.impacted:
        assert BARCODE_CONTENT_CHANGE in v.impact_categories
        assert any(r["detail"].endswith("(17)") for r in v.explanations())


def test_mr_conditional_is_an_obligation_change(cvc: Dataset) -> None:
    change = FactsChange(type="facts", skus="all", set={"mri_safety": "MR Conditional"})
    rep = simulate_change(cvc, change, ON)
    assert rep.impacted
    assert all(OBLIGATION_CHANGE in v.impact_categories for v in rep.impacted)


def test_categories_are_ordered_and_known(cvc: Dataset) -> None:
    change = FactsChange(type="facts", skus="all", set={"mri_safety": "MR Conditional"})
    for v in simulate_change(cvc, change, ON).impacted:
        cats = v.impact_categories
        assert set(cats) <= set(IMPACT_CATEGORIES)
        assert list(cats) == sorted(cats, key=IMPACT_CATEGORIES.index)


def test_derived_fields_do_not_change_the_impact_hash(cvc: Dataset) -> None:
    """Impact hashes recorded before the categories existed stay comparable (I-8)."""
    from labeltwin.domain.hashing import content_hash

    change = FactsChange(type="facts", skus="all", set={"mri_safety": "MR Conditional"})
    rep = simulate_change(cvc, change, ON)
    legacy = content_hash(
        {
            "change": dict(rep.change),
            "variants": [
                {
                    **{
                        k: x
                        for k, x in v.as_dict().items()
                        if k not in ("impact_categories", "explanations")
                    },
                    "after_hash": v.after.content_hash,
                }
                for v in rep.variants
            ],
            "rulesets": [rep.before_ruleset_hash, rep.after_ruleset_hash],
        }
    )
    assert rep.impact_hash == legacy


def test_conflicting_sources_are_held_for_review(cvc: Dataset) -> None:
    """FR-12/I-5: PLM 15 vs ERP 16 is a CONFLICT; the header prints '?' and review is required."""
    change = parse_change(
        {
            "type": "observations",
            "sku": "CVC-7020-15-1L",
            "field_key": "length_cm",
            "values": {"PLM": 15, "ERP": 16},
        }
    )
    rep = simulate_change(cvc, change, ON)
    assert {v.context.variant_id for v in rep.impacted} == ids("CVC-7020-15-1L")
    assert rep.requires_human_review
    for v in rep.impacted:
        assert "length_cm" in v.closure_after.issues["CONFLICT"]
        header = next(r for r in v.explanations() if r["category"] == HEADER_CHANGE)
        assert "? cm" in header["new"]


def test_agreeing_sources_change_the_header_without_conflict(cvc: Dataset) -> None:
    change = parse_change(
        {
            "type": "observations",
            "sku": "CVC-7020-15-1L",
            "field_key": "length_cm",
            "values": {"PLM": 16, "ERP": 16},
        }
    )
    rep = simulate_change(cvc, change, ON)
    assert {v.context.variant_id for v in rep.impacted} == ids("CVC-7020-15-1L")
    for v in rep.impacted:
        assert not v.closure_after.issues["CONFLICT"]
        assert HEADER_CHANGE in v.impact_categories


def test_two_simultaneous_fact_changes_report_both_kinds(cvc: Dataset) -> None:
    change = FactsChange(
        type="facts", skus="all", set={"mri_safety": "MR Conditional", "has_expiration_date": False}
    )
    cats = {c for v in simulate_change(cvc, change, ON).impacted for c in v.impact_categories}
    assert {OBLIGATION_CHANGE, BARCODE_CONTENT_CHANGE} <= cats
