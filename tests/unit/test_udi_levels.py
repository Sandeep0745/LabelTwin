"""FR-41/42/45: barcode integrity, printed consistency and production-record match are reported as
three separate levels; a record never counts as matched unless it was supplied independently."""

from datetime import date

import pytest

from labeltwin.authoring.slots import DEMO_PRODUCTION
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import Dataset
from tests.unit.test_upload_check import ds, make, run, supplied

__all__ = ["ds"]


def test_clean_label_with_a_supplied_record_matches_all_three(ds: Dataset) -> None:
    lab = make(ds)
    levels = run(ds, lab, lab.pdf, **supplied(lab)).udi_verification
    assert levels == {
        "barcode": "BARCODE_VALID",
        "printed": "PRINTED_CONTENT_MATCHED",
        "record": "PRODUCTION_RECORD_MATCHED",
    }


def test_lot_and_expiry_read_from_the_barcode_are_not_a_production_record(ds: Dataset) -> None:
    lab = make(ds)
    report = run(ds, lab, lab.pdf)
    assert report.decoded is not None and report.decoded["elements"]["10"] == DEMO_PRODUCTION.lot
    assert report.udi_verification["record"] == "PRODUCTION_RECORD_MISSING"
    assert report.udi_verification["barcode"] == "BARCODE_VALID"
    assert report.as_dict()["udi_verification"] == report.udi_verification


@pytest.mark.parametrize(
    ("lot", "expiry"),
    [("OTHER-LOT", None), (None, date(2030, 1, 31))],
    ids=["wrong-lot", "wrong-expiry"],
)
def test_a_different_record_is_a_mismatch(
    ds: Dataset, lot: str | None, expiry: date | None
) -> None:
    lab = make(ds)
    report = run(ds, lab, lab.pdf, lot=lot or DEMO_PRODUCTION.lot, expiry=expiry or lab.expiry)
    assert report.udi_verification["record"] == "PRODUCTION_RECORD_MISMATCH"
    assert report.verdict == "BLOCKED"


@pytest.mark.parametrize("fault", ["corrupt_gtin", "drop_pi", "plain_datamatrix", "damage_barcode"])
def test_an_unusable_barcode_fails_level_one_and_confirms_nothing_else(
    ds: Dataset, fault: str
) -> None:
    lab = make(ds)
    layout = lab.rendered.layout
    pdf = {
        "corrupt_gtin": lambda: M.corrupt_gtin(lab.pdf, layout, lab.hri),
        "drop_pi": lambda: M.drop_pi(lab.pdf, layout, lab.hri),
        "plain_datamatrix": lambda: M.plain_datamatrix(lab.pdf, layout, lab.hri),
        "damage_barcode": lambda: M.damage_barcode(lab.pdf, layout),
    }[fault]()
    levels = run(ds, lab, pdf, **supplied(lab)).udi_verification
    assert levels["barcode"] == "BARCODE_INVALID"
    assert levels["printed"] != "PRINTED_CONTENT_MATCHED"
    assert levels["record"] != "PRODUCTION_RECORD_MATCHED"


def test_printed_text_that_disagrees_with_the_barcode_is_level_two(ds: Dataset) -> None:
    lab = make(ds)
    pdf = M.alter_hri(lab.pdf, lab.rendered.layout, lab.hri)
    levels = run(ds, lab, pdf, **supplied(lab)).udi_verification
    assert levels["barcode"] == "BARCODE_VALID"
    assert levels["printed"] == "PRINTED_CONTENT_MISMATCH"


def test_wrong_product_identifier_is_a_record_mismatch(ds: Dataset) -> None:
    lab = make(ds)
    other = make(ds, sku="CVC-7020-15-1L").compiled.obligations["UDI_DI"].required_value
    pdf = M.wrong_di(lab.pdf, lab.rendered.layout, lab.hri, other)
    assert run(ds, lab, pdf, **supplied(lab)).udi_verification["record"] == (
        "PRODUCTION_RECORD_MISMATCH"
    )
