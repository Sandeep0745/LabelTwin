"""Read-only catalog, rule and source endpoints (Phase 1; PROJECT.md §6.1).

Writes (seed, commit, approvals) arrive with authentication in Phase 4; seeding is CLI-only now.
"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from labeltwin.domain.enums import Jurisdiction, RuleStatus
from labeltwin.rules.loader import DatasetError, load_proposed_rule, proposed_rule_files
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.routes.errors import not_found

router = APIRouter(prefix="/api/v1", tags=["catalog"])
DbSession = Annotated[Session, Depends(get_session)]


class ProductSummary(BaseModel):
    id: str
    family: str
    synthetic: bool
    sku_count: int


class PackLevelOut(BaseModel):
    level: str
    units_per_pack: int
    approved_gtin: str


class SnapshotSummary(BaseModel):
    id: str
    revision: str
    effective_at: datetime
    snapshot_hash: str


class SkuOut(BaseModel):
    id: str
    catalog_no: str
    seed_gudid_ref: str | None
    pack_levels: list[PackLevelOut]
    snapshots: list[SnapshotSummary]


class ProductDetail(ProductSummary):
    skus: list[SkuOut]
    markets: list[str]
    variant_count: int


class ObservationOut(BaseModel):
    source_system: str
    value: Any
    source_ref: str | None


class FactOut(BaseModel):
    key: str
    value: Any
    unit: str | None
    resolution: str
    provenance: str
    source_ref: str | None
    observations: list[ObservationOut]


class SnapshotDetail(SnapshotSummary):
    sku_id: str
    facts: list[FactOut]


class RuleOut(BaseModel):
    id: str
    rule_key: str
    version: str
    title: str
    jurisdiction: str
    status: str
    severity: str
    demo_only: bool
    source_basis: str
    citation: str
    exact_clause: str
    citation_verified: bool
    approved_by: str | None
    review_kind: str
    provisional: bool
    evidence_ref: str | None
    verification_notes: str | None
    source_document_id: str
    effective_from: datetime
    effective_to: datetime | None
    applicability: Any
    obligations: Any
    exemptions: Any
    content_hash: str
    fixture_count: int


class SourceOut(BaseModel):
    id: str
    source_type: str
    title: str
    public_url: str | None
    license: str
    provenance: str
    content_hash: str
    retrieved_at: datetime | None


@router.get("/products", response_model=list[ProductSummary])
def list_products(session: DbSession) -> list[ProductSummary]:
    return [
        ProductSummary(id=p.id, family=p.family, synthetic=p.synthetic_flag, sku_count=len(p.skus))
        for p in session.scalars(select(m.Product).order_by(m.Product.id))
    ]


@router.get("/products/{product_id}", response_model=ProductDetail)
def get_product(product_id: str, session: DbSession) -> ProductDetail:
    p = session.get(m.Product, product_id)
    if p is None:
        raise not_found("product", product_id)
    skus = []
    for sku in p.skus:
        packs = session.scalars(
            select(m.PackLevelConfig)
            .where(m.PackLevelConfig.sku_id == sku.id)
            .order_by(m.PackLevelConfig.units_per_pack)
        )
        snaps = session.scalars(
            select(m.ProductSnapshot)
            .where(m.ProductSnapshot.sku_id == sku.id)
            .order_by(m.ProductSnapshot.revision)
        )
        skus.append(
            SkuOut(
                id=sku.id,
                catalog_no=sku.catalog_no,
                seed_gudid_ref=sku.seed_gudid_ref,
                pack_levels=[
                    PackLevelOut(
                        level=pk.level_name.value,
                        units_per_pack=pk.units_per_pack,
                        approved_gtin=pk.approved_gtin,
                    )
                    for pk in packs
                ],
                snapshots=[
                    SnapshotSummary(
                        id=s.id,
                        revision=s.revision,
                        effective_at=s.effective_at,
                        snapshot_hash=s.snapshot_hash,
                    )
                    for s in snaps
                ],
            )
        )
    markets = list(session.scalars(select(m.MarketConfig.id).order_by(m.MarketConfig.id)))
    variants = (
        session.scalar(
            select(func.count())
            .select_from(m.LabelVariant)
            .join(m.Sku, m.Sku.id == m.LabelVariant.sku_id)
            .where(m.Sku.product_id == product_id)
        )
        or 0
    )
    return ProductDetail(
        id=p.id,
        family=p.family,
        synthetic=p.synthetic_flag,
        sku_count=len(skus),
        skus=skus,
        markets=markets,
        variant_count=variants,
    )


@router.get("/products/{product_id}/snapshots", response_model=list[SnapshotDetail])
def list_snapshots(product_id: str, session: DbSession) -> list[SnapshotDetail]:
    if session.get(m.Product, product_id) is None:
        raise not_found("product", product_id)
    out = []
    snaps = session.scalars(
        select(m.ProductSnapshot)
        .join(m.Sku)
        .where(m.Sku.product_id == product_id)
        .order_by(m.ProductSnapshot.id)
    )
    for s in snaps:
        obs_rows = session.scalars(
            select(m.FactObservation).where(
                m.FactObservation.sku_id == s.sku_id, m.FactObservation.revision == s.revision
            )
        )
        by_field: dict[str, list[ObservationOut]] = {}
        for o in obs_rows:
            by_field.setdefault(o.field_key, []).append(
                ObservationOut(
                    source_system=o.source_system.value,
                    value=o.typed_value_json,
                    source_ref=o.source_ref,
                )
            )
        out.append(
            SnapshotDetail(
                id=s.id,
                sku_id=s.sku_id,
                revision=s.revision,
                effective_at=s.effective_at,
                snapshot_hash=s.snapshot_hash,
                facts=[
                    FactOut(
                        key=f.field_key,
                        value=f.typed_value_json,
                        unit=f.unit,
                        resolution=f.resolution.value,
                        provenance=f.verification_status.value,
                        source_ref=f.source_ref,
                        observations=sorted(
                            by_field.get(f.field_key, []), key=lambda o: o.source_system
                        ),
                    )
                    for f in s.facts
                ],
            )
        )
    return out


@router.get("/rules", response_model=list[RuleOut])
def list_rules(
    session: DbSession,
    jurisdiction: Annotated[Jurisdiction | None, Query()] = None,
    status: Annotated[RuleStatus | None, Query()] = None,
) -> list[RuleOut]:
    q = select(m.RuleVersion).order_by(m.RuleVersion.rule_key, m.RuleVersion.version)
    if jurisdiction is not None:
        q = q.where(m.RuleVersion.jurisdiction == jurisdiction)
    if status is not None:
        q = q.where(m.RuleVersion.review_status == status)
    return [
        RuleOut(
            id=r.id,
            rule_key=r.rule_key,
            version=r.version,
            title=r.title,
            jurisdiction=r.jurisdiction.value,
            status=r.review_status.value,
            severity=r.severity.value,
            demo_only=r.demo_only,
            source_basis=r.source_basis,
            citation=r.citation_section,
            exact_clause=r.exact_clause,
            citation_verified=r.citation_verified,
            approved_by=r.approved_by,
            review_kind=r.review_kind,
            provisional=bool(r.approved_by) and r.review_kind == "ai_provisional",
            evidence_ref=r.evidence_ref,
            verification_notes=r.verification_notes,
            source_document_id=r.source_document_id,
            effective_from=r.effective_from,
            effective_to=r.effective_to,
            applicability=r.predicate_json,
            obligations=r.obligations_json,
            exemptions=r.exemptions_json,
            content_hash=r.content_hash,
            fixture_count=len(r.fixtures),
        )
        for r in session.scalars(q)
    ]


@router.get("/rules/proposed")
def proposed_rules() -> list[dict[str, Any]]:
    """Reviewed rules that are NOT active (ADR-023); they enter only via a rule_add change (or
    several at once via rules_add, ADR-038).
    Files that fail the review or fixture checks are listed with the reason, never as usable."""
    out: list[dict[str, Any]] = []
    for name in proposed_rule_files():
        try:
            rule = load_proposed_rule(name)
        except DatasetError as exc:
            out.append({"rule_file": name, "usable": False, "problem": str(exc)})
            continue
        out.append(
            {
                "rule_file": name,
                "usable": True,
                "rule": rule.key,
                "title": rule.title,
                "jurisdiction": rule.jurisdiction.value,
                "citation": rule.source.exact_clause,
                "basis": rule.source.basis,
                "reviewer_kind": rule.review.reviewer_kind,
                "content_hash": rule.content_hash,
                "change": {
                    "type": "rule_add",
                    "rule_file": name,
                    "content_hash": rule.content_hash,
                },
            }
        )
    return out


@router.get("/variants")
def list_variants(session: DbSession) -> list[dict[str, str]]:
    rows = session.execute(
        select(m.LabelVariant, m.PackLevelConfig)
        .join(m.PackLevelConfig, m.PackLevelConfig.id == m.LabelVariant.pack_level_id)
        .order_by(m.LabelVariant.id)
    ).all()
    return [
        {
            "variant_id": v.id,
            "sku": v.sku_id,
            "pack_level": p.level_name.value,
            "market": v.jurisdiction.value,
            "language": v.language,
        }
        for v, p in rows
    ]


@router.get("/sources", response_model=list[SourceOut])
def list_sources(session: DbSession) -> list[SourceOut]:
    return [
        SourceOut(
            id=s.id,
            source_type=s.source_type,
            title=s.title,
            public_url=s.public_url,
            license=s.license,
            provenance=s.provenance_status.value,
            content_hash=s.content_hash,
            retrieved_at=s.retrieved_at,
        )
        for s in session.scalars(select(m.SourceDocument).order_by(m.SourceDocument.id))
    ]
