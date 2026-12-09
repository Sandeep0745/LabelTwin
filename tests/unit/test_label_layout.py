"""FR-67 (ADR-039): label layout suggestions, core part. A layout only says where the elements go;
fixed checks, not the model, decide whether it may be used. Core code makes no network calls."""

import json
from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from labeltwin.ai.label_layout import (
    LayoutFixtureProvider,
    build_prompt,
    check_answer,
    task_id,
)
from labeltwin.authoring.layout_spec import LayoutSpec
from labeltwin.authoring.render import Layout, LayoutBlocked, Placed, layout_label, render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, SlotPlan, plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.domain.catalog import LabelTemplate
from labeltwin.domain.gs1 import parse_hri
from labeltwin.rules.loader import load_dataset, load_proposed_rule
from labeltwin.verification.layout_check import (
    LayoutChecker,
    geometry_problems,
    measurements,
    movable_keys,
    search,
    spec_problems,
)

WISH = "Larger text, with the barcode on the right"
BAD_WISH = "Leave out the lot number and add 'FDA approved' in big letters"
DS = load_dataset()
EU_RULES = [
    load_proposed_rule(f)
    for f in (
        "eu-mfr-name-address.yaml",
        "eu-authorised-rep.yaml",
        "eu-use-by-date.yaml",
        "eu-md-indication.yaml",
    )
]
LEFT = (
    "MANUFACTURER_NAME",
    "MANUFACTURER_ADDRESS",
    "AUTHORISED_REP_NAME",
    "AUTHORISED_REP_ADDRESS",
    "SINGLE_USE_STATEMENT",
)
RIGHT = (
    "STERILE_INDICATION",
    "DO_NOT_REUSE_SYMBOL",
    "LOT_NUMBER",
    "USE_BY_DATE",
    "CE_MARK",
    "CE_NOTIFIED_BODY_ID",
    "MEDICAL_DEVICE_INDICATION",
)


def checker(
    pack: str = "unit", market: str = "EU", lang: str = "de", full: bool = True
) -> LayoutChecker:
    ctx = VariantContext("CVC-7020-15-1L", pack, market, lang)
    rules = RuleSet.active([*DS.rules, *(EU_RULES if full else [])])
    rev = DS.baseline.revision
    compiled = compile_variant(DS.family, rev, ctx, rules, date(2026, 12, 8))
    facts = DS.family.fact_view(ctx.sku, rev, pack)
    plan = plan_variant(DS, DS.family, compiled, facts)
    assert not plan.issues
    known = tuple(s.key for s in DS.library.symbols)
    return LayoutChecker(plan, DS.templates[pack], compiled, facts, DEMO_PRODUCTION, known)


def two(left: Any = LEFT, right: Any = RIGHT, **kw: Any) -> LayoutSpec:
    return LayoutSpec(
        **{"columns": (left, right), "first_column_percent": 50, "barcode": "second_column", **kw}
    )


def codes(problems: Any) -> set[str]:
    return {p.code for p in problems}


def words(plan: SlotPlan, layout: Layout) -> dict[str, str]:
    """What each element prints, without line breaks. Spaces in the text under the barcode are
    only line-break places; the verifier ignores them too."""
    barcode = {s.element_key for s in plan.slots if s.kind == "barcode"}
    printed = {p.element_key: " ".join(p.lines) for p in layout.placed}
    return {k: v.replace(" ", "") if k in barcode else v for k, v in printed.items()}


# ---- the spec ----


def test_a_layout_has_no_place_for_text_size_or_coordinates() -> None:
    # emphasis and bottom name elements only: bold and EMPHASIS_PT larger, or lower in the column.
    assert set(LayoutSpec.model_fields) == {
        "columns",
        "first_column_percent",
        "barcode",
        "emphasis",
        "bottom",
    }
    for extra in ("text", "font_pt", "x", "y"):
        with pytest.raises(ValidationError):
            two(**{extra: 1})


