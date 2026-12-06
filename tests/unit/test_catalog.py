"""FR-01, FR-04 (ADR-009): fact normalization, conflicts and catalog validation."""

from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.enums import FactResolution
from labeltwin.domain.values import ValueRef

FAMILY: dict[str, Any] = {
    "product_id": "P1",
    "family": "test family",
    "synthetic": True,
    "description": "d",
    "provenance": "SYNTHETIC_TEST_FIXTURE",
    "fact_vocabulary": {
        "length_cm": {"type": "int", "description": "length"},
        "rx_device": {"type": "bool", "description": "rx"},
        "approved_gtin": {"type": "str", "description": "gtin"},
        "units_per_pack": {"type": "int", "description": "units"},
    },
    "family_facts": {"rx_device": True},
    "skus": [
        {
            "id": "S1",
            "catalog_no": "C1",
            "pack_levels": [{"level": "unit", "units_per_pack": 1, "gtin": "00614141702015"}],
            "snapshots": [{"revision": "C", "effective_at": "2026-11-01T00:00:00Z"}],
        }
    ],
    "markets": [{"jurisdiction": "US", "languages": ["en"]}],
    "observations": [],
}


def family(**changes: Any) -> ProductFamily:
    raw = deepcopy(FAMILY)
    raw.update(changes)
    return ProductFamily.model_validate(raw)


def obs(system: str, value: Any) -> dict[str, Any]:
    return {
        "sku": "S1",
        "revision": "C",
        "field_key": "length_cm",
        "source_system": system,
        "value": value,
        "source_ref": f"{system} record",
    }


def test_agreeing_sources_resolve() -> None:
    fam = family(observations=[obs("PLM", 20), obs("ERP", 20)])
    f = fam.resolved_facts("S1", "C")["length_cm"]
    assert f.resolution == FactResolution.RESOLVED and f.value == 20
    assert f.sources == (("ERP", 20), ("PLM", 20))


def test_disagreeing_sources_are_conflict_with_unknown_value() -> None:
    """FR-04: PLM != ERP never picks a winner (no last-write-wins)."""
    fam = family(observations=[obs("PLM", 20), obs("ERP", 15)])
    f = fam.resolved_facts("S1", "C")["length_cm"]
    assert f.resolution == FactResolution.CONFLICT and f.value is None
    assert fam.fact_view("S1", "C", "unit")["length_cm"] is None


def test_field_cannot_be_both_declared_and_observed() -> None:
    with pytest.raises(ValidationError, match="declared directly AND observed"):
        family(family_facts={"rx_device": True, "length_cm": 20}, observations=[obs("PLM", 20)])


def test_fact_types_are_enforced() -> None:
    with pytest.raises(ValidationError, match="must be bool"):
        family(family_facts={"rx_device": "yes"})


def test_explicit_null_fact_is_allowed_as_unknown() -> None:
    assert (
        family(family_facts={"rx_device": None}).fact_view("S1", "C", "unit")["rx_device"] is None
    )


def test_gtin_must_use_gs1_example_prefix() -> None:
    """I-9: a valid GTIN outside the example prefix could be a real company's identifier."""
    raw = deepcopy(FAMILY)
    raw["skus"][0]["pack_levels"][0]["gtin"] = "00801741231360"  # real, from the GUDID sample
    with pytest.raises(ValidationError, match="example prefix"):
        ProductFamily.model_validate(raw)


def test_pack_facts_come_from_pack_level() -> None:
    view = family().fact_view("S1", "C", "unit")
    assert view["approved_gtin"] == "00614141702015" and view["units_per_pack"] == 1


def test_value_ref_shapes() -> None:
    facts = {"manufacturer_name": "ACME"}
    assert ValueRef(fact="manufacturer_name").resolve(facts, "de") == "ACME"
    assert ValueRef(phrase="RX_ONLY").resolve(facts, "en") == {
        "phrase_key": "RX_ONLY",
        "language": "en",
    }
    assert ValueRef(symbol="LOT").resolve(facts, "fr") == {"symbol_key": "LOT"}
    assert ValueRef(text="hello").resolve(facts, "en") == {"text": "hello"}
    with pytest.raises(ValidationError):
        ValueRef(fact="a", symbol="LOT")
