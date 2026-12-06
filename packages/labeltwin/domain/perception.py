"""Version 1 interchange records for VariantSafe perception studies and design decisions."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from labeltwin.domain.hashing import content_hash

Digest = Annotated[str, Field(pattern=r"^sha256:[0-9a-f]{64}$")]
Identifier = Annotated[str, Field(min_length=1, pattern=r"^\S(?:.*\S)?$")]
Probability = Annotated[FiniteFloat, Field(ge=0, le=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)
    schema_version: Literal["1"]

    def digest(self) -> str:
        return content_hash(self.model_dump(mode="json"))


class Artwork(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    sku: Identifier
    variant_id: Identifier
    pdf_hash: Digest


class Family(Record):
    family_id: Identifier
    release_hash: Digest
    artwork: Annotated[tuple[Artwork, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_variants(self) -> Self:
        if len({a.variant_id for a in self.artwork}) != len(self.artwork):
            raise ValueError("duplicate family variant")
        return self


class Features(Record):
    family_hash: Digest
    artwork: Artwork
    extractor_version: Identifier
    values: Annotated[dict[Identifier, FiniteFloat], Field(min_length=1)]


class Observation(Record):
    run_id: Identifier
    trial_id: Identifier
    participant_id: Identifier
    origin: Literal["simulation", "human"]
    phase: Literal["pilot", "training", "confirmation", "practice"]
    family_hash: Digest
    condition: Literal["original", "designer", "variantsafe"]
    lighting: Identifier
    distance_cm: Annotated[int, Field(gt=0)] | None = None
    stimulus_hashes: list[Digest] | None = None
    trial_role: Literal["scored", "practice", "catch", "filler"] | None = None
    practice_block: int | None = None
    task: Literal["pick", "verify"]
    presented: Annotated[tuple[Artwork, ...], Field(min_length=1)]
    target_sku: Identifier
    outcome: Literal["answered", "timeout", "incomplete"]
    selected_index: Annotated[int, Field(ge=0)] | None = None
    match_response: bool | None = None
    elapsed_ms: Annotated[int, Field(ge=0)] | None = None

    @model_validator(mode="after")
    def consistent_response(self) -> Self:
        if self.task == "pick" and sum(a.sku == self.target_sku for a in self.presented) != 1:
            raise ValueError("pick array must contain the target exactly once")
        if self.task == "verify" and len(self.presented) != 1:
            raise ValueError("verify trials present one artwork")
        if self.selected_index is not None and self.selected_index >= len(self.presented):
            raise ValueError("selection outside presented array")
        answered = self.outcome == "answered"
        if (self.selected_index is not None) != (answered and self.task == "pick"):
            raise ValueError("selection inconsistent with task or outcome")
        if (self.match_response is not None) != (answered and self.task == "verify"):
            raise ValueError("match response inconsistent with task or outcome")
        if answered and self.elapsed_ms is None:
            raise ValueError("answered trial requires elapsed time")
        return self


class DatasetSplit(Record):
    observations_hash: Digest
    training_families: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    held_out_families: Annotated[tuple[Identifier, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def disjoint_families(self) -> Self:
        families = self.training_families + self.held_out_families
        if len(set(families)) != len(families):
            raise ValueError("family repeated within or across splits")
        return self


class ModelArtifact(Record):
    model_version: Identifier
    extractor_version: Identifier
    dataset_split_hash: Digest
    training_features_hash: Digest
    parameters_hash: Digest


class RiskPolicy(Record):
    policy_version: Identifier
    severity: Annotated[int, Field(ge=1, le=5)]
    co_exposure: Probability
    tau: Annotated[FiniteFloat, Field(ge=0, le=5)]
    delta: Annotated[FiniteFloat, Field(ge=0, le=5)]
    approval_record_hash: Digest | None = None


class Decision(Record):
    family_hash: Digest
    pair: tuple[Artwork, Artwork]
    model_hash: Digest | None
    policy_hash: Digest
    verdict: Literal["ACCEPT", "REVIEW", "ABSTAIN"]
    reasons: Annotated[tuple[Identifier, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def consistent_pair(self) -> Self:
        if self.pair[0].variant_id == self.pair[1].variant_id:
            raise ValueError("decision requires two distinct variants")
        if self.verdict == "ACCEPT" and self.model_hash is None:
            raise ValueError("acceptance requires a model reference")
        return self
