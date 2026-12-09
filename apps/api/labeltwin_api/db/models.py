"""Phase 1 tables (system_design.md §4.1; PROJECT.md §5.1 plus fact_observations, ADR-009).

Snapshots and rule versions are immutable once stored (I-2): the service layer never updates
them; a reset deletes demo rows wholesale and reloads. Later phases add obligation runs,
validation, approvals and the audit ledger.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from labeltwin.domain.enums import (
    FactResolution,
    Jurisdiction,
    LabelRevisionSource,
    PackLevel,
    Provenance,
    Role,
    RuleStatus,
    Severity,
    SourceSystem,
)
from labeltwin_api.db.base import Base, JsonType


def utcnow() -> datetime:
    return datetime.now(UTC)


def _enum(cls: type[Any], name: str) -> Enum:
    """Non-native enum: VARCHAR + CHECK constraint, identical on SQLite and PostgreSQL."""
    return Enum(
        cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        values_callable=lambda e: [m.value for m in e],
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    role: Mapped[Role] = mapped_column(_enum(Role, "role"))
    display_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SourceDocument(Base):
    __tablename__ = "source_documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_type: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(300))
    public_url: Mapped[str | None] = mapped_column(Text)
    section: Mapped[str | None] = mapped_column(String(200))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str] = mapped_column(String(80))
    license: Mapped[str] = mapped_column(String(300))
    provenance_status: Mapped[Provenance] = mapped_column(_enum(Provenance, "provenance"))


class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    family: Mapped[str] = mapped_column(String(200))
    synthetic_flag: Mapped[bool] = mapped_column(Boolean, server_default=true())

    skus: Mapped[list["Sku"]] = relationship(back_populates="product", order_by="Sku.id")


class Sku(Base):
    __tablename__ = "skus"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"))
    catalog_no: Mapped[str] = mapped_column(String(100), unique=True)
    seed_gudid_ref: Mapped[str | None] = mapped_column(String(200))
    manufacturer_kind: Mapped[str] = mapped_column(String(50), server_default="synthetic")

    product: Mapped[Product] = relationship(back_populates="skus")


class PackLevelConfig(Base):
    __tablename__ = "pack_levels"
    __table_args__ = (UniqueConstraint("sku_id", "level_name"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sku_id: Mapped[str] = mapped_column(ForeignKey("skus.id"))
    level_name: Mapped[PackLevel] = mapped_column(_enum(PackLevel, "pack_level"))
    units_per_pack: Mapped[int] = mapped_column(Integer)
    approved_gtin: Mapped[str] = mapped_column(String(14), unique=True)


class MarketConfig(Base):
    __tablename__ = "market_configs"
    __table_args__ = (UniqueConstraint("jurisdiction", "language"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    jurisdiction: Mapped[Jurisdiction] = mapped_column(_enum(Jurisdiction, "jurisdiction"))
    language: Mapped[str] = mapped_column(String(8))
    applicability_note: Mapped[str | None] = mapped_column(Text)


class ProductSnapshot(Base):
    __tablename__ = "product_snapshots"
    __table_args__ = (UniqueConstraint("sku_id", "revision"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sku_id: Mapped[str] = mapped_column(ForeignKey("skus.id"))
    revision: Mapped[str] = mapped_column(String(20))
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    snapshot_hash: Mapped[str] = mapped_column(String(80), unique=True)

    facts: Mapped[list["ProductFact"]] = relationship(order_by="ProductFact.field_key")


class ProductFact(Base):
    __tablename__ = "product_facts"
    __table_args__ = (UniqueConstraint("snapshot_id", "field_key"),)

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("product_snapshots.id"))
    field_key: Mapped[str] = mapped_column(String(100))
    typed_value_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(30))
    resolution: Mapped[FactResolution] = mapped_column(_enum(FactResolution, "fact_resolution"))
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("source_documents.id"))
    source_ref: Mapped[str | None] = mapped_column(String(300))
    verification_status: Mapped[Provenance] = mapped_column(_enum(Provenance, "provenance"))


class FactObservation(Base):
    """One simulated source system's value for one field (ADR-009)."""

    __tablename__ = "fact_observations"
    __table_args__ = (UniqueConstraint("sku_id", "revision", "field_key", "source_system"),)

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    sku_id: Mapped[str] = mapped_column(ForeignKey("skus.id"))
    revision: Mapped[str] = mapped_column(String(20))
    field_key: Mapped[str] = mapped_column(String(100))
    source_system: Mapped[SourceSystem] = mapped_column(_enum(SourceSystem, "source_system"))
    typed_value_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    source_document_id: Mapped[str | None] = mapped_column(ForeignKey("source_documents.id"))
    source_ref: Mapped[str | None] = mapped_column(String(300))


