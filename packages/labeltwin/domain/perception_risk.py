"""Versioned scope and evidence for directional confusion on an allocated shelf."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, FiniteFloat, field_validator, model_validator

from labeltwin.domain.perception import Artwork, Digest, Identifier, Probability, Record, RiskPolicy


class PairPolicy(RiskPolicy):
    family_hash: Digest
    target_sku: Identifier
    alternative_sku: Identifier
    max_support_distance: Annotated[FiniteFloat, Field(gt=0)]
    basis: Identifier

    @model_validator(mode="after")
    def scope(self) -> Self:
        if self.target_sku == self.alternative_sku or self.approval_record_hash is not None:
            raise ValueError("specify distinct SKUs and obtain approval through the ledger")
        return self


class ShelfChange(BaseModel):
    proposal_id: Identifier
    before_artwork: dict[str, Digest]
    before_mean: Probability | None
    paired_increase_lower: Annotated[FiniteFloat, Field(ge=-1, le=1)] | None


class PairForecast(Record):
    change: ShelfChange | None = None

    def digest(self) -> str:
        from labeltwin.domain.hashing import content_hash

        return content_hash(
            self.model_dump(mode="json", exclude={"change"} if self.change is None else set())
        )

    family_hash: Digest
    pair: tuple[Artwork, Artwork]
    shelf: Annotated[tuple[Artwork, ...], Field(min_length=6, max_length=6)]
    participant: Identifier
    trial: Identifier
    condition: Identifier
    lighting: Identifier
    origin: Literal["simulation", "human"]
    model_hash: Digest | None
    q05: Probability | None
    q95: Probability | None
    mean: Probability | None
    support_distance: Annotated[FiniteFloat, Field(ge=0)] | None
    constraint_conflicts: tuple[Identifier, ...] = ()

    @field_validator("pair", "shelf", "constraint_conflicts", mode="before")
    @classmethod
    def json_array(cls, value: object) -> object:
        return tuple(value) if isinstance(value, list) else value

    @model_validator(mode="after")
    def valid(self) -> Self:
        if (
            self.pair[0].sku == self.pair[1].sku
            or len({a.sku for a in self.shelf}) != 6
            or any(a not in self.shelf for a in self.pair)
        ):
            raise ValueError("directional pair must belong to a six-SKU shelf")
        if self.change:
            previous = self.change.before_artwork
            existing = all(a.sku in previous for a in self.pair)
            if (
                len(previous) != 5
                or not set(previous).issubset({a.sku for a in self.shelf})
                or existing != (self.change.before_mean is not None)
                or existing != (self.change.paired_increase_lower is not None)
            ):
                raise ValueError("before/after comparison differs from shelf membership")
        if self.q05 is not None and self.q95 is not None and self.q05 > self.q95:
            raise ValueError("reversed posterior quantiles")
        return self


def assess(
    f: PairForecast, p: PairPolicy, policy_approval: str | None, model_approval: str | None
) -> dict[str, object]:
    reasons = []
    if (p.family_hash, p.target_sku, p.alternative_sku) != (
        f.family_hash,
        f.pair[0].sku,
        f.pair[1].sku,
    ):
        reasons.append("POLICY_SCOPE_MISMATCH")
    if not policy_approval:
        reasons.append("POLICY_UNAPPROVED")
    if not model_approval or f.model_hash is None:
        reasons.append("MODEL_USE_UNAPPROVED")
    if f.support_distance is None:
        reasons.append("SUPPORT_UNKNOWN")
    elif f.support_distance > p.max_support_distance:
        reasons.append("OUT_OF_DISTRIBUTION")
    if f.constraint_conflicts:
        reasons.append("CONSTRAINT_CONFLICT")
    scale = p.severity * p.co_exposure
    low = None if f.q05 is None else f.q05 * scale
    upper = None if f.q95 is None else f.q95 * scale
    if low is None or upper is None or f.mean is None:
        reasons.append("FORECAST_UNAVAILABLE")
    verdict = "ABSTAIN"
    if not reasons and upper is not None and low is not None:
        if (
            f.change is not None
            and f.change.paired_increase_lower is not None
            and f.change.paired_increase_lower * scale > p.delta
        ):
            verdict = "REVIEW"
            reasons.append("PAIRED_RISK_INCREASE")
        elif upper <= p.tau:
            verdict = "ACCEPT"
            reasons.append("UPPER_WITHIN_THRESHOLD")
        else:
            verdict = "REVIEW"
            reasons.append("ABOVE_THRESHOLD" if low > p.tau else "INTERVAL_CROSSES_THRESHOLD")
    return dict(
        **(
            {
                "before_risk_mean": f.change.before_mean * scale
                if f.change.before_mean is not None
                else None,
                "paired_risk_increase_lower": f.change.paired_increase_lower * scale
                if f.change.paired_increase_lower is not None
                else None,
                "both_artworks_unchanged": all(
                    f.change.before_artwork.get(a.sku) == a.pdf_hash for a in f.pair
                ),
            }
            if f.change
            else {}
        ),
        verdict=verdict,
        reasons=reasons,
        mean=None if f.mean is None else f.mean * scale,
        q05=low,
        q95=upper,
        policy_hash=p.digest(),
        forecast_hash=f.digest(),
        model_hash=f.model_hash,
        model_approval=model_approval,
        policy_approval=policy_approval,
        origin=f.origin,
    )
