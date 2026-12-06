"""back translations (FR-65, ADR-035)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-06

REVIEW BEFORE COMMITTING (CLAUDE.md §8): use sa.Text() not Text(); boolean defaults sa.false()/sa.true().
Written by hand to match models.BackTranslation (no booleans; JSON variant uses sa.Text()).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "back_translations",
        sa.Column("id", sa.String(length=60), nullable=False),
        sa.Column("phrase_key", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("source_text_sha256", sa.String(length=80), nullable=False),
        sa.Column("source_status", sa.String(length=40), nullable=False),
        sa.Column("english_text", sa.Text(), nullable=False),
        sa.Column("provider_kind", sa.String(length=10), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("prompt_hash", sa.String(length=80), nullable=False),
        sa.Column("raw_output", sa.Text(), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("back_text", sa.Text(), nullable=True),
        sa.Column("result_json", JSON, nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_back_translations_created_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_back_translations")),
    )
    op.create_index(
        op.f("ix_back_translations_phrase_key"), "back_translations", ["phrase_key"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_back_translations_phrase_key"), table_name="back_translations")
    op.drop_table("back_translations")