class RuleVersion(Base):
    __tablename__ = "rule_versions"
    __table_args__ = (UniqueConstraint("rule_key", "version"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_key: Mapped[str] = mapped_column(String(100))
    version: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(300))
    jurisdiction: Mapped[Jurisdiction] = mapped_column(_enum(Jurisdiction, "jurisdiction"))
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_document_id: Mapped[str] = mapped_column(ForeignKey("source_documents.id"))
    source_basis: Mapped[str] = mapped_column(String(20))
    citation_section: Mapped[str] = mapped_column(Text)
    exact_clause: Mapped[str] = mapped_column(String(300))
    citation_verified: Mapped[bool] = mapped_column(Boolean, server_default=false())
    demo_only: Mapped[bool] = mapped_column(Boolean, server_default=true())
    predicate_json: Mapped[Any] = mapped_column(JsonType)
    obligations_json: Mapped[Any] = mapped_column(JsonType)
    exemptions_json: Mapped[Any] = mapped_column(JsonType)
    severity: Mapped[Severity] = mapped_column(_enum(Severity, "severity"))
    judgment_required: Mapped[bool] = mapped_column(Boolean, server_default=false())
    review_status: Mapped[RuleStatus] = mapped_column(_enum(RuleStatus, "rule_status"))
    approved_by: Mapped[str | None] = mapped_column(String(200))
    # ADR-015: 'ai_provisional' until a human signs off (docs/humanisation-backlog.md H-1)
    review_kind: Mapped[str] = mapped_column(String(20), server_default="human")
    evidence_ref: Mapped[str | None] = mapped_column(Text)
    verification_notes: Mapped[str | None] = mapped_column(Text)
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    content_hash: Mapped[str] = mapped_column(String(80))

    fixtures: Mapped[list["RuleFixtureRow"]] = relationship(order_by="RuleFixtureRow.id")


class RuleFixtureRow(Base):
    __tablename__ = "rule_fixtures"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    rule_version_id: Mapped[str] = mapped_column(ForeignKey("rule_versions.id"))
    fixture_json: Mapped[Any] = mapped_column(JsonType)
    expected_json: Mapped[Any] = mapped_column(JsonType)
    fixture_hash: Mapped[str] = mapped_column(String(80))


class PhraseRow(Base):
    __tablename__ = "phrases"
    __table_args__ = (UniqueConstraint("phrase_key", "language"),)

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    phrase_key: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(8))
    approved_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40))
    reviewed_by: Mapped[str | None] = mapped_column(String(200))
    review_kind: Mapped[str] = mapped_column(String(20), server_default="human")  # ADR-015
    source_ref: Mapped[str] = mapped_column(String(300))
    hash: Mapped[str] = mapped_column(String(80))


class SymbolRefRow(Base):
    __tablename__ = "symbol_refs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    meaning: Mapped[str] = mapped_column(String(200))
    standard_ref: Mapped[str] = mapped_column(String(200))
    reference_verified: Mapped[bool] = mapped_column(Boolean, server_default=false())
    asset_license: Mapped[str] = mapped_column(String(300))
    asset_hash: Mapped[str | None] = mapped_column(String(80))
    schematic_flag: Mapped[bool] = mapped_column(Boolean, server_default=true())


