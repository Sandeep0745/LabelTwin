"""CandidateObligation: the ONLY shape a model output may take (PROJECT.md §3.8 step [2]).

Strict Pydantic model: unknown fields, a wrong approval state or a missing "not calibrated" flag
are validation errors, and a validation error is a rejection (never "repair and activate").
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from labeltwin.domain.keys import FACT_KEY_PATTERN, UPPER_KEY

Action = Literal["ADD", "REMOVE", "MODIFY", "NO_CHANGE", "UNKNOWN"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Span(_Strict):
    document_id: str = Field(max_length=80)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quoted_text: str = Field(min_length=1, max_length=2000)


class FixtureContext(_Strict):
    market: Literal["US", "EU"]
    pack_level: Literal["unit", "shelf"]
    language: str | None = None


class FixtureProposal(_Strict):
    scenario: Literal["positive", "negative"]
    facts: dict[str, Any] = {}
    context: FixtureContext
    expected: Literal["REQUIRED", "NOT_APPLICABLE"]


class CandidateObligation(_Strict):
    schema_version: Literal["aodcl-candidate-1"]
    candidate_id: str = Field(pattern=r"^cand-[a-z0-9-]{1,40}$")
    source_snapshot_sha256: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    retrieved_spans: list[Span] = Field(max_length=10)
    action: Action
    element_key: str | None = Field(None, pattern=UPPER_KEY)
    element_type: Literal["phrase", "symbol", "text"] | None = None
    applicability_dsl: dict[str, Any] | None = None
    required_fact_keys: list[Annotated[str, Field(pattern=FACT_KEY_PATTERN)]] = Field(
        [], max_length=10
    )
    fixture_proposals: list[FixtureProposal] = Field([], max_length=10)
    rationale: str = Field(max_length=2000)
    uncertainties: list[str] = Field([], max_length=10)
    abstain: bool
    abstain_reason: str | None = None
    confidence_is_not_calibrated: Literal[True]
    approval_state: Literal["UNAPPROVED"]  # a model can never emit an approval
