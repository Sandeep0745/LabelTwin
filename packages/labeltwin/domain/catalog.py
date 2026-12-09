"""Schemas for the synthetic product family, observations, markets, phrases, symbols, sources,
label templates and baseline label states. Everything under data/ is validated here before it can
reach the database (FR-01, FR-02, FR-04, FR-15; ADR-009, ADR-012)."""

import string
from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator, model_validator

from labeltwin.domain.enums import (
    FactResolution,
    Jurisdiction,
    PackLevel,
    Provenance,
    ReviewerKind,
    SourceSystem,
)
from labeltwin.domain.gs1 import is_valid_gtin14
from labeltwin.domain.keys import FACT_KEY_PATTERN, UPPER_KEY
from labeltwin.domain.values import ValueRef

FactKey = Annotated[str, Field(pattern=FACT_KEY_PATTERN)]
UpperKey = Annotated[str, Field(pattern=UPPER_KEY)]
LangCode = Annotated[str, Field(pattern=r"^[a-z]{2}$")]
FactType = Literal["bool", "str", "int"]

# Facts every context gets from its pack level rather than from the product snapshot.
PACK_FACTS = frozenset({"approved_gtin", "units_per_pack"})
# ADR-026: the label header is the family's approved product description. A family that does not
# set label_header gets the catheter header used since Phase 3 (so CVC-7020 artwork is unchanged).
DEFAULT_HEADER = (
    "{device_name} · {french_size} Fr · {length_cm} cm · {lumen_count}-lumen · REF {catalog_no}"
)
HEADER_EXTRA_FIELDS = frozenset({"catalog_no"})


def header_fields(template: str) -> list[str]:
    return [f for _, f, _, _ in string.Formatter().parse(template) if f]


GS1_EXAMPLE_PREFIX = "0614141"  # I-9: synthetic GTINs must use GS1's example company prefix
_PY_TYPES: dict[str, type] = {"bool": bool, "str": str, "int": int}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FactSpec(_Strict):
    type: FactType
    description: str
    unit: str | None = None
    allowed: list[Any] | None = None
    gudid_field: str | None = Field(None, description="openFDA/GUDID field it is patterned on")

    def check(self, key: str, value: Any) -> None:
        if value is None:
            return  # explicit null = UNKNOWN; the DSL treats it as UNKNOWN (FR-05)
        if type(value) is not _PY_TYPES[self.type]:
            raise ValueError(f"fact {key!r} must be {self.type}, got {value!r}")
        if self.allowed is not None and value not in self.allowed:
            raise ValueError(f"fact {key!r}={value!r} not in allowed values {self.allowed}")


class PackLevelSpec(_Strict):
    level: PackLevel
    units_per_pack: Annotated[int, Field(ge=1)]
    gtin: str

    @field_validator("gtin")
    @classmethod
    def _valid_gtin(cls, v: str) -> str:
        if not is_valid_gtin14(v):
            raise ValueError(f"invalid GTIN-14 check digit: {v}")
        if v[1:8] != GS1_EXAMPLE_PREFIX:
            raise ValueError(f"synthetic GTIN {v} must use GS1 example prefix {GS1_EXAMPLE_PREFIX}")
        return v


class SnapshotSpec(_Strict):
    revision: Annotated[str, Field(pattern=r"^[A-Z]$")]
    effective_at: datetime
    facts: dict[FactKey, Any] = {}


class SkuSpec(_Strict):
    variant_scope: list[str] | None = None
    prominent_headers: list[str] = []
    enlarged_header_scopes: list[str] = Field(
        default_factory=list, exclude_if=lambda value: not value
    )
    id: str
    catalog_no: str
    seed_gudid_ref: str | None = None
    pack_levels: Annotated[list[PackLevelSpec], Field(min_length=1)]
    snapshots: Annotated[list[SnapshotSpec], Field(min_length=1)]


class Observation(_Strict):
    """One source system's value for one field (simulated PLM/ERP/RIM adapters)."""

    sku: str
    revision: str
    field_key: FactKey
    source_system: SourceSystem
    value: Any
    source_ref: str


class MarketSpec(_Strict):
    jurisdiction: Jurisdiction
    languages: Annotated[list[LangCode], Field(min_length=1)]
    note: str | None = None


