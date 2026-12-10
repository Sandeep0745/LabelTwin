"""FR-80 (ADR-050): the change forecast. Expectations are written by hand from the rules and the
seeded labels: 32 catheter labels, 8 for the US and 24 for the EU (English, German, French)."""

from dataclasses import replace
from datetime import date

import pytest

from labeltwin.compiler.forecast import Forecast, Row, forecast
from labeltwin.compiler.model import LabelState
from labeltwin.compiler.simulate import StartingPoint, baseline_label_states
from labeltwin.rules.loader import Dataset, load_dataset, load_proposed_rule, proposed_rule_files
from labeltwin.rules.schema import Rule

ON = date(2026, 12, 8)


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


@pytest.fixture(scope="module")
def proposed() -> list[tuple[str, Rule]]:
    return [(name, load_proposed_rule(name)) for name in proposed_rule_files()]


@pytest.fixture(scope="module")
def labels(ds: Dataset) -> dict[str, LabelState]:
    return baseline_label_states(ds)


@pytest.fixture(scope="module")
def result(
    ds: Dataset, labels: dict[str, LabelState], proposed: list[tuple[str, Rule]]
) -> Forecast:
    return forecast(ds, StartingPoint(ds.family, tuple(ds.rules)), labels, proposed, ON)


def row(f: Forecast, row_id: str) -> Row:
    return next(r for r in f.rows if r.id == row_id)


def test_a_new_eu_rule_fails_every_eu_label_and_no_us_label(result: Forecast) -> None:
    r = row(result, "new-rule:EU-MD-INDICATION")
    assert (r.count("FAILS"), r.count("REVIEW"), r.count("SAME")) == (24, 0, 8)
    for vid, cell in r.cells.items():
        assert cell.missing == (("MEDICAL_DEVICE_INDICATION",) if ":EU-" in vid else ())


def test_all_new_rules_of_a_market_are_the_sum_of_the_single_ones(result: Forecast) -> None:
    together = row(result, "new-rule:EU")
    single = [r for r in result.rows if r.kind == "NEW_RULE" and r.market == "EU" and r != together]
    assert (
        len(single) == 11 and len(together.rules) == 11
    )  # 4 + phase 3's three + RA review's three + 23.2(j) (10 Dec, second round)
    for vid, cell in together.cells.items():
        assert set(cell.missing) == {k for r in single for k in r.cells[vid].missing}
    # Three US rules wait: date format, date-presence policy (10 Dec), 801.109(b)(2) (second round).
    us = row(result, "new-rule:US")
    ids = {r.id for r in result.rows if r.market == "US" and r.kind == "NEW_RULE"}
    assert len(us.rules) == 3
    assert {"new-rule:US-DATE-FORMAT", "new-rule:US-EXPIRY-PRESENCE-POLICY"} <= ids


def test_other_rule_text_touches_the_parts_this_rule_asks_for(result: Forecast) -> None:
    ce = row(result, "rule-text:EU-CE-MARK")
    assert ce.count("FAILS") == 24 and ce.change is None
    eu = next(c for vid, c in ce.cells.items() if ":EU-" in vid)
    assert eu.outdated == ("CE_MARK", "CE_NOTIFIED_BODY_ID") and eu.missing == ()
    # No catheter is MR Conditional today, so this rule can change without touching a label.
    assert row(result, "rule-text:US-MR-CONDITIONAL-DEMO").count("SAME") == 32


def test_a_part_that_is_already_missing_is_not_blamed_on_the_change(result: Forecast) -> None:
    open_today = {vid for vid, c in result.today.items() if "LOT_NUMBER" in c.missing}
    assert len(open_today) == 12
    lot = row(result, "rule-text:EU-LOT-NUMBER")
    assert {vid for vid, c in lot.cells.items() if c.state == "FAILS"} == {
        vid for vid in lot.cells if ":EU-" in vid
    } - open_today


def test_product_changes_use_the_fixed_values_other_than_today(result: Forecast) -> None:
    ids = {r.id for r in result.rows if r.kind == "PRODUCT"}
    assert ids == {
        "product:sterilization_method=RADIATION",
        "product:sterilization_method=STEAM",
        "product:mri_safety=MR Safe",
        "product:mri_safety=MR Conditional",
        "product:mri_safety=Labeling does not contain MRI Safety Information",
    }
    assert row(result, "product:sterilization_method=RADIATION").count("FAILS") == 24
    mr = row(result, "product:mri_safety=MR Conditional")
    assert (mr.count("FAILS"), mr.count("SAME")) == (8, 24)
    # A symbol nobody asks for any more is for a person to look at, not a failure.
    safe = row(result, "product:mri_safety=MR Safe")
    assert (safe.count("FAILS"), safe.count("REVIEW")) == (0, 8)


def test_a_rule_in_effect_is_not_offered_as_new(
    ds: Dataset, labels: dict[str, LabelState], proposed: list[tuple[str, Rule]]
) -> None:
    added = next(r for _, r in proposed if r.id == "EU-MD-INDICATION")
    start = StartingPoint(ds.family, (*ds.rules, added))
    f = forecast(ds, start, labels, proposed, ON)
    ids = {r.id for r in f.rows}
    assert "new-rule:EU-MD-INDICATION" not in ids and "rule-text:EU-MD-INDICATION" in ids
    assert all(
        "MEDICAL_DEVICE_INDICATION" in c.missing for vid, c in f.today.items() if ":EU-" in vid
    )


def test_a_rule_the_product_data_cannot_answer_is_named_not_hidden(
    ds: Dataset, labels: dict[str, LabelState], proposed: list[tuple[str, Rule]]
) -> None:
    family = ds.family.model_copy(update={"operator_vocabulary": {}, "operator_facts": {}})
    f = forecast(
        replace(ds, family=family), StartingPoint(family, tuple(ds.rules)), labels, proposed, ON
    )
    # Every rule that reads an operator fact is named as skipped (4 since the RA review of 10 Dec).
    assert sorted(t for t, _ in f.skipped) == sorted(
        [
            "Name and address of the EU authorised representative (non-EU manufacturer)",
            "Special storage and handling condition on the EU label",
            "Warning that needs the user's immediate attention on the EU label",
            "The words for a device intended for clinical investigation only (EU label)",
            "Date of manufacture when the EU label has no use-by date",
            "Method of application or use on the label of a prescription device",
        ]
    )
    assert len(row(f, "new-rule:EU").rules) == 6


def test_the_same_input_gives_the_same_forecast(
    ds: Dataset,
    labels: dict[str, LabelState],
    proposed: list[tuple[str, Rule]],
    result: Forecast,
) -> None:
    again = forecast(ds, StartingPoint(ds.family, tuple(ds.rules)), labels, proposed, ON)
    assert [(r.id, r.cells) for r in again.rows] == [(r.id, r.cells) for r in result.rows]