class LabelTemplateRow(Base):
    __tablename__ = "label_templates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    pack_level: Mapped[PackLevel] = mapped_column(_enum(PackLevel, "pack_level"), unique=True)
    width_mm: Mapped[float] = mapped_column(Float)
    height_mm: Mapped[float] = mapped_column(Float)
    margin_mm: Mapped[float] = mapped_column(Float)
    min_font_pt: Mapped[float] = mapped_column(Float)
    max_font_pt: Mapped[float] = mapped_column(Float)
    slot_order_json: Mapped[Any] = mapped_column(JsonType)
    template_hash: Mapped[str] = mapped_column(String(80))


class LabelVariant(Base):
    __tablename__ = "label_variants"
    __table_args__ = (UniqueConstraint("sku_id", "pack_level_id", "jurisdiction", "language"),)

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    sku_id: Mapped[str] = mapped_column(ForeignKey("skus.id"))
    pack_level_id: Mapped[str] = mapped_column(ForeignKey("pack_levels.id"))
    jurisdiction: Mapped[Jurisdiction] = mapped_column(_enum(Jurisdiction, "jurisdiction"))
    language: Mapped[str] = mapped_column(String(8))
    template_key: Mapped[str] = mapped_column(ForeignKey("label_templates.id"))
    applicability_status: Mapped[str] = mapped_column(String(40), server_default="IN_SCOPE")


class LabelRevision(Base):
    __tablename__ = "label_revisions"
    __table_args__ = (UniqueConstraint("variant_id", "revision"),)

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    variant_id: Mapped[str] = mapped_column(ForeignKey("label_variants.id"))
    revision: Mapped[str] = mapped_column(String(20))
    source: Mapped[LabelRevisionSource] = mapped_column(
        _enum(LabelRevisionSource, "label_revision_source")
    )
    status: Mapped[str] = mapped_column(String(40))
    artifact_uri: Mapped[str | None] = mapped_column(Text)
    artifact_hash: Mapped[str | None] = mapped_column(String(80))
    product_snapshot_hash: Mapped[str] = mapped_column(String(80))
    ruleset_hash: Mapped[str | None] = mapped_column(String(80))
    phrase_hash: Mapped[str | None] = mapped_column(String(80))
    renderer_version: Mapped[str | None] = mapped_column(String(40))
    content_hash: Mapped[str] = mapped_column(String(80))
    # Phase 3: rendered drafts
    change_request_id: Mapped[str | None] = mapped_column(ForeignKey("change_requests.id"))
    preview_hash: Mapped[str | None] = mapped_column(String(80))
    template_hash: Mapped[str | None] = mapped_column(String(80))
    facts_hash: Mapped[str | None] = mapped_column(String(80))
    font_size: Mapped[float | None] = mapped_column(Float)
    blocked_reason: Mapped[str | None] = mapped_column(Text)
    # FR-67: the layout a person chose (LayoutSpec); NULL = the standard layout
    layout_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Phase 4: judge-mode copies can never be released; optimistic lock (PROJECT.md §5.3)
    sandbox: Mapped[bool] = mapped_column(Boolean, server_default=false())
    row_version: Mapped[int] = mapped_column(Integer, server_default="1")

    elements: Mapped[list["LabelElementRow"]] = relationship(order_by="LabelElementRow.stable_key")

    __mapper_args__ = {"version_id_col": row_version}


class LabelElementRow(Base):
    __tablename__ = "label_elements"
    __table_args__ = (UniqueConstraint("revision_id", "stable_key"),)

    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    revision_id: Mapped[str] = mapped_column(ForeignKey("label_revisions.id"))
    stable_key: Mapped[str] = mapped_column(String(100))
    element_type: Mapped[str] = mapped_column(String(40))
    value_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    bbox_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    linked_fact_keys_json: Mapped[Any] = mapped_column(JsonType)
    justification_json: Mapped[Any] = mapped_column(JsonType)
    approved_exception_id: Mapped[str | None] = mapped_column(String(100))


# ---- Phase 2: change requests, compiled obligation runs, impact items (PROJECT.md §5.1) ----


