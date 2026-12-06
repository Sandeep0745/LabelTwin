"""FR-20…FR-22: compiler and closure, one test per class plus conflicts, merges and invariants."""

import inspect
from datetime import date
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from labeltwin.compiler.closure import closure_diff
from labeltwin.compiler.compile import compile_obligations
from labeltwin.compiler.model import (
    LabelElement,
    LabelState,
    RuleSet,
    VariantContext,
)
from labeltwin.rules.loader import load_dataset
from labeltwin.rules.schema import Rule

CTX = VariantContext(sku="S1", pack_level="unit", market="US", language="en")
ON = date(2026, 11, 25)
APPROVED = {"approved_by": "A Person", "approved_at": "2026-11-21", "activated": True}
SOURCE = {
    "document_id": "D",
    "authority": "FDA",
    "citation": "c",
    "url": "u",
    "basis": "regulation",
    "exact_clause": "x",
    "verified_at": "2026-11-21",
    "verified_by": "A Person",
}


def rule(
    rid: str,
    *,
    fact: str = "flag",
    element: str = "EL",
    value_fact: str | None = None,
    phrase: str | None = "PH",
    version: str = "1.0",
    active: bool = True,
    exemptions: list[dict[str, Any]] | None = None,
    judgment: bool = False,
    market: str = "US",
    effective_from: str = "2026-01-01",
) -> Rule:
    ob: dict[str, Any] = {"element_key": element, "element_type": "text", "severity": "blocking"}
    if value_fact:
        ob["required_from_fact"] = value_fact
    else:
        ob["required_phrase"] = phrase
    fx_ctx = {"market": market, "pack_level": "unit"}
    return Rule.model_validate(
        {
            "id": rid,
            "version": version,
            "title": rid,
            "jurisdiction": market,
            "effective_from": effective_from,
            "source": SOURCE,
            "judgment_required": judgment,
            "applicability": {"fact": fact, "eq": True},
            "obligations": [ob],
            "exemptions": exemptions or [],
            "fixtures": [
                {
                    "name": "yes",
                    "facts": {fact: True},
                    "context": fx_ctx,
                    "expected": "JUDGMENT_REQUIRED" if judgment else "REQUIRED",
                },
                {
                    "name": "no",
                    "facts": {fact: False},
                    "context": fx_ctx,
                    "expected": "NOT_APPLICABLE",
                },
            ],
            "review": APPROVED if active else {},
        }
    )


def compile_(rules: list[Rule], facts: dict[str, Any], conflicts: frozenset[str] = frozenset()):  # type: ignore[no-untyped-def]
    return compile_obligations(facts, conflicts, CTX, RuleSet.active(rules), ON)


def label(*elements: LabelElement, exceptions: frozenset[str] = frozenset()) -> LabelState:
    return LabelState(CTX, "C", {e.key: e for e in elements}, exceptions)


def el(key: str, value: Any, *rules: str) -> LabelElement:
    return LabelElement(key=key, element_type="text", value=value, justified_by=frozenset(rules))


PHRASE = {"phrase_key": "PH", "language": "en"}


def test_unmet_when_required_element_is_absent() -> None:
    """FR-22 UNMET, including an element present on NO label (FR-20)."""
    r = closure_diff(compile_([rule("US-A")], {"flag": True}), label())
    assert r.issues["UNMET"] == ("EL",)


def test_orphan_review_and_reviewed_exception() -> None:
    compiled = compile_([rule("US-A")], {"flag": False})
    assert closure_diff(compiled, label(el("EXTRA", {"text": "x"}))).issues["ORPHAN_REVIEW"] == (
        "EXTRA",
    )
    ok = closure_diff(compiled, label(el("EXTRA", {"text": "x"}), exceptions=frozenset({"EXTRA"})))
    assert ok.clean


def test_value_drift() -> None:
    compiled = compile_([rule("US-A", value_fact="name")], {"flag": True, "name": "NEW"})
    r = closure_diff(compiled, label(el("EL", "OLD", "US-A@1.0")))
    assert r.issues["VALUE_DRIFT"] == ("EL",) and r.issues["JUSTIFICATION_DRIFT"] == ()


def test_justification_drift_with_identical_value() -> None:
    compiled = compile_([rule("US-A", version="1.1")], {"flag": True})
    r = closure_diff(compiled, label(el("EL", PHRASE, "US-A@1.0")))
    assert r.issues["JUSTIFICATION_DRIFT"] == ("EL",) and r.issues["VALUE_DRIFT"] == ()


def test_clean_label_is_clean() -> None:
    compiled = compile_([rule("US-A")], {"flag": True})
    assert closure_diff(compiled, label(el("EL", PHRASE, "US-A@1.0"))).clean


