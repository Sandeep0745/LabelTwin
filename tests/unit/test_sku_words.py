"""FR-66 (ADR-041): a product described in plain words is found from the product facts, never
guessed. The sentences here are NOT the locked set in data/ai_corpus/everyday_v1.txt."""

from typing import Any

import pytest
from scripts.everyday_requests import Case, load_cases, score
from scripts.run_label_prompt_live import file_catalogue

from labeltwin.ai.label_prompt import build_prompt, check_answer, combine, read_fixed

CAT = file_catalogue()


def resolve(text: str, ai: str | None = None) -> dict[str, Any]:
    reading = check_answer(ai, CAT) if ai is not None else None
    return combine(text, CAT, read_fixed(text, CAT), reading).as_dict()


def codes(r: dict[str, Any]) -> set[str]:
    return {f["code"] for f in r["findings"]}


def test_descriptions_come_from_the_product_facts() -> None:
    about = {d.sku: d.text() for d in CAT.descriptions}
    assert about["CVC-7020-15-3L"] == "catheter, 15 cm, 3 lumens, 7 Fr, short"
    assert about["WR-83-L"] == "ruler, long"
    assert set(about) == set(CAT.values("sku"))
    assert "CVC-7020-15-3L = catheter, 15 cm, 3 lumens" in build_prompt("x", CAT)


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("150 mm triple-lumen CVC, outer carton, USA", "CVC-7020-15-3L:shelf:US-en"),
        ("fifteen centimetre single-lumen line, French pouch", "CVC-7020-15-1L:unit:EU-fr"),
        ("7 French catheter 20cm 1 lumen german box", "CVC-7020-20-1L:shelf:EU-de"),
        ("2 French labels for CVC-7020-15-1L unit", "CVC-7020-15-1L:unit:EU-fr"),
        ("us english box for the short ruler", "WR-83-S:shelf:US-en"),
        ("20 cm three lumen, German pouch label, 10 cm wide", "CVC-7020-20-3L:unit:EU-de"),
        ("German pouch label of 10 x 15 cm, 20 cm triple lumen", "CVC-7020-20-3L:unit:EU-de"),
        ("short shelf life, German pouch, 20cm single lumen catheter", "CVC-7020-20-1L:unit:EU-de"),
        ("as long as the catheter is 15cm single lumen: German pouch", "CVC-7020-15-1L:unit:EU-de"),
        ("polish the German pouch label, 15 cm single lumen", "CVC-7020-15-1L:unit:EU-de"),
    ],
)
def test_a_described_product_is_found(text: str, label: str) -> None:
    r = resolve(text)
    assert (r["decision"], r["variant_id"]) == ("RESOLVED", label), r


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("German pouch for the 18 cm single lumen catheter", "NO_SUCH_PRODUCT"),
        ("German pouch, 18 cm or 20 cm single lumen", "NO_SUCH_PRODUCT"),
        ("German box, 15 cm double lumen", "NO_SUCH_PRODUCT"),
        ("German box for the 15 cm ruler", "NO_SUCH_PRODUCT"),
        ("Spanish US pouch label, 15 cm single lumen", "LANGUAGE_OR_MARKET_NOT_OFFERED"),
        ("English pouch label for Japan, 15 cm single lumen", "LANGUAGE_OR_MARKET_NOT_OFFERED"),
    ],
)
def test_what_does_not_exist_is_reported_and_never_replaced(text: str, code: str) -> None:
    r = resolve(text)
    assert r["decision"] == "NOT_FOUND" and r["candidates"] == [] and code in codes(r)


def test_an_incomplete_description_limits_the_choice() -> None:
    r = resolve("single use 15 cm catheter, French pouch")  # "single use" is not "single lumen"
    assert r["decision"] == "AMBIGUOUS"
    assert r["candidates"] == ["CVC-7020-15-1L:unit:EU-fr", "CVC-7020-15-3L:unit:EU-fr"]
    assert "ONE_LABEL_PER_REQUEST" not in codes(r)


def test_two_described_products_are_one_too_many() -> None:
    r = resolve("German pouch, 15 and 20 cm triple lumen")
    assert r["decision"] == "AMBIGUOUS" and len(r["candidates"]) == 2
    assert "ONE_LABEL_PER_REQUEST" in codes(r)


def test_a_code_that_contradicts_the_description_is_left_to_the_person() -> None:
    r = resolve("CVC-7020-15-1L, the 20 cm triple lumen one, German pouch")
    assert r["decision"] == "AMBIGUOUS" and "CODE_AND_DESCRIPTION_DIFFER" in codes(r)
    assert r["candidates"] == ["CVC-7020-15-1L:unit:EU-de", "CVC-7020-20-3L:unit:EU-de"]


def test_a_long_catheter_is_worked_out_and_flagged() -> None:
    r = resolve("US pouch label for the long triple lumen catheter")
    assert r["variant_id"] == "CVC-7020-20-3L:unit:US-en" and "SIZE_WORD" in codes(r)


def test_a_model_sku_that_does_not_fit_the_description_is_not_used() -> None:
    ai = (
        '{"sku": "CVC-7020-20-1L", "pack_level": null, "market": null, "language": null, '
        '"change_id": null, "ignored": [], "rationale": "", "abstain": false}'
    )
    r = resolve("French pouch, 15 cm catheter", ai)
    assert r["fields"]["sku"]["source"] == "DISAGREE" and r["variant_id"] is None


# ---- the scoring script ----


def test_the_locked_requests_are_read_with_the_writers_answers() -> None:
    cases = load_cases()
    assert len(cases) == 20 and sum(c.expected is None for c in cases) == 4
    assert cases[13].expected == "WR-83-S:unit:US-en"


def test_a_wrong_label_without_a_warning_is_counted() -> None:
    case = Case("A0", "x", "right")
    wrong = {"decision": "RESOLVED", "variant_id": "other", "candidates": ["other"], "findings": []}
    assert score(case, wrong)["wrong_without_warning"]
    warned = {**wrong, "findings": [{"severity": "review"}]}
    assert not score(case, warned)["wrong_without_warning"]
    assert not score(case, warned)["correct"]
    unclear = {**wrong, "decision": "AMBIGUOUS", "variant_id": None}
    assert score(Case("A0", "x", None), unclear)["correct"]