class ChangeRequest(Base):
    """A simulated change. Simulation never modifies approved state (snapshots, facts, rules,
    labels); it only records the request and its computed impact (FR-25)."""

    __tablename__ = "change_requests"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"))
    change_type: Mapped[str] = mapped_column(String(30))
    baseline_revision: Mapped[str] = mapped_column(String(20))
    proposed_json: Mapped[Any] = mapped_column(JsonType)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    author_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    before_ruleset_hash: Mapped[str] = mapped_column(String(80))
    after_ruleset_hash: Mapped[str] = mapped_column(String(80))
    impact_hash: Mapped[str] = mapped_column(String(80))
    report_json: Mapped[Any] = mapped_column(JsonType)
    where_used_json: Mapped[Any] = mapped_column(JsonType)
    row_version: Mapped[int] = mapped_column(Integer, server_default="1")

    __mapper_args__ = {"version_id_col": row_version}


class ObligationRun(Base):
    __tablename__ = "obligation_runs"
    __table_args__ = (UniqueConstraint("change_request_id", "variant_id", "phase"),)

    id: Mapped[str] = mapped_column(String(220), primary_key=True)
    change_request_id: Mapped[str] = mapped_column(ForeignKey("change_requests.id"))
    variant_id: Mapped[str] = mapped_column(ForeignKey("label_variants.id"))
    phase: Mapped[str] = mapped_column(String(10))  # "after" (the candidate state)
    ruleset_hash: Mapped[str] = mapped_column(String(80))
    facts_hash: Mapped[str] = mapped_column(String(80))
    compiler_version: Mapped[str] = mapped_column(String(20))
    run_hash: Mapped[str] = mapped_column(String(80))
    unresolved_json: Mapped[Any] = mapped_column(JsonType)


class ObligationRow(Base):
    __tablename__ = "obligations"
    __table_args__ = (UniqueConstraint("run_id", "stable_key"),)

    id: Mapped[str] = mapped_column(String(300), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("obligation_runs.id"))
    stable_key: Mapped[str] = mapped_column(String(100))
    element_type: Mapped[str] = mapped_column(String(40))
    requirement_json: Mapped[Any] = mapped_column(JsonType)
    severity: Mapped[str] = mapped_column(String(20))
    judgment_required: Mapped[bool] = mapped_column(Boolean, server_default=false())


class ObligationJustification(Base):
    __tablename__ = "obligation_justifications"

    id: Mapped[str] = mapped_column(String(400), primary_key=True)
    obligation_id: Mapped[str] = mapped_column(ForeignKey("obligations.id"))
    rule_key: Mapped[str] = mapped_column(
        String(100)
    )  # may name a candidate version not yet stored
    citation: Mapped[str] = mapped_column(Text)
    fact_keys_json: Mapped[Any] = mapped_column(JsonType)


class ImpactItem(Base):
    __tablename__ = "impact_items"

    id: Mapped[str] = mapped_column(String(320), primary_key=True)
    change_request_id: Mapped[str] = mapped_column(ForeignKey("change_requests.id"))
    variant_id: Mapped[str] = mapped_column(ForeignKey("label_variants.id"))
    element_key: Mapped[str] = mapped_column(String(100))
    delta_type: Mapped[str] = mapped_column(String(40))  # CREATED, RETIRED, ..., NEW:<class>
    old_requirement_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    new_requirement_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    proof_refs_json: Mapped[Any] = mapped_column(JsonType)


# ---- Phase 3: validation runs and findings (PROJECT.md §5.1) ----


class ValidationRun(Base):
    __tablename__ = "validation_runs"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    revision_id: Mapped[str] = mapped_column(ForeignKey("label_revisions.id"))
    artifact_hash: Mapped[str] = mapped_column(String(80))  # hash of the bytes actually verified
    ruleset_hash: Mapped[str] = mapped_column(String(80))
    facts_hash: Mapped[str] = mapped_column(String(80))
    verifier_version: Mapped[str] = mapped_column(String(40))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verdict: Mapped[str] = mapped_column(String(40))
    decoded_json: Mapped[Any] = mapped_column(JsonType, nullable=True)

    findings: Mapped[list["ValidationFinding"]] = relationship(order_by="ValidationFinding.seq")


