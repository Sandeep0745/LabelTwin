"""FR-05, FR-10: typed DSL with three-valued logic."""

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from labeltwin.domain.enums import Jurisdiction, PackLevel
from labeltwin.rules.dsl import Tri, parse_predicate

T, F, U = Tri.TRUE, Tri.FALSE, Tri.UNKNOWN
CTX = {"market": "US", "pack_level": "unit", "language": "en", "sku": "S1"}
AS_FACT = {T: True, F: False, U: None}


def ev(raw: Any, facts: dict[str, Any] | None = None, ctx: dict[str, Any] | None = None) -> Tri:
    return parse_predicate(raw).evaluate(facts or {}, ctx or CTX)


class TestParsing:
    def test_accepts_spec_example(self) -> None:
        raw = {
            "all": [
                {"fact": "udi_required", "eq": True},
                {"context": "pack_level", "in": ["unit", "shelf"]},
            ]
        }
        assert ev(raw, {"udi_required": True}) == T

    @pytest.mark.parametrize(
        "raw",
        [
            {"fact": "x"},  # no operator
            {"fact": "x", "eq": 1, "ne": 2},  # two operators
            {"fact": "x", "context": "market", "eq": "US"},  # two subjects
            {"context": "region", "eq": "US"},  # context key not whitelisted
            {"context": "market", "present": True},  # present is for facts only
            {"fact": "x", "gt": 3},  # unknown operator
            {"fact": "__import__('os')", "eq": 1},  # code-like key
            {"fact": "Rx", "eq": True},  # keys are lower_snake
            {"all": []},
            {"fact": "x", "in": []},
            {"fact": "x", "eq": {"nested": "object"}},
            {"lambda": "x: True"},
        ],
    )
    def test_rejects_malformed(self, raw: Any) -> None:
        with pytest.raises(ValidationError):
            parse_predicate(raw)


class TestThreeValuedLogic:
    def test_missing_or_null_fact_is_unknown_never_false(self) -> None:
        assert ev({"fact": "sterile", "eq": True}) == U
        assert ev({"fact": "sterile", "eq": True}, {"sterile": None}) == U
        assert ev({"fact": "sterile", "ne": True}) == U

    def test_present_is_never_unknown(self) -> None:
        assert ev({"fact": "lot", "present": True}) == F
        assert ev({"fact": "lot", "present": False}) == T
        assert ev({"fact": "lot", "present": True}, {"lot": "A1"}) == T

    @pytest.mark.parametrize(
        ("a", "b", "and_", "or_"),
        [(T, T, T, T), (T, F, F, T), (T, U, U, T), (F, U, F, U), (U, U, U, U), (F, F, F, F)],
    )
    def test_kleene_tables(self, a: Tri, b: Tri, and_: Tri, or_: Tri) -> None:
        facts = {"a": AS_FACT[a], "b": AS_FACT[b]}
        pa, pb = {"fact": "a", "eq": True}, {"fact": "b", "eq": True}
        assert ev({"all": [pa, pb]}, facts) == and_
        assert ev({"any": [pa, pb]}, facts) == or_

    def test_not_keeps_unknown(self) -> None:
        assert ev({"not": {"fact": "a", "eq": True}}) == U
        assert ev({"not": {"fact": "a", "eq": True}}, {"a": False}) == T

    def test_strict_types(self) -> None:
        assert ev({"fact": "n", "eq": 1}, {"n": True}) == F
        assert ev({"fact": "n", "eq": "1"}, {"n": 1}) == F
        assert ev({"fact": "n", "eq": 1}, {"n": 1.0}) == T

    def test_string_enums_match_plain_strings(self) -> None:
        """Regression from the deleted prototype: PackLevel.UNIT must match 'unit'."""
        ctx = {"pack_level": PackLevel.UNIT, "market": Jurisdiction.US}
        assert ev({"context": "pack_level", "in": ["unit", "shelf"]}, ctx=ctx) == T
        assert ev({"context": "market", "eq": "US"}, ctx=ctx) == T

    def test_facts_used(self) -> None:
        p = parse_predicate(
            {"any": [{"fact": "a", "eq": 1}, {"not": {"fact": "b", "present": True}}]}
        )
        assert p.facts_used() == {"a", "b"}


@given(st.sampled_from([True, False, None]), st.sampled_from([True, False, None]))
def test_property_double_negation_and_unknown_never_passes_and(a: Any, b: Any) -> None:
    """Property: not(not p) == p, and an AND containing an UNKNOWN is never TRUE."""
    facts = {"a": a, "b": b}
    p = {"fact": "a", "eq": True}
    assert ev({"not": {"not": p}}, facts) == ev(p, facts)
    both = ev({"all": [p, {"fact": "b", "eq": True}]}, facts)
    if a is None or b is None:
        assert both != T
