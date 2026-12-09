"""Load the validated demo dataset into the database (`python scripts/dev.py seed`).

One transaction for the whole load. A reset deletes demo rows only; it never touches users (and,
from Phase 4, never the audit ledger). Snapshots and rule versions are written once per load and
never updated in place (I-2).
"""

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from labeltwin.domain.catalog import ProductFamily, SkuSpec
from labeltwin.domain.enums import LabelRevisionSource, Provenance
from labeltwin.domain.hashing import content_hash
from labeltwin.rules.loader import BASELINE_FILE, FAMILY_FILE, LIBRARY_FILE, Dataset, file_hash
from labeltwin.rules.schema import lifecycle_status, run_fixtures
from labeltwin_api.db import models as m
from labeltwin_api.db.base import Base
from labeltwin_api.services import ledger

NOT_SNAPSHOTTED = "not-snapshotted"

# Children before parents, so a reset never violates a foreign key.
# Children before parents. Users, auth sessions and the audit ledger survive a reset: the
# ledger is append-only, so a reset is itself recorded as a DEMO_RESET event.
RESET_ORDER: list[type[Base]] = [
    m.IdempotencyKey,  # stored replies name revisions/changes that a reset deletes
    m.AICandidate,
    m.PhraseDraft,  # adopted wording overlays the library file; a reset returns to the file
    m.BackTranslation,  # advisory AI readings of phrase text (FR-65)
    m.LabelPrompt,  # plain-language label requests (FR-66); refer to revisions by id only
    m.ChangePrompt,  # product changes in plain words (FR-69); refer to changes by id only
    m.SourceAlert,  # regulation watch (FR-77)
    m.WatchRun,
    m.AgentRun,  # agent runs (FR-76); refer to everything by id only
    m.LayoutSuggestion,  # layout suggestions (FR-67); refer to revisions by id only
    m.ArtifactManifest,
    m.Approval,
    m.ValidationFinding,
    m.ValidationRun,
    m.LabelElementRow,
    m.LabelRevision,
    m.EcoRecord,
    m.ImpactItem,
    m.ObligationJustification,
    m.ObligationRow,
    m.ObligationRun,
    m.ChangeRequest,
    m.LabelVariant,
    m.LabelTemplateRow,
    m.RuleFixtureRow,
    m.RuleVersion,
    m.PhraseRow,
    m.SymbolRefRow,
    m.FactObservation,
    m.ProductFact,
    m.ProductSnapshot,
    m.PackLevelConfig,
    m.Sku,
    m.Product,
    m.MarketConfig,
    m.SourceDocument,
]


class SeedRefused(RuntimeError):
    pass


@dataclass(frozen=True)
class SeedReport:
    counts: dict[str, int]
    rule_status: dict[str, str]


def _dt(d: date | None) -> datetime | None:
    return datetime(d.year, d.month, d.day, tzinfo=UTC) if d else None


def snapshot_hash(sku_id: str, revision: str, effective_at: datetime, facts: dict[str, Any]) -> str:
    return content_hash(
        {
            "sku": sku_id,
            "revision": revision,
            "effective_at": effective_at.isoformat(),
            "facts": facts,
        }
    )


def seed_demo(
    session: Session,
    ds: Dataset,
    *,
    reset: bool,
    actor_id: str | None = None,
    include_ruler: bool = False,
) -> SeedReport:
    if session.scalar(select(func.count()).select_from(m.Product)) and not reset:
        raise SeedRefused("database already has demo data; use --reset to replace it")
    if reset:
        for model in RESET_ORDER:
            session.execute(delete(model))

    _seed_sources(session, ds)
    _seed_catalog(session, ds)
    statuses = _seed_rules(session, ds)
    _seed_library(session, ds)
    _seed_labels(session, ds)
    ledger.append(
        session,
        "demo",
        actor_id,
        "DEMO_RESET" if reset else "DEMO_SEEDED",
        {"note": "demo data (re)loaded from data/; earlier changes, drafts and approvals deleted"},
    )
    if include_ruler:
        add_ruler(session, ds)
    session.commit()

    counts = {
        model.__tablename__: session.scalar(select(func.count()).select_from(model)) or 0
        for model in reversed(RESET_ORDER)
    }
    return SeedReport(counts=counts, rule_status=statuses)