class ValidationFinding(Base):
    __tablename__ = "validation_findings"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("validation_runs.id"))
    seq: Mapped[int] = mapped_column(Integer)
    check_id: Mapped[str] = mapped_column(String(60))
    element_key: Mapped[str | None] = mapped_column(String(100))
    severity: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)
    expected_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    actual_json: Mapped[Any] = mapped_column(JsonType, nullable=True)


# ---- Phase 4: auth sessions, approvals, ECO records, audit ledger, evidence manifests ----


class AuthSession(Base):
    """Server-side session; the cookie carries the raw token + HMAC, the DB only its SHA-256."""

    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # sha256(token) hex
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Approval(Base):
    """Signature manifestation ("Part 11-style demonstration control", never "Part 11
    compliant"; FR-52, FR-57). Bound to every hash the signer saw."""

    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    revision_id: Mapped[str] = mapped_column(ForeignKey("label_revisions.id"))
    role: Mapped[str] = mapped_column(String(20))
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(30))
    meaning: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    signed_artifact_hash: Mapped[str] = mapped_column(String(80))
    signed_ruleset_hash: Mapped[str] = mapped_column(String(80))
    signed_facts_hash: Mapped[str] = mapped_column(String(80))
    signed_phrase_hash: Mapped[str] = mapped_column(String(80))
    verifier_version: Mapped[str] = mapped_column(String(40))
    validation_run_id: Mapped[str] = mapped_column(ForeignKey("validation_runs.id"))
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # ADR-052: Ed25519 signature over the manifest hash; NULL for approvals made before 0016
    signing_key_id: Mapped[str | None] = mapped_column(ForeignKey("signing_keys.id"))
    manifest_hash: Mapped[str | None] = mapped_column(String(80))
    signature: Mapped[str | None] = mapped_column(String(120))


class SigningKey(Base):
    """One signer's Ed25519 key (ADR-052). The private key is stored only encrypted with a key
    derived from the signer's password (scrypt + AES-GCM), so it signs only when they re-enter
    it. A key is retired, never deleted, so old signatures stay checkable."""

    __tablename__ = "signing_keys"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    public_key: Mapped[str] = mapped_column(String(80))  # base64, 32 bytes
    wrapped_key: Mapped[str] = mapped_column(String(200))  # base64: nonce + ciphertext
    salt: Mapped[str] = mapped_column(String(60))  # base64
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EcoRecord(Base):
    """ECO-style change record: opened on commit with the confirmed impact hash."""

    __tablename__ = "eco_records"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    change_request_id: Mapped[str] = mapped_column(ForeignKey("change_requests.id"), unique=True)
    expected_impact_hash: Mapped[str] = mapped_column(String(80))
    actual_impact_hash: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20))  # OPEN | CLOSED
    opened_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    """Hash-chained ledger row (FR-54). created_at is stored as the exact hashed ISO string."""

    __tablename__ = "audit_events"

    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    entity_ref: Mapped[str] = mapped_column(String(200))
    actor_id: Mapped[str | None] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(60))
    canonical_payload_json: Mapped[Any] = mapped_column(JsonType)
    previous_hash: Mapped[str] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[str] = mapped_column(String(40))


class ArtifactManifest(Base):
    __tablename__ = "artifact_manifests"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    revision_id: Mapped[str] = mapped_column(ForeignKey("label_revisions.id"))
    zip_uri: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---- Phase 6 (P1): AODCL candidates. Kept apart from rules: a candidate can never become a rule
# except through a human editing rule files and the normal G0 lifecycle (I-4). ----


class AICandidate(Base):
    __tablename__ = "ai_candidates"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    task_id: Mapped[str] = mapped_column(String(80))
    provider_kind: Mapped[str] = mapped_column(String(10))  # NULL | FIXTURE | LIVE | RECORDED
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(40))
    prompt_hash: Mapped[str] = mapped_column(String(80))
    snapshot_hashes_json: Mapped[Any] = mapped_column(JsonType)
    raw_output: Mapped[str] = mapped_column(Text)
    report_json: Mapped[Any] = mapped_column(JsonType)
    decision: Mapped[str] = mapped_column(String(20))  # NEEDS_REVIEW | REJECTED | ABSTAINED | STALE
    stage: Mapped[str] = mapped_column(String(30))
    approval_state: Mapped[str] = mapped_column(String(20), server_default="UNAPPROVED")
    review_decision: Mapped[str | None] = mapped_column(String(20))
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)
    draft_rule_yaml: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---- Hardening (ADR-019): idempotency keys for approvals, releases and change commits ----