@dataclass(frozen=True)
class ResolvedFact:
    value: Any  # None when UNKNOWN or CONFLICT
    resolution: FactResolution
    origin: str  # "operator_facts" | "family_facts" | "sku_snapshot" | "observations"
    sources: tuple[tuple[str, Any], ...]  # (source_system, observed value)


class ProductFamily(_Strict):
    product_id: str
    family: str
    synthetic: Literal[True]
    description: str
    provenance: Provenance
    fact_vocabulary: dict[FactKey, FactSpec]
    family_facts: dict[FactKey, Any]
    # Economic-operator facts (MDR Art. 11, Annex I 23.2(d)): who places the device on a market,
    # not what the device is. Kept apart from fact_vocabulary so the device-attribute list frozen
    # in the recorded AI prompts and the independent-challenge kit stays unchanged (7 Dec).
    operator_vocabulary: dict[FactKey, FactSpec] = {}
    operator_facts: dict[FactKey, Any] = {}
    observations: list[Observation] = []
    skus: Annotated[list[SkuSpec], Field(min_length=1)]
    markets: Annotated[list[MarketSpec], Field(min_length=1)]
    label_header: str | None = (
        None  # ADR-026: e.g. "{device_name} · {length_cm} cm · REF {catalog_no}"
    )

    @property
    def header_template(self) -> str:
        return self.label_header or DEFAULT_HEADER

    @property
    def all_vocabulary(self) -> dict[str, FactSpec]:
        """Every fact a rule may read: device attributes plus economic-operator facts."""
        return {**self.fact_vocabulary, **self.operator_vocabulary}

    @model_validator(mode="after")
    def _consistency(self) -> "ProductFamily":
        vocab = self.fact_vocabulary
        if self.label_header is not None:
            try:
                fields = header_fields(self.label_header)
            except ValueError as exc:
                raise ValueError(f"label_header is not a valid template: {exc}") from exc
            unknown = sorted(set(fields) - set(vocab) - HEADER_EXTRA_FIELDS)
            if unknown or not fields:
                raise ValueError(
                    f"label_header must name known facts or catalog_no; unknown: {unknown}"
                )
        for key in PACK_FACTS:
            if key not in vocab:
                raise ValueError(f"fact vocabulary must define pack fact {key!r}")
        overlap = sorted(set(vocab) & set(self.operator_vocabulary))
        if overlap:
            raise ValueError(f"{overlap} defined as both device and operator facts")
        for key, value in self.operator_facts.items():
            if key not in self.operator_vocabulary:
                raise ValueError(f"unknown operator fact {key!r}")
            self.operator_vocabulary[key].check(key, value)
        ids = [s.id for s in self.skus]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate SKU id")
        gtins = [p.gtin for s in self.skus for p in s.pack_levels]
        if len(gtins) != len(set(gtins)):
            raise ValueError("GTINs must be unique across the family")
        jurisdictions = [m.jurisdiction for m in self.markets]
        if len(jurisdictions) != len(set(jurisdictions)):
            raise ValueError("duplicate market")
        revisions = {(s.id, r.revision) for s in self.skus for r in s.snapshots}
        for obs in self.observations:
            if (obs.sku, obs.revision) not in revisions:
                raise ValueError(f"observation for unknown snapshot {obs.sku}@{obs.revision}")
            if obs.field_key not in vocab:
                raise ValueError(f"observation of unknown fact {obs.field_key!r}")
            vocab[obs.field_key].check(obs.field_key, obs.value)
        for sku in self.skus:
            if len({p.level for p in sku.pack_levels}) != len(sku.pack_levels):
                raise ValueError(f"{sku.id}: duplicate pack level")
            if len({s.revision for s in sku.snapshots}) != len(sku.snapshots):
                raise ValueError(f"{sku.id}: duplicate snapshot revision")
            for snap in sku.snapshots:
                observed = {o.field_key for o in self._observations(sku.id, snap.revision)}
                declared = {**self.family_facts, **snap.facts}
                both = observed & set(declared)
                if both:
                    raise ValueError(
                        f"{sku.id}@{snap.revision}: {sorted(both)} declared directly AND observed; "
                        "use one or the other"
                    )
                for key, value in declared.items():
                    if key not in vocab:
                        raise ValueError(f"{sku.id}@{snap.revision}: unknown fact {key!r}")
                    if key in PACK_FACTS:
                        raise ValueError(f"{key!r} comes from the pack level, not the snapshot")
                    vocab[key].check(key, value)
        return self

    # Built on first use (phase 5, ADR-055): a scan per lookup made a family of N SKUs cost N^2.
    # The model is frozen, so an index can never go stale.
    _sku_index: dict[str, SkuSpec] | None = PrivateAttr(default=None)
    _obs_index: dict[tuple[str, str], list[Observation]] | None = PrivateAttr(default=None)

    def _observations(self, sku_id: str, revision: str) -> list[Observation]:
        if self._obs_index is None:
            index: dict[tuple[str, str], list[Observation]] = {}
            for o in self.observations:
                index.setdefault((o.sku, o.revision), []).append(o)
            self._obs_index = index
        return list(self._obs_index.get((sku_id, revision), []))

    def sku(self, sku_id: str) -> SkuSpec:
        if self._sku_index is None:
            self._sku_index = {}
            for s in self.skus:
                self._sku_index.setdefault(s.id, s)  # the first one, as the scan returned
        try:
            return self._sku_index[sku_id]
        except KeyError:
            raise StopIteration(sku_id) from None  # what next() raised before

    def snapshot(self, sku_id: str, revision: str) -> SnapshotSpec:
        return next(s for s in self.sku(sku_id).snapshots if s.revision == revision)

    def resolved_facts(self, sku_id: str, revision: str) -> dict[str, ResolvedFact]:
        """Normalize declared facts and multi-source observations (ADR-009).

        Disagreeing observations never pick a winner: the fact becomes CONFLICT with value None.
        """
        snap = self.snapshot(sku_id, revision)
        out: dict[str, ResolvedFact] = {}
        for key, value in self.operator_facts.items():
            out[key] = ResolvedFact(
                value, FactResolution.RESOLVED, "operator_facts", (("FIXTURE", value),)
            )
        for key, value in self.family_facts.items():
            out[key] = ResolvedFact(
                value, FactResolution.RESOLVED, "family_facts", (("FIXTURE", value),)
            )
        for key, value in snap.facts.items():
            out[key] = ResolvedFact(
                value, FactResolution.RESOLVED, "sku_snapshot", (("FIXTURE", value),)
            )
        grouped: dict[str, list[Observation]] = {}
        for obs in self._observations(sku_id, revision):
            grouped.setdefault(obs.field_key, []).append(obs)
        for key, group in sorted(grouped.items()):
            sources = tuple(sorted((o.source_system.value, o.value) for o in group))
            values = {repr(o.value) for o in group}
            if len(values) == 1:
                out[key] = ResolvedFact(
                    group[0].value, FactResolution.RESOLVED, "observations", sources
                )
            else:
                out[key] = ResolvedFact(None, FactResolution.CONFLICT, "observations", sources)
        return dict(sorted(out.items()))

    def fact_view(self, sku_id: str, revision: str, pack_level: PackLevel | str) -> dict[str, Any]:
        """Every fact rules may read for one (SKU, revision, pack level). CONFLICT -> None."""
        pack = next(p for p in self.sku(sku_id).pack_levels if p.level == pack_level)
        view = {k: f.value for k, f in self.resolved_facts(sku_id, revision).items()}
        view["approved_gtin"] = pack.gtin
        view["units_per_pack"] = pack.units_per_pack
        return view

    def variant_contexts(self) -> list[dict[str, str]]:
        """Every (sku, pack_level, market, language) combination in scope. Computed, never
        hard-coded (PROJECT.md §2.3)."""
        return [
            {
                "sku": s.id,
                "pack_level": p.level.value,
                "market": m.jurisdiction.value,
                "language": lang,
            }
            for s in self.skus
            for p in s.pack_levels
            for m in self.markets
            for lang in m.languages
            if s.variant_scope is None
            or f"{p.level.value}:{m.jurisdiction.value}-{lang}" in s.variant_scope
        ]