def _seed_sources(session: Session, ds: Dataset) -> None:
    repo = ds.root.parent
    for src in ds.sources.sources:
        retrieved_at, hash_ = None, NOT_SNAPSHOTTED
        if src.local_snapshot:
            path = repo / src.local_snapshot
            hash_ = file_hash(path)
            if path.suffix == ".json":
                meta = json.loads(path.read_text(encoding="utf-8"))
                if "retrieved_at" in meta:
                    retrieved_at = datetime.fromisoformat(meta["retrieved_at"])
        session.add(
            m.SourceDocument(
                id=src.id,
                source_type=src.source_type,
                title=src.title,
                public_url=src.public_url,
                section=None,
                retrieved_at=retrieved_at,
                content_hash=hash_,
                license=src.license,
                provenance_status=src.provenance,
            )
        )
    session.flush()  # parents first: no ORM relationships order these inserts


def _seed_catalog(
    session: Session,
    ds: Dataset,
    *,
    source_id: str = "SYNTH-CVC-7020",
    family_file: str = FAMILY_FILE,
) -> None:
    fam = ds.family
    session.add(m.Product(id=fam.product_id, family=fam.family, synthetic_flag=fam.synthetic))
    for market in fam.markets:
        for lang in market.languages:
            if session.get(m.MarketConfig, f"{market.jurisdiction.value}-{lang}"):
                continue
            session.add(
                m.MarketConfig(
                    id=f"{market.jurisdiction.value}-{lang}",
                    jurisdiction=market.jurisdiction,
                    language=lang,
                    applicability_note=market.note,
                )
            )
    session.flush()
    seed_skus(session, fam, fam.skus, source_id, f"data/{family_file}")


def seed_skus(
    session: Session, fam: ProductFamily, skus: list[SkuSpec], source_id: str, source_ref: str
) -> None:
    for sku in skus:
        session.add(
            m.Sku(
                id=sku.id,
                product_id=fam.product_id,
                catalog_no=sku.catalog_no,
                seed_gudid_ref=sku.seed_gudid_ref,
            )
        )
    session.flush()
    for sku in skus:
        for pack in sku.pack_levels:
            session.add(
                m.PackLevelConfig(
                    id=f"{sku.id}:{pack.level.value}",
                    sku_id=sku.id,
                    level_name=pack.level,
                    units_per_pack=pack.units_per_pack,
                    approved_gtin=pack.gtin,
                )
            )
        for snap in sku.snapshots:
            resolved = fam.resolved_facts(sku.id, snap.revision)
            hashed = {
                k: {"value": f.value, "resolution": f.resolution.value} for k, f in resolved.items()
            }
            snap_id = f"{sku.id}@{snap.revision}"
            session.add(
                m.ProductSnapshot(
                    id=snap_id,
                    sku_id=sku.id,
                    revision=snap.revision,
                    effective_at=snap.effective_at,
                    snapshot_hash=snapshot_hash(sku.id, snap.revision, snap.effective_at, hashed),
                )
            )
            session.flush()
            for key, fact in resolved.items():
                origin = {
                    "operator_facts": "operator_facts",
                    "family_facts": "family_facts",
                    "sku_snapshot": f"skus/{sku.id}",
                    "observations": f"observations/{sku.id}",
                }[fact.origin]
                session.add(
                    m.ProductFact(
                        id=f"{snap_id}:{key}",
                        snapshot_id=snap_id,
                        field_key=key,
                        typed_value_json=fact.value,
                        unit=fam.all_vocabulary[key].unit,
                        resolution=fact.resolution,
                        source_document_id=source_id,
                        source_ref=f"{source_ref}#{origin}/{snap.revision}/{key}",
                        verification_status=Provenance.SYNTHETIC_TEST_FIXTURE,
                    )
                )
    sku_ids = {sku.id for sku in skus}
    for obs in fam.observations:
        if obs.sku not in sku_ids:
            continue
        session.add(
            m.FactObservation(
                id=f"{obs.sku}@{obs.revision}:{obs.field_key}:{obs.source_system.value}",
                sku_id=obs.sku,
                revision=obs.revision,
                field_key=obs.field_key,
                source_system=obs.source_system,
                typed_value_json=obs.value,
                source_document_id=source_id,
                source_ref=obs.source_ref,
            )
        )
    session.flush()


