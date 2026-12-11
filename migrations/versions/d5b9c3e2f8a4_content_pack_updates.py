"""Add content-pack update tracking and per-cuisine preferences.

Backs the T108 content-pack update detection and start-up integrity
verification surface:

* ``content_packs.installed_hash`` — the digest of the archive that is
  actually installed. It is kept separate from ``expected_hash`` (the digest
  of the version currently on offer) so that registering a newer manifest
  does not change what the installed files have to match.
* ``content_packs.enabled`` — the denormalised enablement of a pack, derived
  from the user's per-cuisine preferences.
* ``cuisine_preferences`` — the user's per-cuisine enable/disable choice.

The migration is **additive**: it adds two columns, one index and one new
table, and touches no existing column's meaning, so rolling it back removes
the T108 additions without affecting the content, user, role, API-key,
token-revocation or content-pack tables.

Revision ID: d5b9c3e2f8a4
Revises: c4a8f2e1b7d3
Create Date: 2026-12-11 14:38:19.402117

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d5b9c3e2f8a4"
down_revision: str | Sequence[str] | None = "c4a8f2e1b7d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the update-tracking columns and the cuisine preference table."""
    op.add_column(
        "content_packs",
        sa.Column("installed_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "content_packs",
        sa.Column(
            "enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("1"),
        ),
    )
    op.create_index("ix_content_packs_enabled", "content_packs", ["enabled"])

    op.create_table(
        "cuisine_preferences",
        sa.Column("cuisine", sa.String(length=64), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    """Remove the update-tracking columns and the cuisine preference table."""
    op.drop_table("cuisine_preferences")
    op.drop_index("ix_content_packs_enabled", table_name="content_packs")
    op.drop_column("content_packs", "enabled")
    op.drop_column("content_packs", "installed_hash")
