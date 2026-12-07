"""FR-12 / I-5: the PLM/ERP export adapter validates, de-duplicates and never picks a winner."""

from datetime import date

import pytest

from labeltwin.compiler.simulate import simulate_change
from labeltwin.compiler.source_adapter import adapt
from labeltwin.rules.loader import Dataset, load_dataset

SKU = "CVC-7020-15-1L"


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


def rec(rid: str, system: str, value: object, sku: str = SKU, key: str = "length_cm") -> dict:
    return {"record_id": rid, "system": system, "sku": sku, "field_key": key, "value": value}


def test_agreeing_csv_values_become_one_typed_change(ds: Dataset) -> None:
    r = adapt([rec("p1", "PLM", "16"), rec("e1", "erp", "16")], ds.family)
    assert r.issues == []
    (c,) = r.changes
    assert c.sku == SKU and c.field_key == "length_cm" and dict(c.values) == {"PLM": 16, "ERP": 16}


def test_cross_system_disagreement_is_kept_for_the_compiler(ds: Dataset) -> None:
    r = adapt([rec("p1", "PLM", 15), rec("e1", "ERP", 16)], ds.family)
    (c,) = r.changes
    rep = simulate_change(ds, c, date(2026, 11, 25))
    assert rep.requires_human_review
    assert all("length_cm" in v.closure_after.issues["CONFLICT"] for v in rep.impacted)


def test_redelivery_is_dropped_and_reused_ids_are_refused(ds: Dataset) -> None:
    r = adapt([rec("p1", "PLM", 16), rec("p1", "PLM", 16), rec("p1", "PLM", 17)], ds.family)
    assert r.duplicates == 1
    assert [i.code for i in r.refused] == ["RECORD_ID_REUSED"]
    assert dict(r.changes[0].values) == {"PLM": 16}


def test_one_system_with_two_values_is_refused_not_resolved(ds: Dataset) -> None:
    r = adapt([rec("p1", "PLM", 15), rec("p2", "PLM", 16), rec("e1", "ERP", 16)], ds.family)
    assert [i.code for i in r.refused] == ["SAME_SYSTEM_CONFLICT"]
    assert r.changes == []


def test_bad_records_are_refused_with_reasons(ds: Dataset) -> None:
    r = adapt(
        [
            {"record_id": "x1", "system": "PLM", "sku": SKU, "field_key": "length_cm"},
            rec("x2", "SAP", 16),
            rec("x3", "PLM", 16, sku="NOPE"),
            rec("x4", "PLM", 16, key="Length CM"),
            rec("x5", "FIXTURE", 16),
        ],
        ds.family,
    )
    assert [i.code for i in r.refused] == [
        "SCHEMA",
        "UNKNOWN_SYSTEM",
        "UNKNOWN_SKU",
        "BAD_FIELD_KEY",
        "UNKNOWN_SYSTEM",
    ]
    assert r.changes == []