def _seed_rules(session: Session, ds: Dataset) -> dict[str, str]:
    statuses: dict[str, str] = {}
    for rule in ds.rules:
        results = run_fixtures(rule)
        status = lifecycle_status(rule, all(actual == f.expected for f, actual in results))
        statuses[rule.key] = status.value
        effective_from = _dt(rule.effective_from)
        assert effective_from is not None
        session.add(
            m.RuleVersion(
                id=rule.key,
                rule_key=rule.id,
                version=rule.version,
                title=rule.title,
                jurisdiction=rule.jurisdiction,
                effective_from=effective_from,
                effective_to=_dt(rule.effective_to),
                source_document_id=rule.source.document_id,
                source_basis=rule.source.basis.value,
                citation_section=rule.source.citation,
                exact_clause=rule.source.exact_clause,
                citation_verified=rule.source.is_verified,
                demo_only=rule.demo_only,
                predicate_json=rule.applicability.model_dump(
                    mode="json", by_alias=True, exclude_none=True
                ),
                obligations_json=[
                    o.model_dump(mode="json", exclude_none=True) for o in rule.obligations
                ],
                exemptions_json=[
                    e.model_dump(mode="json", by_alias=True, exclude_none=True)
                    for e in rule.exemptions
                ],
                severity=rule.severity,
                judgment_required=rule.judgment_required,
                review_status=status,
                approved_by=rule.review.approved_by,
                review_kind=rule.review.reviewer_kind,
                evidence_ref=rule.source.evidence_ref,
                verification_notes=rule.source.verification_notes,
                reviewer_id=None,
                content_hash=rule.content_hash,
            )
        )
        session.flush()
        for i, (fixture, actual) in enumerate(results):
            session.add(
                m.RuleFixtureRow(
                    id=f"{rule.key}#{i}",
                    rule_version_id=rule.key,
                    fixture_json={
                        "name": fixture.name,
                        "facts": fixture.facts,
                        "context": fixture.context.model_dump(mode="json"),
                    },
                    expected_json={"expected": fixture.expected.value, "last_actual": actual.value},
                    fixture_hash=fixture.fixture_hash,
                )
            )
    session.flush()
    return statuses


def _seed_library(session: Session, ds: Dataset) -> None:
    for phrase in ds.library.phrases:
        for lang, t in sorted(phrase.translations.items()):
            session.add(
                m.PhraseRow(
                    id=f"{phrase.key}:{lang}",
                    phrase_key=phrase.key,
                    language=lang,
                    approved_text=t.text,
                    status=t.status,
                    reviewed_by=t.reviewed_by,
                    review_kind=t.reviewer_kind,
                    source_ref=f"data/{LIBRARY_FILE}#{phrase.key}/{lang}",
                    hash=content_hash({"key": phrase.key, "lang": lang, "text": t.text}),
                )
            )
    for s in ds.library.symbols:
        session.add(
            m.SymbolRefRow(
                id=s.key,
                meaning=s.meaning,
                standard_ref=s.standard_ref,
                reference_verified=s.reference_verified,
                asset_license=s.asset_license,
                asset_hash=None,
                schematic_flag=s.schematic_placeholder,
            )
        )
    for _, tpl in sorted(ds.templates.items()):
        session.add(
            m.LabelTemplateRow(
                id=tpl.key,
                pack_level=tpl.pack_level,
                width_mm=tpl.width_mm,
                height_mm=tpl.height_mm,
                margin_mm=tpl.margin_mm,
                min_font_pt=tpl.min_font_pt,
                max_font_pt=tpl.max_font_pt,
                slot_order_json=list(tpl.slot_order),
                template_hash=content_hash(tpl.model_dump(mode="json")),
            )
        )
    session.flush()


