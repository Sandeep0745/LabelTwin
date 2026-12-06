"""FR-11…FR-14: rule schema, lifecycle, exemptions and evaluation."""

from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from labeltwin.domain.enums import RuleStatus
from labeltwin.rules.dsl import Tri
from labeltwin.rules.schema import Outcome, Rule, lifecycle_status, run_fixtures

US_UNIT = {"market": "US", "pack_level": "unit"}
BASE: dict[str, Any] = {
    "id": "US-TEST-RULE",
    "version": "1.0",
    "title": "test rule",
    "jurisdiction": "US",
    "effective_from": "2026-01-01",
    "source": {
        "document_id": "ECFR-21-801",
        "authority": "FDA",
        "citation": "21 CFR 801.109",
        "url": "https://example.test",
        "basis": "regulation",
    },
    "applicability": {"fact": "rx_device", "eq": True},
    "obligations": [
        {
            "element_key": "RX_STATEMENT",
            "element_type": "phrase",
            "required_phrase": "RX_ONLY",
            "severity": "blocking",
        }
    ],
    "fixtures": [
        {"name": "rx", "facts": {"rx_device": True}, "context": US_UNIT, "expected": "REQUIRED"},
        {
            "name": "otc",
            "facts": {"rx_device": False},
            "context": US_UNIT,
            "expected": "NOT_APPLICABLE",
        },
    ],
}
VERIFIED = {
    **BASE["source"],
    "exact_clause": "801.109(b)(1)",
    "verified_at": "2026-11-22",
    "verified_by": "reviewer",
}


def make(**changes: Any) -> Rule:
    raw = deepcopy(BASE)
    raw.update(changes)
    return Rule.model_validate(raw)


def test_fixtures_pass_and_machine_status_stops_at_fixture_tested() -> None:
    """FR-13: machines may only reach FIXTURE_TESTED."""
    rule = make()
    assert all(actual == f.expected for f, actual in run_fixtures(rule))
    assert lifecycle_status(rule, True) == RuleStatus.FIXTURE_TESTED
    assert lifecycle_status(rule, False) == RuleStatus.SCHEMA_VALIDATED


def test_fixtures_must_be_contrastive() -> None:
    """FR-12: a rule needs a REQUIRED case and a NOT_APPLICABLE / JUDGMENT_REQUIRED case."""
    one_sided = [BASE["fixtures"][0], {**BASE["fixtures"][0], "name": "rx2"}]
    with pytest.raises(ValidationError, match="contrastive"):
        make(fixtures=one_sided)


def test_fixture_for_another_market_rejected() -> None:
    fx = deepcopy(BASE["fixtures"])
    fx[1]["context"]["market"] = "EU"
    with pytest.raises(ValidationError, match="another market"):
        make(fixtures=fx)


def test_approval_requires_verified_citation() -> None:
    """FR-13 / G0: the loader refuses approval while the citation is a claim."""
    with pytest.raises(ValidationError, match="unverified"):
        make(review={"approved_by": "ra", "approved_at": "2026-11-22"})


def test_placeholder_clause_does_not_count_as_verified() -> None:
    src = {**VERIFIED, "exact_clause": "VERIFY_AT_RULE_REVIEW"}
    with pytest.raises(ValidationError, match="unverified"):
        make(source=src, review={"approved_by": "ra", "approved_at": "2026-11-22"})


def test_activation_requires_approval() -> None:
    with pytest.raises(ValidationError, match="without an approval"):
        make(review={"activated": True})


def test_verified_approved_activated_rule_is_active() -> None:
    rule = make(
        source=VERIFIED,
        review={"approved_by": "ra", "approved_at": "2026-11-22", "activated": True},
    )
    assert lifecycle_status(rule, True) == RuleStatus.ACTIVE_FOR_DEMO


def test_ai_approval_cannot_be_recorded_as_human() -> None:
    """ADR-015: AI review is allowed only when explicitly marked provisional."""
    with pytest.raises(ValidationError, match="ai_provisional"):
        make(source=VERIFIED, review={"approved_by": "Claude", "approved_at": "2026-11-21"})


