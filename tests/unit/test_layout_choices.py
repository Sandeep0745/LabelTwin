"""Scorecard phase 2 (FR-67, ADR-051): emphasis and bottom, the two layout choices added for the
three outside wishes the AI could not follow before (C3, C6 and C9 of everyday_v1 part C). Every
layout here is written by the test; the fixed checks decide, as for a model's answer."""

import json

import pytest
from pydantic import ValidationError
from scripts.everyday_layouts import followed

from labeltwin.ai.label_layout import PROMPT_VERSION, build_prompt, check_answer
from labeltwin.authoring.layout_spec import EMPHASIS_PT, LayoutSpec
from labeltwin.authoring.render import FONT, FONT_BOLD, layout_label
from labeltwin.verification.layout_check import movable_keys, spec_problems
from tests.unit.test_label_layout import checker

CK = checker()
KEYS = movable_keys(CK.plan)
STANDARD = CK.standard()
M = ("MANUFACTURER_NAME", "MANUFACTURER_ADDRESS")
REP = ("AUTHORISED_REP_NAME", "AUTHORISED_REP_ADDRESS")
MARKS = ("MEDICAL_DEVICE_INDICATION", "CE_MARK", "CE_NOTIFIED_BODY_ID")


def one(**kw: object) -> LayoutSpec:
    return LayoutSpec.model_validate({"columns": [KEYS], "barcode": "bottom_right", **kw})


def last(*tail: str) -> tuple[str, ...]:
    return (*(k for k in KEYS if k not in tail), *tail)


def test_a_layout_without_the_new_choices_is_stored_and_hashed_as_before() -> None:
    old = {"columns": [["A"], ["B"]], "first_column_percent": 50, "barcode": "bottom_left"}
    assert LayoutSpec.model_validate(old).model_dump(mode="json") == old


def test_emphasis_prints_bold_and_larger_and_nothing_else_changes() -> None:
    plain = layout_label(CK.plan, CK.template, spec=one())
    bold = layout_label(CK.plan, CK.template, spec=one(emphasis=["STERILE_INDICATION"]))
    by_key = {p.element_key: p for p in bold.placed}
    assert bold.font_size == plain.font_size
    assert by_key["STERILE_INDICATION"].font == FONT_BOLD
    assert by_key["STERILE_INDICATION"].size == bold.font_size + EMPHASIS_PT
    assert {p.font for k, p in by_key.items() if k in KEYS and k != "STERILE_INDICATION"} == {FONT}


def test_at_most_three_elements_are_emphasised() -> None:
    with pytest.raises(ValidationError):
        one(emphasis=KEYS[:4])


def test_bottom_moves_boxes_down_into_free_space_only() -> None:
    # A text directly above, so the bottom group starts a line either way. (A group that shared a
    # line with symbols above needs one more line, and may print smaller: SMALLER_TEXT.)
    order = [last(*REP, *M)]
    top = layout_label(CK.plan, CK.template, spec=one(columns=order))
    low = layout_label(CK.plan, CK.template, spec=one(columns=order, bottom=list(M)))
    a = {p.element_key: p.bbox for p in top.placed}
    b = {p.element_key: p.bbox for p in low.placed}
    assert low.font_size == top.font_size
    for k in KEYS:
        height = (b[k][3] - b[k][1], a[k][3] - a[k][1])
        assert height[0] == pytest.approx(height[1])  # nothing grows or shrinks
        assert b[k][1] >= a[k][1] - 1e-6  # nothing moves up
    assert b[M[1]][3] > a[M[1]][3]
    assert low.barcode_bbox is not None and top.barcode_bbox is not None
    assert low.barcode_bbox[1] >= top.barcode_bbox[1]


@pytest.mark.parametrize(
    ("kw", "code"),
    [
        ({"emphasis": ["NOT_ON_LABEL"]}, "UNKNOWN_EMPHASIS"),
        ({"bottom": ["NOT_ON_LABEL"]}, "UNKNOWN_BOTTOM"),
        ({"bottom": [KEYS[0]]}, "BOTTOM_NOT_LAST"),
        ({"columns": [last(*M)], "bottom": [M[1]]}, "SEPARATED_PAIR"),
    ],
)
def test_the_checks_refuse_bad_choices(kw: dict[str, object], code: str) -> None:
    assert code in {p.code for p in spec_problems(one(**kw), CK.plan)}


@pytest.mark.parametrize(
    ("wish", "spec"),
    [
        ("C6", {"emphasis": ["STERILE_INDICATION"]}),
        ("C3", {"columns": [last(*M)], "bottom": list(M)}),
        (
            "C9",
            {
                "columns": [
                    KEYS[:5],
                    [k for k in KEYS[5:] if k not in MARKS] + list(MARKS),
                ],
                "first_column_percent": 50,
                "barcode": "bottom_left",
                "bottom": list(MARKS),
            },
        ),
    ],
)
def test_the_three_wishes_missed_before_can_now_be_followed(wish: str, spec: dict) -> None:
    """Shows that the choices exist and pass every check; whether a model picks them is measured
    by scripts/everyday_layouts.py with live answers, not here."""
    checked = CK.check(one(**spec), STANDARD)
    assert checked.accepted, checked.problems
    assert followed(wish, checked)


def test_the_prompt_offers_the_new_choices_and_old_answers_are_still_read() -> None:
    prompt = build_prompt("Make sterile stand out", CK.plan, CK.template)
    assert PROMPT_VERSION == "label-layout-4"
    assert '"emphasis": [], "bottom": []' in prompt
    option = {"name": "n", "reason": "r", "columns": [KEYS], "first_column_percent": None}
    v3 = {"options": [{**option, "barcode": "bottom_left"}], "ignored": [], "abstain": False}
    v4_option = {**option, "barcode": "bottom_left", "emphasis": ["STERILE_INDICATION"]}
    v4 = {"options": [v4_option], "ignored": [], "abstain": False}
    for raw, emphasis in ((v3, ()), (v4, ("STERILE_INDICATION",))):
        answer = check_answer(json.dumps(raw))
        spec = answer.options[0].spec
        assert spec is not None and spec.emphasis == emphasis
