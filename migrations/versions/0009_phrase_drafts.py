"""phrase drafts (FR-64, ADR-034)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-05

REVIEW BEFORE COMMITTING (CLAUDE.md §8): use sa.Text() not Text(); boolean defaults sa.false()/sa.true().
Written by hand to match models.PhraseDraft (no booleans; JSON variant uses sa.Text()).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "phrase_drafts",
        sa.Column("id", sa.String(length=60), nullable=False),
        sa.Column("phrase_key", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("provider_kind", sa.String(length=10), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("prompt_hash", sa.String(length=80), nullable=False),
        sa.Column("grounding_json", JSON, nullable=False),
        sa.Column("raw_output", sa.Text(), nullable=False),
        sa.Column("check_json", JSON, nullable=False),
        sa.Column("proposed_text", sa.Text(), nullable=True),
        sa.Column("previous_text", sa.Text(), nullable=True),
        sa.Column("previous_status", sa.String(length=40), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("adopted_text", sa.Text(), nullable=True),
        sa.Column("adopted_text_sha256", sa.String(length=80), nullable=True),
        sa.Column("adopted_by", sa.String(length=64), nullable=True),
        sa.Column("adopted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", sa.String(length=64), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_by", sa.String(length=64), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("close_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_phrase_drafts_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["adopted_by"], ["users.id"], name=op.f("fk_phrase_drafts_adopted_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], name=op.f("fk_phrase_drafts_approved_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["closed_by"], ["users.id"], name=op.f("fk_phrase_drafts_closed_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_phrase_drafts")),
    )
    op.create_index(
        op.f("ix_phrase_drafts_phrase_key"), "phrase_drafts", ["phrase_key"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_phrase_drafts_phrase_key"), table_name="phrase_drafts")
    op.drop_table("phrase_drafts")
