"""Rule-based release risk ranking (FR-49, ADR-033; case study approach #8 "predictive quality").

A transparent points score per label variant over signals anyone can see (open obligations,
unknowns, unapproved wording, rule and source changes, look-alike siblings, verifier findings).
Each signal adds `points` per item up to a `cap`; the total is banded LOW / MEDIUM / HIGH. The
weights live in data/risk/release_risk_policy.yaml, written by Claude and AI-provisional.

It is NOT machine learning and NOT a probability: there is no record of which labels later
failed, so nothing is fitted or calibrated. It orders the work list before release; it never
blocks, approves or releases anything (the release gate does not read it).
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from labeltwin.rules.loader import DATA_DIR, load_yaml

POLICY_FILE = DATA_DIR / "risk" / "release_risk_policy.yaml"
SIGNALS = (
    "UNMET_OBLIGATION",
    "VALUE_DRIFT",
    "UNKNOWN_OR_CONFLICT",
    "AUTHORING_ISSUE",
    "VERIFIER_BLOCKING",
    "SOURCE_CHANGED_RULE",
    "JUDGMENT_REQUIRED",
    "UNAPPROVED_PHRASE",
    "RECENT_RULE_CHANGE",
    "JUSTIFICATION_DRIFT",
    "LOOK_ALIKE_SIBLING",
    "VERIFIER_REVIEW",
    "ORPHAN_ELEMENT",
)
Band = Literal["LOW", "MEDIUM", "HIGH"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SignalWeight(_Strict):
    points: Annotated[int, Field(ge=0)]
    cap: Annotated[int, Field(ge=0)]
    label: str

    @model_validator(mode="after")
    def _cap(self) -> Self:
        if self.cap < self.points:
            raise ValueError("cap must be at least one item's points")
        return self


class Bands(_Strict):
    high: Annotated[int, Field(gt=0)]
    medium: Annotated[int, Field(gt=0)]

    @model_validator(mode="after")
    def _order(self) -> Self:
        if self.medium >= self.high:
            raise ValueError("bands.medium must be below bands.high")
        return self


class RiskPolicy(_Strict):
    provenance: str
    reviewer_kind: str
    written_by: str
    version: str
    recent_rule_days: Annotated[int, Field(gt=0)]
    bands: Bands
    signals: dict[str, SignalWeight]

    @model_validator(mode="after")
    def _covers_every_signal(self) -> Self:
        missing, extra = set(SIGNALS) - set(self.signals), set(self.signals) - set(SIGNALS)
        if missing or extra:
            raise ValueError(
                f"policy signals must be exactly {list(SIGNALS)}: "
                f"missing {sorted(missing)}, unknown {sorted(extra)}"
            )
        return self

    def band(self, score: int) -> Band:
        if score >= self.bands.high:
            return "HIGH"
        return "MEDIUM" if score >= self.bands.medium else "LOW"

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def load_policy(path: Path = POLICY_FILE) -> RiskPolicy:
    return RiskPolicy.model_validate(load_yaml(path))


@dataclass(frozen=True)
class VariantSignals:
    """What was observed for one variant: signal code -> one human-readable item per occurrence."""

    variant_id: str
    items: Mapping[str, Sequence[str]]


@dataclass(frozen=True)
class SignalScore:
    code: str
    label: str
    count: int
    points: int
    capped: bool
    items: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "label": self.label,
            "count": self.count,
            "points": self.points,
            "capped": self.capped,
            "items": list(self.items),
        }


@dataclass(frozen=True)
class VariantRisk:
    variant_id: str
    score: int
    band: Band
    signals: tuple[SignalScore, ...]  # only signals that were seen, highest points first
    rank: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "variant_id": self.variant_id,
            "rank": self.rank,
            "score": self.score,
            "band": self.band,
            "signals": [s.as_dict() for s in self.signals],
        }


def score_variant(observed: VariantSignals, policy: RiskPolicy) -> VariantRisk:
    scores = []
    for code, items in observed.items.items():
        if code not in policy.signals:
            raise ValueError(f"unknown signal {code!r}")
        if not items:
            continue
        w = policy.signals[code]
        raw = len(items) * w.points
        scores.append(
            SignalScore(code, w.label, len(items), min(raw, w.cap), raw > w.cap, tuple(items))
        )
    order = {code: i for i, code in enumerate(SIGNALS)}
    scores.sort(key=lambda s: (-s.points, order[s.code]))
    total = sum(s.points for s in scores)
    return VariantRisk(observed.variant_id, total, policy.band(total), tuple(scores))


def rank(observed: Iterable[VariantSignals], policy: RiskPolicy) -> list[VariantRisk]:
    """Highest score first; ties by variant id, so the order is deterministic."""
    risks = sorted(
        (score_variant(o, policy) for o in observed), key=lambda r: (-r.score, r.variant_id)
    )
    return [replace(r, rank=i) for i, r in enumerate(risks, start=1)]


def look_alikes(
    facts_by_sku: Mapping[str, Mapping[str, Any]], ignore: Collection[str]
) -> dict[str, tuple[tuple[str, str], ...]]:
    """sku -> ((sibling, the one fact that differs), ...): siblings of the same family whose facts
    differ in exactly one fact, identifiers in `ignore` aside. A fact missing on one side counts
    as a difference."""
    missing = object()
    out: dict[str, tuple[tuple[str, str], ...]] = {}
    for sku, facts in sorted(facts_by_sku.items()):
        found = []
        for other, other_facts in sorted(facts_by_sku.items()):
            if other == sku:
                continue
            keys = (set(facts) | set(other_facts)) - set(ignore)
            diff = [k for k in sorted(keys) if facts.get(k, missing) != other_facts.get(k, missing)]
            if len(diff) == 1:
                found.append((other, diff[0]))
        out[sku] = tuple(found)
    return out