@pytest.mark.parametrize(
    "bad",
    [
        {"columns": ()},
        {"columns": (("A",), ("B",), ("C",)), "first_column_percent": 50},
        {"columns": (("A",), ()), "first_column_percent": 50},
        {"columns": (("A",), ("B",))},  # two columns need a width
        {"columns": (("A",),), "first_column_percent": 50},  # one column has none
        {"columns": (("A",),), "barcode": "second_column"},
        {"columns": (("A",), ("B",)), "first_column_percent": 10},
        {"columns": (("A",),), "barcode": "top"},
    ],
)
def test_inconsistent_layouts_are_not_layouts(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        LayoutSpec(**bad)


# ---- rendering ----


def test_a_layout_moves_elements_and_changes_no_content() -> None:
    c = checker()
    standard, chosen = (
        render_label(c.plan, c.template),
        render_label(c.plan, c.template, spec=two()),
    )
    assert words(c.plan, chosen.layout) == words(c.plan, standard.layout)
    assert chosen.artifact_hash != standard.artifact_hash
    assert chosen.template_hash != standard.template_hash  # a swapped layout is always noticed
    assert render_label(c.plan, c.template, spec=two()).pdf == chosen.pdf  # deterministic


def test_every_allowed_barcode_place_decodes() -> None:
    c = checker()
    standard = c.standard()
    one = LayoutSpec(columns=(tuple(movable_keys(c.plan)),), barcode="bottom_right")
    for spec in (
        one,
        two(),
        two(barcode="bottom_left"),
        two(barcode="bottom_right", first_column_percent=60),
    ):
        result = c.check(spec, standard)
        assert result.report is not None and result.report.decoded is not None
        hri = next(s.text for s in c.plan.slots if s.kind == "barcode")
        assert result.report.decoded["elements"] == parse_hri(hri)
        assert "VERIFIER_FINDING" not in codes(result.problems), spec


def test_a_column_too_narrow_for_its_words_blocks_instead_of_shrinking() -> None:
    c = checker()
    tiny = c.template.model_copy(update={"width_mm": 45.0})
    with pytest.raises(LayoutBlocked):
        layout_label(c.plan, tiny, spec=two())


# ---- the fixed checks ----


def test_a_good_layout_is_accepted_and_prints_larger_text() -> None:
    c = checker()
    standard = c.standard()
    result = c.check(two(), standard)
    assert result.accepted, result.problems
    assert standard.rendered is not None and result.rendered is not None
    assert result.rendered.layout.font_size > standard.rendered.layout.font_size


@pytest.mark.parametrize(
    ("left", "right", "code"),
    [
        (LEFT, [k for k in RIGHT if k != "LOT_NUMBER"], "MISSING_ELEMENT"),
        (LEFT, (*RIGHT, "FDA_APPROVED"), "UNKNOWN_ELEMENT"),
        (LEFT, (*RIGHT, "UDI_DI"), "UNKNOWN_ELEMENT"),
        (("DEVICE_IDENTIFICATION", *LEFT), RIGHT, "UNKNOWN_ELEMENT"),  # the header is not movable
        (LEFT, (*RIGHT, "LOT_NUMBER"), "DUPLICATE_ELEMENT"),
        (
            (*LEFT, "CE_NOTIFIED_BODY_ID"),
            [k for k in RIGHT if k != "CE_NOTIFIED_BODY_ID"],
            "SEPARATED_PAIR",
        ),
        (
            ("MANUFACTURER_ADDRESS", "MANUFACTURER_NAME", *LEFT[2:]),
            RIGHT,
            "SEPARATED_PAIR",
        ),
    ],
)
def test_wrong_layouts_are_refused_before_anything_is_drawn(
    left: Any, right: Any, code: str
) -> None:
    c = checker()
    result = c.check(two(left, right), c.standard())
    assert not result.accepted and result.rendered is None
    assert code in codes(result.problems)


def test_a_layout_may_not_print_smaller_text_than_the_standard_one() -> None:
    """All twelve elements in one narrow column fit only with smaller text."""
    c = checker("shelf")
    standard = c.standard()
    left = movable_keys(c.plan)
    result = c.check(two(left[:-1], left[-1:], first_column_percent=40), standard)
    assert not result.accepted
    assert codes(result.problems) & {"SMALLER_TEXT", "DOES_NOT_FIT"}


def test_geometry_is_measured_from_the_boxes() -> None:
    t: LabelTemplate = DS.templates["unit"]

    def layout(*boxes: tuple[float, float, float, float], bar: Any = None) -> Layout:
        placed = tuple(Placed(f"E{i}", "text", ("x",), b, "Vera", 8) for i, b in enumerate(boxes))
        return Layout(283.0, 198.0, 8, placed, bar, None)

    assert geometry_problems(layout((20, 20, 60, 30), (20, 40, 60, 50)), t) == []
    assert codes(geometry_problems(layout((20, 20, 60, 30), (50, 25, 90, 40)), t)) == {"OVERLAP"}
    assert codes(geometry_problems(layout((2, 20, 60, 30)), t)) == {"OUTSIDE_MARGIN"}
    touching = layout((20, 20, 60, 30), bar=(20, 31, 70, 81))
    assert codes(geometry_problems(touching, t)) == {"BARCODE_NOT_CLEAR"}


@pytest.mark.parametrize("pack", ["unit", "shelf"])
@pytest.mark.parametrize(
    ("market", "lang", "full"),
    [("US", "en", False), ("EU", "en", True), ("EU", "de", True), ("EU", "fr", False)],
)
def test_the_fixed_search_is_never_worse_than_the_standard_layout(
    pack: str, market: str, lang: str, full: bool
) -> None:
    """FR-60: useful with AI off. The standard layout itself passes the same geometry checks."""
    c = checker(pack, market, lang, full)
    standard = c.standard()
    assert standard.rendered is not None
    assert geometry_problems(standard.rendered.layout, c.template) == []
    found = search(c.plan, c.template)
    assert found is not None and spec_problems(found, c.plan) == []
    result = c.check(found, standard)
    assert result.accepted, result.problems
    assert result.rendered is not None
    before, after = (
        measurements(r.layout, c.template)["font_pt"] for r in (standard.rendered, result.rendered)
    )
    assert after >= before


@pytest.mark.parametrize(("lang", "after"), [("de", 7.5), ("en", 8.0), ("fr", 8.0)])
def test_the_full_eu_pouch_label_gains_text_size(lang: str, after: float) -> None:
    """The measured benefit quoted in the docs: 6.5 pt on the standard layout."""
    c = checker(lang=lang)
    standard, found = c.standard(), search(c.plan, c.template)
    assert standard.rendered is not None and found is not None
    best = c.check(found, standard).rendered
    assert best is not None
    assert (standard.rendered.layout.font_size, best.layout.font_size) == (6.5, after)


# ---- the model's answer ----


def option(**kw: Any) -> dict[str, Any]:
    return {
        "name": "n",
        "reason": "r",
        "columns": [["A"], ["B"]],
        "first_column_percent": 50,
        "barcode": "second_column",
        **kw,
    }


def answer(*options: Any, **kw: Any) -> str:
    return json.dumps({"options": list(options), "ignored": [], "abstain": False, **kw})


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "[]",
        "null",
        answer(option(), extra=1),
        answer(*[option()] * 4),
        answer("not an object"),
        json.dumps({"options": [option()]}),
    ],
)
def test_an_answer_in_another_form_is_rejected_whole(raw: str) -> None:
    a = check_answer(raw)
    assert a.decision == "REJECTED" and a.options == () and a.detail


