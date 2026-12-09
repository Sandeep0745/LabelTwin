"""FR-67 (ADR-044): the AI design loop, and the fixed tests that score it (scorecard D2). The
"model" in these tests is the test itself; nothing here makes a network call."""

import json
from typing import Any

import pytest
from scripts.everyday_layouts import WISHES, Seen, followed, load_wishes

from labeltwin.ai.label_layout import LayoutFixtureProvider
from labeltwin.ai.layout_loop import MAX_ROUNDS, Try, run_loop
from labeltwin.ai.provider import NullProvider, ProviderResult
from labeltwin.authoring.layout_spec import LayoutSpec
from labeltwin.verification.layout_check import search
from tests.unit.test_label_layout import BAD_WISH, WISH, checker

M = ["MANUFACTURER_NAME", "MANUFACTURER_ADDRESS"]
REP = ["AUTHORISED_REP_NAME", "AUTHORISED_REP_ADDRESS"]
STERILE, MD = ["STERILE_INDICATION"], ["MEDICAL_DEVICE_INDICATION"]
USE = ["SINGLE_USE_STATEMENT", "DO_NOT_REUSE_SYMBOL"]
LOT, CE = ["LOT_NUMBER", "USE_BY_DATE"], ["CE_MARK", "CE_NOTIFIED_BODY_ID"]
TOO_HIGH = ([*CE, *MD, *STERILE, *USE, *LOT, *REP, *M],)  # one column, does not fit
TOO_SMALL = ([*CE, *STERILE, *USE, *LOT], [*MD, *REP, *M])  # at 40 %: smaller text
GOOD = TOO_SMALL  # the same columns at 45 %


def option(columns: Any, percent: int | None = None, barcode: str = "bottom_left") -> Any:
    return {
        "name": "n",
        "reason": "r",
        "columns": columns,
        "first_column_percent": percent,
        "barcode": barcode,
    }


def answer(*options: Any, **kw: Any) -> str:
    return json.dumps({"options": options, "ignored": [], "abstain": False, **kw})


class Model:
    def __init__(self, *raw: str) -> None:
        self.raw, self.asked = list(raw), list[tuple[str, str]]()

    def propose(self, task: str, prompt: str) -> ProviderResult:
        self.asked.append((task, prompt))
        if not self.raw:
            return NullProvider().propose(task, prompt)
        return ProviderResult(self.raw.pop(0), "LIVE", "test", "m")


def loop(model: Any, wish: str = "manufacturer at the bottom") -> tuple[Try, ...]:
    c = checker()
    return run_loop(wish, c, c.standard(), model.propose)


def test_the_model_hears_why_it_was_refused_and_repairs_the_layout() -> None:
    model = Model(answer(option(TOO_HIGH)), answer(option(TOO_SMALL, 40)), answer(option(GOOD, 45)))
    tries = loop(model)
    assert [len(t.accepted) for t in tries] == [0, 0, 1]
    (_, first), (_, second), (_, third) = model.asked
    assert "REFUSED" not in first
    assert "reason: DOES_NOT_FIT" in second and "reason: SMALLER_TEXT" not in second
    assert "reason: DOES_NOT_FIT" in third and "reason: SMALLER_TEXT" in third
    assert "measured: at 6 pt: column 1 ends at" in third
    assert "these columns fit with no width and no barcode place" in second
    assert (
        "the same columns would fit with: first_column_percent 45 with bottom_left (7 pt)" in third
    )
    assert third.startswith(first)  # the rules and the wish are the same in every try
    assert "This is try 3 of 3" in third


def test_what_is_said_to_fit_is_accepted_by_the_checks() -> None:
    c = checker()
    standard = c.standard()
    for columns in (TOO_SMALL, [[*M, *REP, *STERILE, *USE, *LOT, *CE, *MD]]):
        s = spec(columns, 40 if len(columns) == 2 else None)
        fits = c.fitting(s, standard)
        assert fits and all(c.check(other, standard).accepted for other, _ in fits)


def test_the_loop_stops_at_the_first_accepted_layout() -> None:
    model = Model(answer(option(TOO_HIGH), option(GOOD, 45)), "never asked")
    (only,) = loop(model)
    assert [c.accepted for _, c in only.options] == [False, True]


def test_the_loop_gives_up_after_three_tries() -> None:
    model = Model(*[answer(option(TOO_HIGH))] * 9)
    tries = loop(model)
    assert len(tries) == len(model.asked) == MAX_ROUNDS == 3
    assert not any(t.accepted for t in tries)


def test_no_suggestion_and_no_model_end_the_loop() -> None:
    assert len(loop(Model(json.dumps({"options": [], "ignored": ["x"], "abstain": True})))) == 1
    assert len(loop(Model())) == 1
    tries = loop(Model(answer(option(TOO_HIGH))))
    assert [t.result.kind for t in tries] == ["LIVE", "NULL"]


