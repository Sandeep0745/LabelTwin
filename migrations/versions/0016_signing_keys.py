"""cryptographic signatures on approvals (ADR-052)

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-09

REVIEW BEFORE COMMITTING (CLAUDE.md §8): use sa.Text() not Text(); boolean defaults sa.false()/sa.true().
Written by hand to match models.SigningKey and the three new Approval columns (no server defaults).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "signing_keys",
        sa.Column("id", sa.String(length=60), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("public_key", sa.String(length=80), nullable=False),
        sa.Column("wrapped_key", sa.String(length=200), nullable=False),
        sa.Column("salt", sa.String(length=60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_signing_keys_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_signing_keys")),
    )
    with op.batch_alter_table("approvals") as batch:
        batch.add_column(sa.Column("signing_key_id", sa.String(length=60), nullable=True))
        batch.add_column(sa.Column("manifest_hash", sa.String(length=80), nullable=True))
        batch.add_column(sa.Column("signature", sa.String(length=120), nullable=True))
        batch.create_foreign_key(
            batch.f("fk_approvals_signing_key_id_signing_keys"),
            "signing_keys",
            ["signing_key_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("approvals") as batch:
        batch.drop_constraint(
            batch.f("fk_approvals_signing_key_id_signing_keys"), type_="foreignkey"
        )
        batch.drop_column("signature")
        batch.drop_column("manifest_hash")
        batch.drop_column("signing_key_id")
    op.drop_table("signing_keys")