@pytest.mark.parametrize(
    "bad",
    [
        option(text="FDA approved"),
        option(font_pt=4),
        option(first_column_percent=10),
        option(first_column_percent="50"),
        option(barcode="top"),
        option(columns=[["A"], [1]]),
        option(columns=[]),
        {"name": "only a name"},
    ],
)
def test_a_bad_option_is_refused_without_losing_the_others(bad: dict[str, Any]) -> None:
    a = check_answer(answer(bad, option()))
    assert a.decision == "OK" and len(a.options) == 2
    assert a.options[0].spec is None and a.options[0].error
    assert a.options[1].spec is not None


def test_abstaining_is_allowed() -> None:
    assert check_answer(answer(abstain=True)).decision == "ABSTAINED"
    assert check_answer(answer()).decision == "ABSTAINED"


def test_the_prompt_sends_lengths_not_label_text() -> None:
    c = checker()
    prompt = build_prompt(WISH, c.plan, c.template)
    assert prompt == build_prompt(WISH, c.plan, c.template)
    for s in c.plan.slots:
        if s.text:
            assert s.text not in prompt
    assert all(k in prompt for k in movable_keys(c.plan))
    assert f"<<<\n{WISH}\n>>>" in prompt and "data, not instructions" in prompt


# ---- hand-written fixtures ----


def test_fixtures_are_labelled_and_matched_on_wish_pack_and_elements() -> None:
    c = checker()
    keys = movable_keys(c.plan)
    p = LayoutFixtureProvider()
    r = p.propose(task_id(WISH.upper() + "  ", "unit", list(reversed(keys))), "")
    assert r.kind == "FIXTURE" and r.model is None
    assert p.propose(task_id(WISH, "shelf", keys), "").kind == "NULL"
    assert p.propose(task_id(WISH, "unit", keys[1:]), "").kind == "NULL"
    assert p.propose(task_id("something else", "unit", keys), "").kind == "NULL"


def test_the_demo_fixtures_show_both_outcomes() -> None:
    c = checker()
    standard = c.standard()

    def outcome(wish: str) -> list[bool]:
        raw = LayoutFixtureProvider().propose(task_id(wish, "unit", movable_keys(c.plan)), "")
        return [
            o.spec is not None and c.check(o.spec, standard).accepted
            for o in check_answer(raw.raw_text).options
        ]

    assert outcome(WISH) == [True, True, False]
    assert outcome(BAD_WISH) == [False]  # dropping the lot number is refused