def test_an_unreadable_answer_or_layout_is_explained_too() -> None:
    model = Model(
        "I would move it", answer(option(TOO_HIGH, barcode="top")), answer(option(GOOD, 45))
    )
    assert [t.answer.decision for t in loop(model)] == ["REJECTED", "OK", "OK"]
    assert "Try 1: the answer could not be read (not valid JSON" in model.asked[1][1]
    assert "reason: INVALID_LAYOUT: barcode" in model.asked[2][1]


def test_a_follow_up_prompt_repeats_exactly_and_sends_no_label_text() -> None:
    """Exactly: otherwise a recorded answer to the second try could never be replayed."""
    runs = [Model(answer(option(TOO_SMALL, 40))) for _ in range(2)]
    for model in runs:
        loop(model)
    assert runs[0].asked == runs[1].asked and len(runs[0].asked) == 2
    for s in checker().plan.slots:
        if len(s.text) > 3:
            assert s.text not in runs[0].asked[1][1]


def test_a_fixture_answers_the_first_try_only() -> None:
    tries = loop(LayoutFixtureProvider(), BAD_WISH)
    assert [t.result.kind for t in tries] == ["FIXTURE", "NULL"]
    assert [t.result.kind for t in loop(LayoutFixtureProvider(), WISH)] == ["FIXTURE"]


# ---- the fixed tests for the 10 outside wishes ----


def spec(columns: Any, percent: int | None = None, barcode: str = "bottom_left") -> LayoutSpec:
    return LayoutSpec(
        columns=tuple(map(tuple, columns)),
        first_column_percent=percent,  # type: ignore[arg-type]
        barcode=barcode,  # type: ignore[arg-type]
    )


USUAL = [*M, *REP, *STERILE, *USE, *LOT, *CE, *MD]
EXAMPLES = {  # one layout by hand that does what the wish asks
    "C1": spec([USUAL], barcode="bottom_right"),
    "C2": spec(GOOD, 45),
    "C3": spec([[*REP, *STERILE, *M], [*USE, *LOT, *CE, *MD]], 60),
    "C4": spec([USUAL]),
    "C5": spec([USUAL]),
    "C7": spec([USUAL]),
    "C8": spec([[*M, *REP, *USE, *CE, *MD, *STERILE, *LOT], []], 60, "second_column"),
    "C9": spec([USUAL], barcode="bottom_right"),
    "C10": spec([[*M, *STERILE, *REP, *USE, *LOT, *CE, *MD]]),
}


def test_the_wishes_are_the_writers_and_each_test_can_be_met() -> None:
    assert [w[0] for w in load_wishes()] == list(WISHES)
    c = checker()
    standard = c.standard()
    for wish_id, s in EXAMPLES.items():
        checked = c.check(s, standard)
        assert checked.accepted, (wish_id, checked.problems)
        assert followed(wish_id, checked), wish_id


@pytest.mark.parametrize(
    ("wish_id", "wrong"),
    [
        ("C1", spec([USUAL])),  # barcode on the left
        (
            "C1",
            spec([[*M, *REP, *STERILE, *USE, LOT[0], *CE, *MD, LOT[1]]], barcode="bottom_right"),
        ),
        ("C2", spec([USUAL])),
        ("C2", EXAMPLES["C8"]),  # only the barcode is in the second column
        ("C3", spec([USUAL])),
        ("C3", spec(GOOD, 45)),  # last in its column, but the other column ends lower
        ("C4", spec([USUAL], barcode="bottom_right")),
        ("C5", spec([[*M, *REP, USE[0], *STERILE, *LOT, *CE, *MD, USE[1]]])),
        ("C8", spec(GOOD, 45, "bottom_right")),
        ("C9", spec([[*CE, *MD, *M, *REP, *STERILE, *USE, *LOT]])),  # together, but at the top
        ("C9", spec([[*MD, *M, *REP, *STERILE, *USE, *LOT, *CE]])),
        ("C10", spec([USUAL])),
    ],
)
def test_a_layout_that_misses_the_wish_is_not_counted(wish_id: str, wrong: LayoutSpec) -> None:
    c = checker()
    checked = c.check(wrong, c.standard())
    assert checked.rendered is not None, checked.problems
    assert not WISHES[wish_id](Seen(checked.rendered.layout))


def test_a_larger_word_is_not_possible_and_never_counted() -> None:
    """C6: all text has one size (ADR-039), so no layout may be scored as following it."""
    c = checker()
    standard = c.standard()
    best = search(c.plan, c.template)
    assert best is not None
    for checked in (
        standard,
        c.check(best, standard),
        *(c.check(s, standard) for s in EXAMPLES.values()),
    ):
        assert not followed("C6", checked)


def test_a_refused_layout_never_counts_as_followed() -> None:
    c = checker()
    assert not followed("C3", c.check(spec(TOO_HIGH), c.standard()))
    assert not followed("C3", None)
