"""Add the content_packs table.

Adds the table that backs the T107 content-pack manifest and download
orchestration surface. The migration is **additive**: it creates one new
table and its indexes and touches nothing that already exists, so rolling it
back removes the content-pack catalogue without affecting the content,
user, role, API-key or token-revocation tables.

Revision ID: c4a8f2e1b7d3
Revises: 47f279b1d2cb
Create Date: 2026-12-11 09:12:41.117204

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4a8f2e1b7d3"
down_revision: str | Sequence[str] | None = "47f279b1d2cb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the content_packs table and its indexes."""
    op.create_table(
        "content_packs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("pack_id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("cuisines", sa.String(), nullable=False),
        sa.Column("license", sa.String(length=64), nullable=False),
        sa.Column("license_category", sa.String(length=32), nullable=False),
        sa.Column("attribution_required", sa.Boolean(), nullable=False),
        sa.Column("attribution", sa.String(), nullable=True),
        sa.Column("size_estimate", sa.Integer(), nullable=False),
        sa.Column("size_actual", sa.Integer(), nullable=True),
        sa.Column("download_size", sa.Integer(), nullable=True),
        sa.Column("expected_hash", sa.String(length=80), nullable=False),
        sa.Column("actual_hash", sa.String(length=64), nullable=True),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("source_url", sa.String(), nullable=True),
        sa.Column("install_path", sa.String(), nullable=True),
        sa.Column("installed_version", sa.String(length=64), nullable=True),
        sa.Column("endpoints", sa.String(), nullable=False),
        sa.Column("dependencies", sa.String(), nullable=False),
        sa.Column("release_date", sa.String(length=32), nullable=False),
        sa.Column("confirmed_by", sa.Integer(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("installed_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["confirmed_by"], ["users.id"]),
    )
    op.create_index("ix_content_packs_pack_id", "content_packs", ["pack_id"], unique=True)
    op.create_index("ix_content_packs_name", "content_packs", ["name"])
    op.create_index("ix_content_packs_license", "content_packs", ["license"])
    op.create_index("ix_content_packs_state", "content_packs", ["state"])
    op.create_index("ix_content_packs_confirmed_by", "content_packs", ["confirmed_by"])


def downgrade() -> None:
    """Drop the content_packs table and its indexes."""
    op.drop_index("ix_content_packs_confirmed_by", table_name="content_packs")
    op.drop_index("ix_content_packs_state", table_name="content_packs")
    op.drop_index("ix_content_packs_license", table_name="content_packs")
    op.drop_index("ix_content_packs_name", table_name="content_packs")
    op.drop_index("ix_content_packs_pack_id", table_name="content_packs")
    op.drop_table("content_packs")