def test_unknown_fact_is_unresolved_never_a_pass() -> None:
    """FR-05/FR-22: a missing fact yields UNKNOWN for the rule, and no obligation."""
    compiled = compile_([rule("US-A")], {})
    assert compiled.obligations == {}
    assert closure_diff(compiled, label()).issues["UNKNOWN"] == ("US-A@1.0",)


def test_judgment_required_from_exemption_keeps_the_obligation() -> None:
    exempt = [{"id": "EX-1", "when": {"fact": "claimed", "eq": True}, "reason": "r"}]
    r1 = rule("US-A", exemptions=exempt)
    compiled = compile_([r1], {"flag": True, "claimed": True})
    assert "EL" in compiled.obligations and compiled.obligations["EL"].judgment_required
    assert closure_diff(compiled, label(el("EL", PHRASE, "US-A@1.0"))).issues[
        "JUDGMENT_REQUIRED"
    ] == ("EL",)


def test_conflicting_rules_produce_conflict_not_a_winner() -> None:
    """FR-21: two rules demand different values for one element -> CONFLICT, no arbitrary pick."""
    a = rule("US-A", value_fact="name_a")
    b = rule("US-B", value_fact="name_b")
    compiled = compile_([a, b], {"flag": True, "name_a": "X", "name_b": "Y"})
    assert "EL" not in compiled.obligations
    assert closure_diff(compiled, label()).issues["CONFLICT"] == ("EL",)


def test_compatible_rules_merge_all_justifications() -> None:
    """FR-21: same value from two rules -> one obligation with both justifications and citations."""
    a, b = rule("US-A"), rule("US-B")
    ob = compile_([a, b], {"flag": True}).obligations["EL"]
    assert ob.justifications == frozenset({"US-A@1.0", "US-B@1.0"})
    assert [r for r, _ in ob.cited] == ["US-A@1.0", "US-B@1.0"]


def test_conflicting_source_fact_blocks_and_skips_dependent_rules() -> None:
    """FR-04: a CONFLICT fact blocks the variant; rules reading it are not evaluated on it."""
    compiled = compile_([rule("US-A")], {"flag": None}, conflicts=frozenset({"flag"}))
    report = closure_diff(compiled, label())
    assert report.issues["CONFLICT"] == ("flag",) and report.issues["UNKNOWN"] == ()


def test_only_active_rules_in_market_and_effect_are_compiled() -> None:
    """I-3 plus jurisdiction and effective-date filtering."""
    rules = [
        rule("US-A"),
        rule("US-INACTIVE", element="EL_X", active=False),
        rule("EU-A", element="EL_Y", market="EU"),
        rule("US-FUTURE", element="EL_Z", effective_from="2027-01-01"),
    ]
    assert set(compile_(rules, {"flag": True}).obligations) == {"EL"}


def test_compiler_never_receives_label_state() -> None:
    """Invariant I-1: the compiler's inputs contain no label at all."""
    params = set(inspect.signature(compile_obligations).parameters)
    assert params == {"facts", "conflicting_facts", "ctx", "ruleset", "on"}


def test_compiled_set_hash_is_deterministic() -> None:
    rules = [rule("US-A"), rule("US-B")]
    assert len({compile_(rules, {"flag": True}).content_hash for _ in range(3)}) == 1


_DS = load_dataset()
_US_FACTS = sorted(
    {
        f
        for r in _DS.rules
        if r.jurisdiction.value == "US"
        for f in r.facts_used()
        if f not in {"approved_gtin", "units_per_pack"}
    }
)


@settings(max_examples=60, deadline=None)
@given(st.sets(st.sampled_from(_US_FACTS)))
def test_property_unknown_never_passes(nulled: set[str]) -> None:
    """Hypothesis property: whenever any fact a rule needs is unknown, the result is never clean
    and every rule that could not decide is reported UNKNOWN (fail closed)."""
    sku = "CVC-7020-15-1L"
    ctx = VariantContext(sku=sku, pack_level="unit", market="US", language="en")
    facts = {**_DS.family.fact_view(sku, "C", "unit"), **{k: None for k in nulled}}
    compiled = compile_obligations(facts, frozenset(), ctx, RuleSet.active(_DS.rules), ON)
    undecided = {u.key for u in compiled.unresolved if u.kind.value == "UNKNOWN"}
    for r in RuleSet.active(_DS.rules).active_for(ctx, ON):
        if r.evaluate(facts, ctx.as_dict()).outcome.value == "UNKNOWN":
            assert r.key in undecided
    if undecided:
        empty = LabelState(ctx, "C", {})
        assert not closure_diff(compiled, empty).clean