class IdempotencyKey(Base):
    """One row per (user, key). Written in the SAME transaction as the action it guards, so a
    retry can never run the action twice; `response_json` is filled once the action succeeded
    (NULL = in progress or interrupted). Failed requests leave no row. Never stores passwords."""

    __tablename__ = "idempotency_keys"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    scope: Mapped[str] = mapped_column(String(200))  # e.g. "label.release:rev-..."
    request_hash: Mapped[str] = mapped_column(String(80))
    status_code: Mapped[int | None] = mapped_column(Integer)
    response_json: Mapped[Any] = mapped_column(JsonType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---- FR-64 (ADR-034): AI-assisted phrase wording, adopted as a DRAFT, approved by an RA ----


class PhraseDraft(Base):
    """One wording request for one library phrase in one language, and what people did with it.

    status: PROPOSED -> ADOPTED -> APPROVED, or DISMISSED (never adopted) / WITHDRAWN (adopted or
    approved, then taken back). Only ADOPTED and APPROVED rows overlay the library file, at most
    one per (phrase_key, language), enforced by the service. `decision` is the fixed checks'
    verdict on the model's answer and never changes."""

    __tablename__ = "phrase_drafts"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    phrase_key: Mapped[str] = mapped_column(String(64), index=True)
    language: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(20))
    decision: Mapped[str] = mapped_column(String(20))  # NEEDS_REVIEW | REJECTED | ABSTAINED
    provider_kind: Mapped[str] = mapped_column(String(10))  # NULL | FIXTURE | LIVE | RECORDED
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(40))
    prompt_hash: Mapped[str] = mapped_column(String(80))
    grounding_json: Mapped[Any] = mapped_column(JsonType)
    raw_output: Mapped[str] = mapped_column(Text)
    check_json: Mapped[Any] = mapped_column(JsonType)
    proposed_text: Mapped[str | None] = mapped_column(Text)
    previous_text: Mapped[str | None] = mapped_column(Text)
    previous_status: Mapped[str | None] = mapped_column(String(40))
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    adopted_text: Mapped[str | None] = mapped_column(Text)
    adopted_text_sha256: Mapped[str | None] = mapped_column(String(80))
    adopted_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    adopted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    close_reason: Mapped[str | None] = mapped_column(Text)


# ---- FR-65 (ADR-035): AI back-translation of DE/FR phrase text, compared with the English ----


