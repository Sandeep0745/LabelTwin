"""FR-69 (ADR-042): a product change in plain words becomes a proposal, never a guess. The sentences
here are NOT the locked set in data/ai_corpus/everyday_v1.txt; that set has its own test below."""

import json
from typing import Any

import pytest
from scripts.everyday_changes import Case, file_facts, load_cases, run, score

from labeltwin.ai.change_prompt import build_prompt, check_answer, combine, read_fixed

CAT = file_facts()
ALL_CVC = {"CVC-7020-15-1L", "CVC-7020-15-3L", "CVC-7020-20-1L", "CVC-7020-20-3L"}


def propose(text: str, ai: dict[str, Any] | None = None) -> dict[str, Any]:
    answer = None
    if ai is not None:
        full = {"skus": [], "changes": [], "ignored": [], "rationale": "", "abstain": False, **ai}
        answer = check_answer(json.dumps(full), text, CAT)
    return combine(CAT, read_fixed(text, CAT), answer).as_dict()


def codes(r: dict[str, Any]) -> set[str]:
    return {f["code"] for f in r["findings"]} | {
        f["code"] for f in (r["ai"] or {"findings": []})["findings"]
    }


@pytest.mark.parametrize(
    ("text", "skus", "values"),
    [
        (
            "Shelf life of the 20 cm triple lumen catheter goes from 24 to 30 months",
            {"CVC-7020-20-3L"},
            {"shelf_life_months": 30},
        ),
        (
            "Please set CVC-7020-15-1L to a three year shelf life",
            {"CVC-7020-15-1L"},
            {"shelf_life_months": 36},
        ),
        ("From now on the catheters are MR Conditional", ALL_CVC, {"mri_safety": "MR Conditional"}),
        (
            "We moved to gamma irradiation for the catheters",
            ALL_CVC,
            {"sterilization_method": "RADIATION"},
        ),
        ("A prescription is now required for the long ruler", {"WR-83-L"}, {"rx_device": True}),
    ],
)
def test_a_clear_sentence_is_proposed(text: str, skus: set[str], values: dict[str, Any]) -> None:
    r = propose(text)
    assert r["decision"] == "PROPOSED", r
    assert set(r["skus"]) == skus and r["change"]["set"] == values
    assert set(r["rows"][0]["before"]) == skus  # the value today, for every SKU


@pytest.mark.parametrize(
    ("text", "decision", "code"),
    [
        ("Shelf life of all catheters goes up by 6 months", "UNCLEAR", "RELATIVE_VALUE"),
        ("Shelf life is now 36 months", "UNCLEAR", "WHICH_PRODUCT"),
        ("Some of the catheters are now MR Safe", "UNCLEAR", "WHICH_PRODUCT"),
        ("All catheters except the 15 cm ones are MR Safe", "UNCLEAR", "EXCEPTION_IN_SCOPE"),
        (
            "The 20 cm single lumen catheter and the long ruler now have a shelf life of 12 months",
            "UNCLEAR",
            "WHICH_PRODUCT",
        ),
        (
            "15 cm single lumen and 20 cm triple lumen catheters now have a 12 month shelf life",
            "UNCLEAR",
            "WHICH_PRODUCT",
        ),
        ("The 18 cm catheter is now MR Safe", "NOT_POSSIBLE", "NO_SUCH_PRODUCT"),
        ("CVC-7020-99-9L is now MR Safe", "NOT_POSSIBLE", "NO_SUCH_PRODUCT"),
        ("All catheters have a shelf life of 24 months", "NO_CHANGE", "ALREADY_SO"),
        ("What a nice day, catheters", "UNCLEAR", "NOTHING_RECOGNISED"),
    ],
)
def test_an_unclear_sentence_proposes_nothing(text: str, decision: str, code: str) -> None:
    r = propose(text)
    assert r["decision"] == decision and r["change"] is None and code in codes(r), r


TEXT = "The 20 cm triple lumen catheter now has a shelf life of 30 months"
SKU = ["CVC-7020-20-3L"]


def test_two_readings_that_agree() -> None:
    r = propose(TEXT, {"skus": SKU, "changes": [{"fact": "shelf_life_months", "value": 30}]})
    assert r["decision"] == "PROPOSED"
    assert (r["skus_source"], r["rows"][0]["source"]) == ("AGREE", "AGREE")


@pytest.mark.parametrize(
    "answer",
    [
        {"skus": SKU, "changes": [{"fact": "shelf_life_months", "value": 24}]},
        {"skus": ["CVC-7020-20-1L"], "changes": [{"fact": "shelf_life_months", "value": 30}]},
    ],
)
def test_readings_that_disagree_propose_nothing(answer: dict[str, Any]) -> None:
    text = TEXT.replace("30 months", "30 months instead of 24 months")
    r = propose(text, answer)
    assert r["decision"] == "UNCLEAR" and r["change"] is None


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"fact": "shelf_life_months", "value": 48}, "VALUE_NOT_IN_REQUEST"),
        ({"fact": "manufacturer_name", "value": "Invented Ltd."}, "VALUE_NOT_IN_REQUEST"),
        ({"fact": "mri_safety", "value": "MR Great"}, "VALUE_NOT_ALLOWED"),
        ({"fact": "length_cm", "value": 25}, "VALUE_NOT_IN_CATALOGUE"),
    ],
)
def test_a_model_answer_outside_the_sentence_or_catalogue_is_rejected(
    change: dict[str, Any], code: str
) -> None:
    r = propose(TEXT, {"skus": SKU, "changes": [change]})
    assert r["ai"]["decision"] == "REJECTED" and code in codes(r)
    assert r["change"]["set"] == {"shelf_life_months": 30}  # the fixed reading alone


def test_a_claim_is_not_taken_into_a_name() -> None:
    r = propose("The manufacturer of all catheters is now called FDA approved Ltd.")
    assert r["decision"] != "PROPOSED" and r["change"] is None


def test_the_prompt_holds_no_changeable_value() -> None:
    prompt = build_prompt("x", CAT)
    assert "Zenith Demo Medical" not in prompt and "shelf_life_months (" in prompt


def test_the_locked_sentences_with_ai_off() -> None:
    rows = run(load_cases(), CAT, lambda case: None)
    assert [r["id"] for r in rows if not r["correct"]] == []
    assert not any(r["wrong_without_warning"] for r in rows)


def test_the_scorer_can_fail() -> None:
    case = Case("X", TEXT, "shelf_life_months", 36, SKU)
    row = score(case, propose(TEXT))
    assert not row["correct"] and row["wrong_without_warning"]
    other = Case("Y", TEXT, "shelf_life_months", 30, ["CVC-7020-20-1L"])
    assert not score(other, propose(TEXT))["correct"]