def test_ai_provisional_approval_is_flagged() -> None:
    rule = make(
        source=VERIFIED,
        review={
            "approved_by": "Claude (AI, provisional)",
            "approved_at": "2026-11-21",
            "activated": True,
            "reviewer_kind": "ai_provisional",
        },
    )
    assert rule.provisional and lifecycle_status(rule, True) == RuleStatus.ACTIVE_FOR_DEMO
    human = make(source=VERIFIED, review={"approved_by": "A Person", "approved_at": "2026-11-21"})
    assert not human.provisional


def test_content_hash_ignores_review_but_tracks_meaning() -> None:
    a = make(source=VERIFIED)
    b = make(source=VERIFIED, review={"approved_by": "ra", "approved_at": "2026-11-22"})
    c = make(source=VERIFIED, applicability={"fact": "rx_device", "eq": False})
    assert a.content_hash == b.content_hash
    assert a.content_hash != c.content_hash


def test_obligation_needs_exactly_one_value_source() -> None:
    bad = [{"element_key": "X_Y", "element_type": "text", "severity": "blocking"}]
    with pytest.raises(ValidationError, match="exactly one"):
        make(obligations=bad)


def test_evaluate_resolves_value_and_justification() -> None:
    out = make().evaluate({"rx_device": True}, {**US_UNIT, "language": "en"})
    assert out.outcome == Outcome.REQUIRED and out.applicability == Tri.TRUE
    (ob,) = out.obligations
    assert ob.required_value == {"phrase_key": "RX_ONLY", "language": "en"}
    assert ob.justification.rule_id == "US-TEST-RULE"
    assert ob.justification.citation_verified is False


def test_unknown_applicability_yields_no_obligations() -> None:
    out = make().evaluate({}, US_UNIT)
    assert out.outcome == Outcome.UNKNOWN and out.obligations == []


class TestExemptions:
    """FR-14 / M-5: exemptions route to a human; they never silently drop an obligation."""

    EXEMPT = [
        {
            "id": "EXC-1",
            "when": {"fact": "exception_claimed", "eq": True},
            "reason": "claimed exception",
        }
    ]
    FIXTURES = [
        {
            "name": "normal",
            "facts": {"rx_device": True, "exception_claimed": False},
            "context": US_UNIT,
            "expected": "REQUIRED",
        },
        {
            "name": "claimed",
            "facts": {"rx_device": True, "exception_claimed": True},
            "context": US_UNIT,
            "expected": "JUDGMENT_REQUIRED",
        },
    ]

    def test_triggered_exemption_keeps_obligation_as_judgment(self) -> None:
        rule = make(exemptions=self.EXEMPT, fixtures=self.FIXTURES)
        out = rule.evaluate({"rx_device": True, "exception_claimed": True}, US_UNIT)
        assert out.outcome == Outcome.JUDGMENT_REQUIRED
        assert out.triggered_exemptions == ["EXC-1"]
        (ob,) = out.obligations
        assert ob.judgment_required and ob.justification.exemption_ids == ["EXC-1"]

    def test_unknown_exemption_condition_fails_closed(self) -> None:
        rule = make(exemptions=self.EXEMPT, fixtures=self.FIXTURES)
        assert rule.evaluate({"rx_device": True}, US_UNIT).outcome == Outcome.JUDGMENT_REQUIRED

    def test_untriggered_exemption_is_plain_required(self) -> None:
        rule = make(exemptions=self.EXEMPT, fixtures=self.FIXTURES)
        out = rule.evaluate({"rx_device": True, "exception_claimed": False}, US_UNIT)
        assert out.outcome == Outcome.REQUIRED and not out.obligations[0].judgment_required

    def test_exemption_facts_count_as_used(self) -> None:
        rule = make(exemptions=self.EXEMPT, fixtures=self.FIXTURES)
        assert "exception_claimed" in rule.facts_used()