PhraseStatus = Literal["DRAFT_PENDING_REVIEW", "APPROVED_FOR_DEMO"]


class PhraseText(_Strict):
    text: str
    status: PhraseStatus
    reviewed_by: str | None = None
    reviewed_at: date | None = None
    reviewer_kind: ReviewerKind = "human"
    notes: str | None = None

    @model_validator(mode="after")
    def _approval_needs_reviewer(self) -> "PhraseText":
        if self.status == "APPROVED_FOR_DEMO" and not self.reviewed_by:
            raise ValueError("APPROVED_FOR_DEMO phrase needs reviewed_by")
        if (
            self.reviewer_kind == "human"
            and self.reviewed_by
            and "claude" in self.reviewed_by.lower()
        ):
            raise ValueError("an AI approval must use reviewer_kind: ai_provisional (ADR-015)")
        return self


class Phrase(_Strict):
    key: UpperKey
    purpose: str
    translations: dict[LangCode, PhraseText]


class SymbolRef(_Strict):
    key: UpperKey
    meaning: str
    standard_ref: str
    reference_verified: bool = False
    asset_license: str
    schematic_placeholder: bool


class PhraseLibrary(_Strict):
    provenance: Provenance
    phrases: list[Phrase]
    symbols: list[SymbolRef]

    @model_validator(mode="after")
    def _unique(self) -> "PhraseLibrary":
        for name, keys in (
            ("phrase", [p.key for p in self.phrases]),
            ("symbol", [s.key for s in self.symbols]),
        ):
            if len(keys) != len(set(keys)):
                raise ValueError(f"duplicate {name} key")
        return self

    def phrase(self, key: str) -> Phrase | None:
        return next((p for p in self.phrases if p.key == key), None)

    def symbol(self, key: str) -> SymbolRef | None:
        return next((s for s in self.symbols if s.key == key), None)