def _seed_labels(session: Session, ds: Dataset) -> None:
    """Variants + the hand-authored baseline revision (ADR-012). Values that differ per SKU are
    filled from product facts; nothing here calls a rule or the compiler (I-1)."""
    fam, baseline = ds.family, ds.baseline
    for ctx in fam.variant_contexts():
        sku, pack, market, lang = ctx["sku"], ctx["pack_level"], ctx["market"], ctx["language"]
        variant_id = f"{sku}:{pack}:{market}-{lang}"
        session.add(
            m.LabelVariant(
                id=variant_id,
                sku_id=sku,
                pack_level_id=f"{sku}:{pack}",
                jurisdiction=market,
                language=lang,
                template_key=ds.templates[pack].key,
            )
        )
        session.flush()

        (label_set,) = baseline.set_for(market, pack, lang)
        facts = fam.fact_view(sku, baseline.revision, pack)
        snap_hash = session.scalar(
            select(m.ProductSnapshot.snapshot_hash).where(
                m.ProductSnapshot.id == f"{sku}@{baseline.revision}"
            )
        )
        assert snap_hash is not None
        elements = [
            {
                "key": el.key,
                "type": el.element_type,
                "value": el.value.resolve(facts, lang),
                "linked_facts": sorted(el.linked_facts),
                "justified_by": sorted(el.justified_by),
            }
            for el in sorted(label_set.elements, key=lambda e: e.key)
        ]
        rev_id = f"{variant_id}@{baseline.revision}"
        session.add(
            m.LabelRevision(
                id=rev_id,
                variant_id=variant_id,
                revision=baseline.revision,
                source=LabelRevisionSource.BASELINE,
                status="APPROVED_BASELINE",
                product_snapshot_hash=snap_hash,
                content_hash=content_hash({"label_set": label_set.id, "elements": elements}),
            )
        )
        session.flush()
        for el in elements:
            session.add(
                m.LabelElementRow(
                    id=f"{rev_id}:{el['key']}",
                    revision_id=rev_id,
                    stable_key=el["key"],
                    element_type=el["type"],
                    value_json=el["value"],
                    linked_fact_keys_json=el["linked_facts"],
                    justification_json=el["justified_by"],
                )
            )
    session.flush()
    _ = BASELINE_FILE  # provenance of these rows: data/baseline_labels/revision_c.yaml


def add_ruler(session: Session, base: Dataset) -> None:
    """Add the reconstructed ruler alongside existing approved catheter data."""
    from labeltwin_api.deps import product_dataset

    if session.get(m.Product, "WR-83"):
        return
    if not session.get(m.Product, "CVC-7020"):
        raise SeedRefused("seed the catheter demo before adding the ruler")
    ds = product_dataset(base, "WR-83")
    path = "synthetic_products/wr-83.yaml"
    session.add(
        m.SourceDocument(
            id="SYNTH-WR-83",
            source_type="synthetic_fixture",
            title=ds.family.family,
            content_hash=file_hash(ds.root / path),
            license="Team-authored test fixture",
            provenance_status=Provenance.SYNTHETIC_TEST_FIXTURE,
        )
    )
    _seed_catalog(session, ds, source_id="SYNTH-WR-83", family_file=path)
    _seed_labels(session, ds)
    ledger.append(session, "demo", None, "PRODUCT_ADDED", {"product_id": "WR-83"})
