"""change prompts (FR-69, ADR-042)

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-08

REVIEW BEFORE COMMITTING (CLAUDE.md §8): use sa.Text() not Text(); boolean defaults sa.false()/sa.true().
Written by hand to match models.ChangePrompt (no booleans; JSON variant uses sa.Text()).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "change_prompts",
        sa.Column("id", sa.String(length=60), nullable=False),
        sa.Column("request_text", sa.Text(), nullable=False),
        sa.Column("request_sha256", sa.String(length=80), nullable=False),
        sa.Column("provider_kind", sa.String(length=10), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("prompt_hash", sa.String(length=80), nullable=False),
        sa.Column("raw_output", sa.Text(), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("product_id", sa.String(length=64), nullable=True),
        sa.Column("result_json", JSON, nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("change_id", sa.String(length=40), nullable=True),
        sa.Column("used_by", sa.String(length=64), nullable=True),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_change_prompts_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["used_by"], ["users.id"], name=op.f("fk_change_prompts_used_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_change_prompts")),
    )


def downgrade() -> None:
    op.drop_table("change_prompts")