class SourceDocumentSpec(_Strict):
    id: str
    source_type: str
    title: str
    public_url: str | None = None
    license: str
    provenance: Provenance
    local_snapshot: str | None = Field(None, description="Repo path of a hashed local copy")
    note: str | None = None


class SourceRegister(_Strict):
    sources: list[SourceDocumentSpec]

    def get(self, source_id: str) -> SourceDocumentSpec | None:
        return next((s for s in self.sources if s.id == source_id), None)


class LabelTemplate(_Strict):
    """Pack-level label geometry (M-3). Values are ILLUSTRATIVE, not regulatory."""

    key: str
    pack_level: PackLevel
    width_mm: Annotated[float, Field(gt=0)]
    height_mm: Annotated[float, Field(gt=0)]
    margin_mm: Annotated[float, Field(ge=0)]
    min_font_pt: Annotated[float, Field(gt=0)]
    max_font_pt: Annotated[float, Field(gt=0)]
    slot_order: list[UpperKey]

    @model_validator(mode="after")
    def _fonts(self) -> "LabelTemplate":
        if self.min_font_pt > self.max_font_pt:
            raise ValueError(f"{self.key}: min_font_pt > max_font_pt")
        return self


class BaselineElement(_Strict):
    key: UpperKey
    element_type: Literal["text", "phrase", "symbol", "machine_readable_and_hri"]
    value: ValueRef
    linked_facts: list[
        FactKey
    ] = []  # recorded attribute links; only the where-used baseline uses them
    justified_by: list[str] = []  # rule keys recorded on the old label, e.g. "US-RX-ONLY@1.0"


class BaselineLabelSet(_Strict):
    id: str
    market: Jurisdiction
    pack_levels: Annotated[list[PackLevel], Field(min_length=1)]
    languages: Annotated[list[LangCode], Field(min_length=1)]
    elements: list[BaselineElement]

    @model_validator(mode="after")
    def _unique_keys(self) -> "BaselineLabelSet":
        keys = [e.key for e in self.elements]
        if len(keys) != len(set(keys)):
            raise ValueError(f"{self.id}: duplicate element key")
        return self


class BaselineLabels(_Strict):
    """Hand-authored approved label states (ADR-012). Never generated from compiler output."""

    revision: str
    provenance: Provenance
    note: str
    label_sets: list[BaselineLabelSet]

    def set_for(self, market: str, pack_level: str, language: str) -> list[BaselineLabelSet]:
        return [
            s
            for s in self.label_sets
            if s.market.value == market
            and pack_level in {p.value for p in s.pack_levels}
            and language in s.languages
        ]
