"""agent runs (FR-76, ADR-045)

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-08

REVIEW BEFORE COMMITTING (CLAUDE.md §8): use sa.Text() not Text(); boolean defaults sa.false()/sa.true().
Written by hand to match models.AgentRun (no booleans; JSON variant uses sa.Text()).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "agent_runs",
        sa.Column("id", sa.String(length=60), nullable=False),
        sa.Column("request_text", sa.Text(), nullable=False),
        sa.Column("wish_text", sa.Text(), nullable=False),
        sa.Column("stage", sa.String(length=30), nullable=False),
        sa.Column("steps_json", JSON, nullable=False),
        sa.Column("revisions_json", JSON, nullable=False),
        sa.Column("change_prompt_id", sa.String(length=60), nullable=True),
        sa.Column("change_id", sa.String(length=40), nullable=True),
        sa.Column("layout_suggestion_id", sa.String(length=60), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_agent_runs_created_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_runs")),
    )


def downgrade() -> None:
    op.drop_table("agent_runs")
