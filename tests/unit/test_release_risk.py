"""FR-49 (ADR-033): rule-based release risk ranking. A transparent points score over visible
signals, capped per signal, banded; deterministic order; look-alike siblings found from facts.
Not machine learning and not a probability: the policy file says so and is AI-provisional."""

from typing import Any

import pytest
from pydantic import ValidationError

from labeltwin.governance.release_risk import (
    SIGNALS,
    RiskPolicy,
    VariantSignals,
    load_policy,
    look_alikes,
    rank,
    score_variant,
)


def policy(**overrides: Any) -> RiskPolicy:
    raw: dict[str, Any] = {
        "provenance": "AI_PROVISIONAL",
        "reviewer_kind": "ai_provisional",
        "written_by": "test",
        "version": "0.1",
        "recent_rule_days": 90,
        "bands": {"high": 40, "medium": 15},
        "signals": {code: {"points": 5, "cap": 10, "label": code} for code in SIGNALS},
    }
    raw["signals"]["UNMET_OBLIGATION"] = {"points": 20, "cap": 60, "label": "unmet"}
    raw.update(overrides)
    return RiskPolicy.model_validate(raw)


def sig(vid: str, **items: list[str]) -> VariantSignals:
    return VariantSignals(vid, {k: tuple(v) for k, v in items.items()})


def test_no_signals_scores_zero_and_low() -> None:
    """FR-49: a variant with nothing open is LOW with an empty reason list."""
    risk = score_variant(sig("A"), policy())
    assert (risk.score, risk.band, risk.signals) == (0, "LOW", ())


def test_score_sums_points_per_item_with_a_cap_per_signal() -> None:
    """FR-49: count x points, capped per signal; every reason keeps its items."""
    risk = score_variant(
        sig(
            "A",
            UNMET_OBLIGATION=["LOT", "UDI"],  # 2 x 20 = 40 (cap 60)
            LOOK_ALIKE_SIBLING=["B", "C", "D"],  # 3 x 5 = 15 -> cap 10
        ),
        policy(),
    )
    assert risk.score == 50 and risk.band == "HIGH"
    by_code = {s.code: s for s in risk.signals}
    assert by_code["UNMET_OBLIGATION"].points == 40 and not by_code["UNMET_OBLIGATION"].capped
    assert by_code["LOOK_ALIKE_SIBLING"].points == 10 and by_code["LOOK_ALIKE_SIBLING"].capped
    assert by_code["LOOK_ALIKE_SIBLING"].items == ("B", "C", "D")
    assert [s.code for s in risk.signals] == ["UNMET_OBLIGATION", "LOOK_ALIKE_SIBLING"]


def test_bands_follow_the_thresholds() -> None:
    p = policy()
    assert score_variant(sig("A", JUDGMENT_REQUIRED=["x"]), p).band == "LOW"  # 5
    assert score_variant(sig("A", JUDGMENT_REQUIRED=["x", "y"], VALUE_DRIFT=["z"]), p).band == (
        "MEDIUM"  # 10 + 5
    )
    assert score_variant(sig("A", UNMET_OBLIGATION=["x", "y"]), p).band == "HIGH"  # 40


def test_unknown_signal_code_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown signal"):
        score_variant(sig("A", MADE_UP=["x"]), policy())


def test_ranking_is_by_score_then_variant_id() -> None:
    ranked = rank(
        [
            sig("B", JUDGMENT_REQUIRED=["x"]),
            sig("A", JUDGMENT_REQUIRED=["x"]),
            sig("C", UNMET_OBLIGATION=["x"]),
            sig("D"),
        ],
        policy(),
    )
    assert [r.variant_id for r in ranked] == ["C", "A", "B", "D"]
    assert [r.rank for r in ranked] == [1, 2, 3, 4]


def test_policy_must_cover_every_signal_and_keep_sane_numbers() -> None:
    raw_signals = {code: {"points": 5, "cap": 10, "label": code} for code in SIGNALS}
    with pytest.raises(ValidationError):
        policy(signals={k: v for k, v in raw_signals.items() if k != "VALUE_DRIFT"})
    with pytest.raises(ValidationError):
        policy(signals={**raw_signals, "EXTRA": {"points": 1, "cap": 1, "label": "x"}})
    with pytest.raises(ValidationError):
        policy(signals={**raw_signals, "VALUE_DRIFT": {"points": -1, "cap": 10, "label": "x"}})
    with pytest.raises(ValidationError):
        policy(signals={**raw_signals, "VALUE_DRIFT": {"points": 10, "cap": 5, "label": "x"}})
    with pytest.raises(ValidationError):
        policy(bands={"high": 10, "medium": 10})


def test_shipped_policy_is_marked_ai_provisional_and_not_a_model() -> None:
    """Honesty rule: the weights are Claude's triage policy, pending human review (H-9)."""
    p = load_policy()
    assert p.reviewer_kind == "ai_provisional" and p.provenance == "AI_PROVISIONAL"
    assert set(p.signals) == set(SIGNALS)
    # What already blocks release today weighs more than what only needs a look.
    w = p.signals
    assert w["UNMET_OBLIGATION"].points > w["JUDGMENT_REQUIRED"].points
    assert w["VERIFIER_BLOCKING"].points > w["VERIFIER_REVIEW"].points
    assert w["UNKNOWN_OR_CONFLICT"].points > w["LOOK_ALIKE_SIBLING"].points


def test_look_alikes_differ_in_exactly_one_identity_fact() -> None:
    """FR-49: siblings whose facts differ in one non-identifier fact can be mixed up on a shelf;
    identifiers (e.g. the GTIN) are ignored, two differences are not a look-alike."""
    base = {"french_size": 7, "rx_device": True}
    facts = {
        "S-15-1L": {**base, "length_cm": 15, "lumen_count": 1, "approved_gtin": "1"},
        "S-15-3L": {**base, "length_cm": 15, "lumen_count": 3, "approved_gtin": "2"},
        "S-20-1L": {**base, "length_cm": 20, "lumen_count": 1, "approved_gtin": "3"},
        "S-20-3L": {**base, "length_cm": 20, "lumen_count": 3, "approved_gtin": "4"},
    }
    found = look_alikes(facts, ignore={"approved_gtin"})
    assert found["S-15-1L"] == (("S-15-3L", "lumen_count"), ("S-20-1L", "length_cm"))
    assert ("S-20-3L", "length_cm") not in found["S-15-1L"]
    assert all(len(v) == 2 for v in found.values())
    assert look_alikes({"ONLY": base}, ignore=()) == {"ONLY": ()}
    # A fact missing on one side counts as a difference.
    assert look_alikes({"A": {"x": 1}, "B": {"x": 1, "y": 2}}, ignore=()) == {
        "A": (("B", "y"),),
        "B": (("A", "y"),),
    }


def test_risk_as_dict_states_what_it_is() -> None:
    d = score_variant(sig("A", VALUE_DRIFT=["UDI"]), policy()).as_dict()
    assert d["variant_id"] == "A" and d["score"] == 5 and d["band"] == "LOW"
    assert d["signals"] == [
        {
            "code": "VALUE_DRIFT",
            "label": "VALUE_DRIFT",
            "count": 1,
            "points": 5,
            "capped": False,
            "items": ["UDI"],
        }
    ]
