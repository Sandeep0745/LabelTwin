"""Controlled vocabularies shared by the database, API and compiler (PROJECT.md §3.4, §5.2)."""

from enum import StrEnum
from typing import Literal

# ADR-015: AI review is allowed only as an explicitly marked provisional step.
ReviewerKind = Literal["human", "ai_provisional"]


class Role(StrEnum):
    ENGINEER = "ENGINEER"
    RA = "RA"
    QA = "QA"
    AUDITOR = "AUDITOR"
    OPERATOR = "OPERATOR"


class Provenance(StrEnum):
    """Where a fact, rule, phrase or source came from (FR-02)."""

    PUBLIC_VERIFIED_SOURCE = "PUBLIC_VERIFIED_SOURCE"
    SYNTHETIC_TEST_FIXTURE = "SYNTHETIC_TEST_FIXTURE"
    EXPERT_REVIEWED_DEMO = "EXPERT_REVIEWED_DEMO"
    UNVERIFIED_DRAFT = "UNVERIFIED_DRAFT"


class FactResolution(StrEnum):
    """Outcome of normalizing multi-source observations into one fact (ADR-009, FR-04)."""

    RESOLVED = "RESOLVED"  # single source, or all sources agree
    CONFLICT = "CONFLICT"  # sources disagree: value is null (UNKNOWN) and release must block


class SourceSystem(StrEnum):
    PLM = "PLM"
    ERP = "ERP"
    RIM = "RIM"
    GUDID = "GUDID"
    FIXTURE = "FIXTURE"  # declared directly in the synthetic fixture file


class RuleStatus(StrEnum):
    """Rule lifecycle (PROJECT.md §3.4). Only ACTIVE_FOR_DEMO rules reach the compiler (I-3)."""

    SOURCE_INTAKE = "SOURCE_INTAKE"
    DRAFT = "DRAFT"
    SCHEMA_VALIDATED = "SCHEMA_VALIDATED"
    FIXTURE_TESTED = "FIXTURE_TESTED"
    RA_REVIEWED = "RA_REVIEWED"
    APPROVED_FOR_DEMO = "APPROVED_FOR_DEMO"
    ACTIVE_FOR_DEMO = "ACTIVE_FOR_DEMO"
    RETIRED = "RETIRED"


class Severity(StrEnum):
    BLOCKING = "blocking"
    REVIEW = "review"
    INFO = "info"


class Jurisdiction(StrEnum):
    US = "US"
    EU = "EU"


class PackLevel(StrEnum):
    UNIT = "unit"
    SHELF = "shelf"


class LabelRevisionSource(StrEnum):
    BASELINE = "BASELINE"  # hand-authored approved label state (ADR-012), never compiler output
    RENDERED = "RENDERED"  # produced by the authoring engine (Phase 3)
