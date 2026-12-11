"""Initial schema: content, users, roles, API keys and token revocations.

Also provisions the SQLite FTS5 virtual table and the triggers that keep it
in sync with the ``content`` table.

Revision ID: 47f279b1d2cb
Revises:
Create Date: 2026-12-11 01:54:25.840656

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "47f279b1d2cb"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    """Whether the migration is running against a SQLite backend."""
    return op.get_bind().dialect.name == "sqlite"


def upgrade() -> None:
    """Create the ATLAS core schema."""
    op.create_table(
        "content",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("tags", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_content_title", "content", ["title"])
    op.create_index("ix_content_body", "content", ["body"])

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=128), nullable=False),
        sa.Column("hashed_password", sa.String(length=256), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_superuser", sa.Boolean(), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("token_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_username", "users", ["username"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_is_active", "users", ["is_active"])

    op.create_table(
        "role_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("granted_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.UniqueConstraint(
            "user_id",
            "role",
            name="uq_role_assignments_user_id_role",
        ),
    )
    op.create_index("ix_role_assignments_user_id", "role_assignments", ["user_id"])
    op.create_index("ix_role_assignments_role", "role_assignments", ["role"])

    op.create_table(
        "api_keys",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("prefix", sa.String(length=32), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )
    op.create_index("ix_api_keys_prefix", "api_keys", ["prefix"])
    op.create_index("ix_api_keys_key_hash", "api_keys", ["key_hash"])
    op.create_index("ix_api_keys_user_id", "api_keys", ["user_id"])
    op.create_index("ix_api_keys_is_active", "api_keys", ["is_active"])

    op.create_table(
        "revoked_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.UniqueConstraint("jti", name="uq_revoked_tokens_jti"),
    )
    op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"])
    op.create_index("ix_revoked_tokens_user_id", "revoked_tokens", ["user_id"])

    if _is_sqlite():
        _create_fts5()


def _create_fts5() -> None:
    """Create the FTS5 virtual table and the sync triggers."""
    op.execute(
        """
        CREATE VIRTUAL TABLE content_fts
        USING fts5(title, body, content='content')
        """
    )
    op.execute(
        """
        CREATE TRIGGER content_ai AFTER INSERT ON content BEGIN
            INSERT INTO content_fts(rowid, title, body)
            VALUES (new.id, new.title, new.body);
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER content_ad AFTER DELETE ON content BEGIN
            INSERT INTO content_fts(content_fts, rowid, title, body)
            VALUES ('delete', old.id, old.title, old.body);
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER content_au AFTER UPDATE ON content BEGIN
            INSERT INTO content_fts(content_fts, rowid, title, body)
            VALUES ('delete', old.id, old.title, old.body);
            INSERT INTO content_fts(rowid, title, body)
            VALUES (new.id, new.title, new.body);
        END;
        """
    )
    op.execute(
        """
        INSERT INTO content_fts(rowid, title, body)
        SELECT id, title, body FROM content
        """
    )


def downgrade() -> None:
    """Drop the ATLAS core schema."""
    if _is_sqlite():
        op.execute("DROP TRIGGER IF EXISTS content_au")
        op.execute("DROP TRIGGER IF EXISTS content_ad")
        op.execute("DROP TRIGGER IF EXISTS content_ai")
        op.execute("DROP TABLE IF EXISTS content_fts")

    op.drop_index("ix_revoked_tokens_user_id", table_name="revoked_tokens")
    op.drop_index("ix_revoked_tokens_jti", table_name="revoked_tokens")
    op.drop_table("revoked_tokens")

    op.drop_index("ix_api_keys_is_active", table_name="api_keys")
    op.drop_index("ix_api_keys_user_id", table_name="api_keys")
    op.drop_index("ix_api_keys_key_hash", table_name="api_keys")
    op.drop_index("ix_api_keys_prefix", table_name="api_keys")
    op.drop_table("api_keys")

    op.drop_index("ix_role_assignments_role", table_name="role_assignments")
    op.drop_index("ix_role_assignments_user_id", table_name="role_assignments")
    op.drop_table("role_assignments")

    op.drop_index("ix_users_is_active", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_content_body", table_name="content")
    op.drop_index("ix_content_title", table_name="content")
    op.drop_table("content")