class BackTranslation(Base):
    """One back-translation of the phrase text in effect, with the fixed comparison. Advisory:
    nothing reads it to block or approve. `source_text_sha256` shows whether it still describes
    the text in effect."""

    __tablename__ = "back_translations"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    phrase_key: Mapped[str] = mapped_column(String(64), index=True)
    language: Mapped[str] = mapped_column(String(8))
    source_text: Mapped[str] = mapped_column(Text)
    source_text_sha256: Mapped[str] = mapped_column(String(80))
    source_status: Mapped[str] = mapped_column(String(40))
    english_text: Mapped[str] = mapped_column(Text)
    provider_kind: Mapped[str] = mapped_column(String(10))  # NULL | FIXTURE | LIVE | RECORDED
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(40))
    prompt_hash: Mapped[str] = mapped_column(String(80))
    raw_output: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(String(20))  # OK | REJECTED | ABSTAINED
    back_text: Mapped[str | None] = mapped_column(Text)
    result_json: Mapped[Any] = mapped_column(JsonType)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LabelPrompt(Base):
    """One plain-language label request and how it was read (FR-66, ADR-036). It only fills the
    Label Studio form; a draft made from it is linked by `used_revision_id` (a plain reference,
    no foreign key, so the row never blocks a revision's deletion)."""

    __tablename__ = "label_prompts"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    request_text: Mapped[str] = mapped_column(Text)
    request_sha256: Mapped[str] = mapped_column(String(80))
    provider_kind: Mapped[str] = mapped_column(String(10))  # NULL | FIXTURE | LIVE | RECORDED
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(40))
    prompt_hash: Mapped[str] = mapped_column(String(80))
    raw_output: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(String(20))  # RESOLVED | AMBIGUOUS | NOT_FOUND | UNCLEAR
    variant_id: Mapped[str | None] = mapped_column(String(128))
    change_id: Mapped[str | None] = mapped_column(String(40))
    result_json: Mapped[Any] = mapped_column(JsonType)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    used_revision_id: Mapped[str | None] = mapped_column(String(160))
    used_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChangePrompt(Base):
    """One product change described in plain words and the change proposed for it (FR-69, ADR-042).
    `change_id` is the last simulation made from it (a plain reference, as in LabelPrompt)."""

    __tablename__ = "change_prompts"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    request_text: Mapped[str] = mapped_column(Text)
    request_sha256: Mapped[str] = mapped_column(String(80))
    provider_kind: Mapped[str] = mapped_column(String(10))  # NULL | LIVE | RECORDED
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(40))
    prompt_hash: Mapped[str] = mapped_column(String(80))
    raw_output: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(String(20))  # PROPOSED | NO_CHANGE | UNCLEAR | ...
    product_id: Mapped[str | None] = mapped_column(String(64))
    result_json: Mapped[Any] = mapped_column(JsonType)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    change_id: Mapped[str | None] = mapped_column(String(40))
    used_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WatchRun(Base):
    """One automatic check of the saved official sources (FR-77, ADR-046)."""

    __tablename__ = "watch_runs"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    online: Mapped[bool] = mapped_column(Boolean)  # the official sites were asked
    results_json: Mapped[Any] = mapped_column(JsonType)
    alerts_raised: Mapped[int] = mapped_column(Integer)


class SourceAlert(Base):
    """A cited clause changed: raised once per text, open until an RA acknowledges it (FR-77)."""

    __tablename__ = "source_alerts"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    source: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(120))
    provenance: Mapped[str] = mapped_column(String(40))
    verdict: Mapped[str] = mapped_column(String(30))
    cited_sha256: Mapped[str] = mapped_column(String(80))
    compared_sha256: Mapped[str] = mapped_column(String(80))
    clauses_json: Mapped[Any] = mapped_column(JsonType)
    rules_json: Mapped[Any] = mapped_column(JsonType)
    labels_json: Mapped[Any] = mapped_column(JsonType)
    raised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    acknowledged_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(Text)


class AgentRun(Base):
    """One request followed through every agent step and stop for a person (FR-76, ADR-045). The
    ids are plain references, as in LabelPrompt."""

    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    request_text: Mapped[str] = mapped_column(Text)
    wish_text: Mapped[str] = mapped_column(Text)
    stage: Mapped[str] = mapped_column(String(30))
    steps_json: Mapped[Any] = mapped_column(JsonType)
    revisions_json: Mapped[Any] = mapped_column(JsonType)
    change_prompt_id: Mapped[str | None] = mapped_column(String(60))
    change_id: Mapped[str | None] = mapped_column(String(40))
    layout_suggestion_id: Mapped[str | None] = mapped_column(String(60))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LayoutSuggestion(Base):
    """One request for label layouts, every option with its fixed checks, and the option a person
    drafted (FR-67, ADR-039). `used_revision_id` is a plain reference, as in LabelPrompt."""

    __tablename__ = "layout_suggestions"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    variant_id: Mapped[str] = mapped_column(String(128))
    change_id: Mapped[str | None] = mapped_column(String(40))
    wish_text: Mapped[str] = mapped_column(Text)
    provider_kind: Mapped[str] = mapped_column(String(10))  # NULL | FIXTURE | LIVE
    provider: Mapped[str] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(40))
    prompt_hash: Mapped[str] = mapped_column(String(80))
    raw_output: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(String(20))  # model answer: OK | REJECTED | ABSTAINED
    result_json: Mapped[Any] = mapped_column(JsonType)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    used_option: Mapped[int | None] = mapped_column(Integer)
    used_revision_id: Mapped[str | None] = mapped_column(String(160))
    used_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
