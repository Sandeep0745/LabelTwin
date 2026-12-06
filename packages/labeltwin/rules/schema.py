"""Versioned rule definition and single-rule evaluation. FR-11…FR-14 (PROJECT.md §3.3–3.4).

A rule says: in jurisdiction J, within its effective dates, IF applicability(facts, context) THEN
these label elements are required with these values. Exemptions never drop an obligation silently:
they turn it into JUDGMENT_REQUIRED for a named human role (M-5). The compiler (Phase 2) combines
the outcomes of many rules.
"""

from collections.abc import Mapping
from datetime import date
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from labeltwin.domain.enums import (
    Jurisdiction,
    PackLevel,
    ReviewerKind,
    Role,
    RuleStatus,
    Severity,
)
from labeltwin.domain.hashing import content_hash
from labeltwin.domain.keys import FACT_KEY_PATTERN, UPPER_KEY
from labeltwin.domain.values import ValueRef
from labeltwin.rules.dsl import Predicate, Tri

UNVERIFIED_CLAUSE = "VERIFY_AT_RULE_REVIEW"
RULE_ID_PATTERN = r"^[A-Z][A-Z0-9]*(-[A-Z0-9]+)+$"
FactKey = Annotated[str, Field(pattern=FACT_KEY_PATTERN)]
ElementType = Literal["text", "phrase", "symbol", "machine_readable_and_hri"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class Basis(StrEnum):
    REGULATION = "regulation"
    GUIDANCE = "guidance"
    STANDARD = "standard"
    DEMO = "demo"


class RuleSource(_Strict):
    document_id: str
    authority: str
    citation: str = Field(description="Claimed location; a claim until verified_at/verified_by")
    url: str
    basis: Basis
    exact_clause: str = UNVERIFIED_CLAUSE
    verified_at: date | None = None
    verified_by: str | None = None
    evidence_ref: str | None = Field(
        None, description="Saved official excerpt, e.g. data/sources/ecfr-21-801.json#801.109"
    )
    verification_notes: str | None = None
    licensed_text_included: bool = False

    @property
    def is_verified(self) -> bool:
        return (
            self.verified_at is not None
            and bool(self.verified_by)
            and self.exact_clause.strip() not in ("", UNVERIFIED_CLAUSE)
        )


class ObligationTemplate(_Strict):
    element_key: Annotated[str, Field(pattern=UPPER_KEY)]
    element_type: ElementType
    required_from_fact: FactKey | None = None
    required_phrase: Annotated[str, Field(pattern=UPPER_KEY)] | None = None
    required_symbol: Annotated[str, Field(pattern=UPPER_KEY)] | None = None
    constraint: str | None = None
    severity: Severity
    judgment_required: bool = False

    @model_validator(mode="after")
    def _one_value_source(self) -> "ObligationTemplate":
        sources = [self.required_from_fact, self.required_phrase, self.required_symbol]
        if sum(s is not None for s in sources) != 1:
            raise ValueError(
                f"{self.element_key}: exactly one of required_from_fact / required_phrase / "
                "required_symbol"
            )
        return self

    @property
    def value_ref(self) -> ValueRef:
        return ValueRef(
            fact=self.required_from_fact, phrase=self.required_phrase, symbol=self.required_symbol
        )


class Exemption(_Strict):
    """A rule-backed exception (FR-14). When it holds (or might hold), the obligations stay but
    become JUDGMENT_REQUIRED for `reviewer_role`, who must record a justification."""

    id: Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{2,63}$")]
    when: Predicate
    reason: str
    reviewer_role: Role = Role.RA


class Outcome(StrEnum):
    REQUIRED = "REQUIRED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"
    JUDGMENT_REQUIRED = "JUDGMENT_REQUIRED"


class FixtureContext(_Strict):
    market: Jurisdiction
    pack_level: PackLevel
    language: Annotated[str, Field(pattern=r"^[a-z]{2}$")] = "en"
    sku: str = "FIXTURE-SKU"


class RuleFixture(_Strict):
    name: str
    facts: dict[FactKey, Any]
    context: FixtureContext
    expected: Outcome

    @property
    def fixture_hash(self) -> str:
        return content_hash(self.model_dump(mode="json"))


class Review(_Strict):
    approved_by: str | None = None
    approved_at: date | None = None
    activated: bool = False
    # ADR-015: AI review is allowed only as an explicitly marked provisional step.
    reviewer_kind: ReviewerKind = "human"
    notes: str | None = None

    @model_validator(mode="after")
    def _ai_is_never_recorded_as_human(self) -> "Review":
        if (
            self.reviewer_kind == "human"
            and self.approved_by
            and "claude" in self.approved_by.lower()
        ):
            raise ValueError("an AI approval must use reviewer_kind: ai_provisional (ADR-015)")
        return self


class Justification(_Strict):
    rule_id: str
    rule_version: str
    rule_content_hash: str
    citation: str
    citation_verified: bool
    source_document_id: str
    fact_keys: list[str]
    exemption_ids: list[str]


class ObligationInstance(_Strict):
    element_key: str
    element_type: ElementType
    required_value: Any
    value_source: str
    constraint: str | None
    severity: Severity
    judgment_required: bool
    value_unknown: bool
    justification: Justification


class RuleOutcome(_Strict):
    rule_key: str
    outcome: Outcome
    applicability: Tri
    triggered_exemptions: list[str]
    obligations: list[ObligationInstance]


class Rule(_Strict):
    id: Annotated[str, Field(pattern=RULE_ID_PATTERN)]
    version: Annotated[str, Field(pattern=r"^\d+\.\d+$")]
    title: str
    jurisdiction: Jurisdiction
    effective_from: date
    effective_to: date | None = None
    demo_only: bool = True
    judgment_required: bool = False
    source: RuleSource
    applicability: Predicate
    obligations: Annotated[list[ObligationTemplate], Field(min_length=1)]
    exemptions: list[Exemption] = []
    fixtures: Annotated[list[RuleFixture], Field(min_length=2)]
    review: Review = Review()
    notes: str | None = None

    @model_validator(mode="after")
    def _checks(self) -> "Rule":
        outcomes = {f.expected for f in self.fixtures}
        if Outcome.REQUIRED not in outcomes or not (
            outcomes & {Outcome.NOT_APPLICABLE, Outcome.JUDGMENT_REQUIRED}
        ):
            raise ValueError(
                f"{self.id}: fixtures must be contrastive: at least one REQUIRED case and one "
                "NOT_APPLICABLE or JUDGMENT_REQUIRED (exemption) case (FR-12)"
            )
        for f in self.fixtures:
            if f.context.market != self.jurisdiction:
                raise ValueError(f"{self.id}: fixture {f.name!r} is for another market")
        if len({f.name for f in self.fixtures}) != len(self.fixtures):
            raise ValueError(f"{self.id}: duplicate fixture name")
        keys = [o.element_key for o in self.obligations]
        if len(keys) != len(set(keys)):
            raise ValueError(f"{self.id}: duplicate element_key in obligations")
        if len({e.id for e in self.exemptions}) != len(self.exemptions):
            raise ValueError(f"{self.id}: duplicate exemption id")
        if self.effective_to and self.effective_to <= self.effective_from:
            raise ValueError(f"{self.id}: effective_to must be after effective_from")
        if self.review.approved_by and not self.source.is_verified:
            raise ValueError(
                f"{self.id}: cannot be approved while the citation is unverified "
                "(fill source.exact_clause, verified_at and verified_by first)"
            )
        if self.review.approved_by and not self.review.approved_at:
            raise ValueError(f"{self.id}: approval needs approved_at")
        if self.review.activated and not self.review.approved_by:
            raise ValueError(f"{self.id}: cannot be activated without an approval")
        return self

    @property
    def key(self) -> str:
        return f"{self.id}@{self.version}"

    @property
    def provisional(self) -> bool:
        """True while the approval is AI-provisional and awaits human sign-off (backlog H-1)."""
        return bool(self.review.approved_by) and self.review.reviewer_kind == "ai_provisional"

    @property
    def content_hash(self) -> str:
        """Hash of the rule's meaning. Review metadata is excluded: approving a rule must not
        change what it means."""
        return content_hash(self.model_dump(mode="json", by_alias=True, exclude={"review"}))

    @property
    def severity(self) -> Severity:
        order = [Severity.BLOCKING, Severity.REVIEW, Severity.INFO]
        return min((o.severity for o in self.obligations), key=order.index)

    def facts_used(self) -> set[str]:
        used = self.applicability.facts_used()
        for e in self.exemptions:
            used |= e.when.facts_used()
        return used | {o.required_from_fact for o in self.obligations if o.required_from_fact}

    def in_effect(self, on: date) -> bool:
        return self.effective_from <= on and (self.effective_to is None or on < self.effective_to)

    def evaluate(self, facts: Mapping[str, Any], ctx: Mapping[str, Any]) -> RuleOutcome:
        """Interpret this rule for one context.

        Jurisdiction and effective-date filtering is the compiler's job.
        """
        tri = self.applicability.evaluate(facts, ctx)
        if tri != Tri.TRUE:
            outcome = Outcome.NOT_APPLICABLE if tri == Tri.FALSE else Outcome.UNKNOWN
            return RuleOutcome(
                rule_key=self.key,
                outcome=outcome,
                applicability=tri,
                triggered_exemptions=[],
                obligations=[],
            )
        # An exemption that holds OR might hold (UNKNOWN) routes to a human: fail closed.
        triggered = [e.id for e in self.exemptions if e.when.evaluate(facts, ctx) != Tri.FALSE]
        judgment = self.judgment_required or bool(triggered)
        language = str(ctx.get("language") or "")
        obligations = [
            self._instantiate(t, facts, language, judgment, triggered) for t in self.obligations
        ]
        return RuleOutcome(
            rule_key=self.key,
            outcome=Outcome.JUDGMENT_REQUIRED if judgment else Outcome.REQUIRED,
            applicability=tri,
            triggered_exemptions=triggered,
            obligations=obligations,
        )

    def _instantiate(
        self,
        t: ObligationTemplate,
        facts: Mapping[str, Any],
        language: str,
        judgment: bool,
        exemptions: list[str],
    ) -> ObligationInstance:
        ref = t.value_ref
        value = ref.resolve(facts, language)
        source = (
            f"fact:{ref.fact}"
            if ref.fact
            else f"phrase:{ref.phrase}"
            if ref.phrase
            else f"symbol:{ref.symbol}"
        )
        return ObligationInstance(
            element_key=t.element_key,
            element_type=t.element_type,
            required_value=value,
            value_source=source,
            constraint=t.constraint,
            severity=t.severity,
            judgment_required=t.judgment_required or judgment,
            value_unknown=value is None,
            justification=Justification(
                rule_id=self.id,
                rule_version=self.version,
                rule_content_hash=self.content_hash,
                citation=self.source.citation,
                citation_verified=self.source.is_verified,
                source_document_id=self.source.document_id,
                fact_keys=sorted(self.facts_used()),
                exemption_ids=exemptions,
            ),
        )


def run_fixtures(rule: Rule) -> list[tuple[RuleFixture, Outcome]]:
    """(fixture, actual outcome) for every fixture. A fixture passes when actual == expected."""
    return [
        (f, rule.evaluate(f.facts, f.context.model_dump(mode="json")).outcome)
        for f in rule.fixtures
    ]


def lifecycle_status(rule: Rule, fixtures_pass: bool) -> RuleStatus:
    """Machines may only reach FIXTURE_TESTED. Anything beyond needs a human approval recorded in
    the rule's review block, which the schema only accepts with a verified citation (FR-13)."""
    if not fixtures_pass:
        return RuleStatus.SCHEMA_VALIDATED
    if rule.review.activated:
        return RuleStatus.ACTIVE_FOR_DEMO
    if rule.review.approved_by:
        return RuleStatus.APPROVED_FOR_DEMO
    return RuleStatus.FIXTURE_TESTED
