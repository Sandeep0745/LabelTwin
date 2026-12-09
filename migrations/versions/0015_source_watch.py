"""regulation watch runs and alerts (FR-77, ADR-046)

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-08

REVIEW BEFORE COMMITTING (CLAUDE.md §8): use sa.Text() not Text(); boolean defaults sa.false()/sa.true().
Written by hand to match models.WatchRun and models.SourceAlert (no server defaults).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "watch_runs",
        sa.Column("id", sa.String(length=60), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("online", sa.Boolean(), nullable=False),
        sa.Column("results_json", JSON, nullable=False),
        sa.Column("alerts_raised", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_watch_runs")),
    )
    op.create_table(
        "source_alerts",
        sa.Column("id", sa.String(length=60), nullable=False),
        sa.Column("source", sa.String(length=80), nullable=False),
        sa.Column("version", sa.String(length=120), nullable=False),
        sa.Column("provenance", sa.String(length=40), nullable=False),
        sa.Column("verdict", sa.String(length=30), nullable=False),
        sa.Column("cited_sha256", sa.String(length=80), nullable=False),
        sa.Column("compared_sha256", sa.String(length=80), nullable=False),
        sa.Column("clauses_json", JSON, nullable=False),
        sa.Column("rules_json", JSON, nullable=False),
        sa.Column("labels_json", JSON, nullable=False),
        sa.Column("raised_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_by", sa.String(length=64), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["acknowledged_by"], ["users.id"], name=op.f("fk_source_alerts_acknowledged_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_alerts")),
    )


def downgrade() -> None:
    op.drop_table("source_alerts")
    op.drop_table("watch_runs")
