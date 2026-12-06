import pytest

from labeltwin.domain.gs1 import (
    GS,
    GS1Error,
    build_hri,
    gtin_check_digit,
    is_valid_gtin14,
    parse_element_string,
    parse_hri,
)

VALID_GTIN = "00614141702015"  # GS1 example company prefix 0614141 (I-9)


def test_spec_example_gtin_is_valid() -> None:
    """PROJECT.md §16.2 states 00614141123452 has a valid check digit."""
    assert is_valid_gtin14("00614141123452")
    assert gtin_check_digit("0061414170201") == 5


@pytest.mark.parametrize("bad", ["00614141702016", "0061414170201", "0061414170201X", ""])
def test_invalid_gtins(bad: str) -> None:
    assert not is_valid_gtin14(bad)


def test_build_hri_puts_fixed_length_first() -> None:
    hri = build_hri([("10", "DEMO-LOT-001"), ("01", VALID_GTIN), ("17", "281130")])
    assert hri == f"(01){VALID_GTIN}(17)281130(10)DEMO-LOT-001"


@pytest.mark.parametrize(
    ("ai", "value", "message"),
    [
        ("01", "00614141702016", "check digit"),
        ("17", "281330", "month"),
        ("17", "280230", "day"),
        ("10", "LOT(1)", "characters"),
        ("10", "X" * 21, "length"),
        ("99", "abc", "unsupported"),
    ],
)
def test_build_hri_rejects_invalid_elements(ai: str, value: str, message: str) -> None:
    """FR-41: invalid identifiers, dates and lots are rejected, never passed through."""
    with pytest.raises(GS1Error, match=message):
        build_hri([(ai, value)])


def test_day_00_means_end_of_month() -> None:
    assert parse_hri("(17)281100") == {"17": "281100"}


def test_parse_element_string_with_separator_after_variable_field() -> None:
    raw = f"10DEMO-LOT-001{GS}01{VALID_GTIN}17281130"
    assert parse_element_string(raw) == {"10": "DEMO-LOT-001", "01": VALID_GTIN, "17": "281130"}


def test_parse_element_string_rejects_bad_check_digit() -> None:
    with pytest.raises(GS1Error, match="check digit"):
        parse_element_string("0100614141702016")


def test_parse_hri_rejects_non_gs1_text() -> None:
    with pytest.raises(GS1Error):
        parse_hri("01 00614141702015")
