"""Tests for the Alembic migration chain.

The migrations are exercised against a throw-away SQLite database so that a
broken or no-op migration is caught by CI rather than at deploy time.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

REPO_ROOT = Path(__file__).resolve().parents[1]

#: The revision the schema is expected to be at after ``upgrade head``.
#:
#: Keep this in step with ``migrations/versions/`` — the migration chain is
#: linear, so every additive revision becomes the new head.
EXPECTED_HEAD_REVISION = "d5b9c3e2f8a4"

EXPECTED_TABLES = {
    "content",
    "content_packs",
    "cuisine_preferences",
    "users",
    "role_assignments",
    "api_keys",
    "revoked_tokens",
}

#: Columns the T108 update-detection work adds to ``content_packs``.
EXPECTED_CONTENT_PACK_COLUMNS = {
    "installed_hash",
    "enabled",
}


def _run_alembic(database_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the Alembic CLI against ``database_path``."""
    env = dict(os.environ)
    env["ATLAS_DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"
    env["ATLAS_ENV"] = "test"
    env["ATLAS_SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def migrated_database(tmp_path: Path) -> Path:
    """Upgrade a fresh database to ``head`` and return its path."""
    database_path = tmp_path / "migration-test.db"
    result = _run_alembic(database_path, "upgrade", "head")
    assert result.returncode == 0, result.stderr
    return database_path


def test_upgrade_head_creates_all_tables(migrated_database: Path) -> None:
    """Upgrading to head creates every table the application relies on."""
    engine = create_engine(f"sqlite:///{migrated_database.as_posix()}")
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert EXPECTED_TABLES.issubset(tables)


def test_upgrade_head_creates_fts5_virtual_table(migrated_database: Path) -> None:
    """The migration provisions the FTS5 virtual table and its triggers."""
    engine = create_engine(f"sqlite:///{migrated_database.as_posix()}")
    try:
        with engine.connect() as conn:
            fts = conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE name = 'content_fts'"
            ).fetchone()
            triggers = conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='trigger'"
            ).fetchall()
    finally:
        engine.dispose()

    assert fts is not None
    trigger_names = {row[0] for row in triggers}
    assert {"content_ai", "content_ad", "content_au"}.issubset(trigger_names)


def test_migrated_schema_has_required_indexes(migrated_database: Path) -> None:
    """Unique lookup columns are indexed by the migration."""
    engine = create_engine(f"sqlite:///{migrated_database.as_posix()}")
    try:
        inspector = inspect(engine)
        user_indexes = {
            tuple(index["column_names"]) for index in inspector.get_indexes("users")
        }
        api_key_indexes = {
            tuple(index["column_names"]) for index in inspector.get_indexes("api_keys")
        }
        pack_indexes = {
            tuple(index["column_names"])
            for index in inspector.get_indexes("content_packs")
        }
    finally:
        engine.dispose()

    assert ("username",) in user_indexes
    assert ("email",) in user_indexes
    assert ("prefix",) in api_key_indexes
    assert ("key_hash",) in api_key_indexes
    assert ("pack_id",) in pack_indexes
    assert ("state",) in pack_indexes
    assert ("enabled",) in pack_indexes


def test_migrated_schema_has_the_update_tracking_columns(
    migrated_database: Path,
) -> None:
    """The T108 columns exist on content_packs after the migration."""
    engine = create_engine(f"sqlite:///{migrated_database.as_posix()}")
    try:
        inspector = inspect(engine)
        columns = {column["name"] for column in inspector.get_columns("content_packs")}
        preference_columns = {
            column["name"] for column in inspector.get_columns("cuisine_preferences")
        }
    finally:
        engine.dispose()

    assert EXPECTED_CONTENT_PACK_COLUMNS.issubset(columns)
    assert {"cuisine", "enabled", "updated_at"}.issubset(preference_columns)


def test_downgrade_one_revision_removes_the_t108_additions(tmp_path: Path) -> None:
    """Rolling the T108 revision back removes only what it added."""
    database_path = tmp_path / "downgrade-one-test.db"

    upgrade = _run_alembic(database_path, "upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr

    downgrade = _run_alembic(database_path, "downgrade", "-1")
    assert downgrade.returncode == 0, downgrade.stderr

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        columns = {column["name"] for column in inspector.get_columns("content_packs")}
    finally:
        engine.dispose()

    assert "cuisine_preferences" not in tables
    assert "content_packs" in tables
    assert not EXPECTED_CONTENT_PACK_COLUMNS & columns

    # The revision can be re-applied cleanly.
    re_upgrade = _run_alembic(database_path, "upgrade", "head")
    assert re_upgrade.returncode == 0, re_upgrade.stderr


def test_downgrade_removes_everything(tmp_path: Path) -> None:
    """Downgrading back to base removes the schema it created."""
    database_path = tmp_path / "downgrade-test.db"

    upgrade = _run_alembic(database_path, "upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr

    downgrade = _run_alembic(database_path, "downgrade", "base")
    assert downgrade.returncode == 0, downgrade.stderr

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert EXPECTED_TABLES.isdisjoint(tables)
    assert "content_fts" not in tables


def test_migration_has_no_noop_upgrade() -> None:
    """The initial revision must contain real DDL, not a placeholder."""
    source = (
        REPO_ROOT / "migrations" / "versions" / "47f279b1d2cb_initial_schema.py"
    ).read_text(encoding="utf-8")

    assert "op.create_table" in source
    assert "content_fts" in source
    assert "pass\n" not in source


def test_current_revision_is_head(migrated_database: Path) -> None:
    """After upgrading, Alembic records the head revision."""
    engine = create_engine(f"sqlite:///{migrated_database.as_posix()}")
    try:
        with engine.connect() as conn:
            revision = conn.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).fetchone()
    finally:
        engine.dispose()

    assert revision is not None
    assert revision[0] == EXPECTED_HEAD_REVISION


def test_migration_chain_has_a_single_head() -> None:
    """The chain is linear — a branched history would leave databases behind."""
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    script = ScriptDirectory.from_config(config)

    heads = script.get_heads()
    assert heads == [EXPECTED_HEAD_REVISION], heads


def test_fresh_database_has_no_application_rows(migrated_database: Path) -> None:
    """A freshly migrated database contains no seeded data."""
    engine = create_engine(f"sqlite:///{migrated_database.as_posix()}")
    try:
        with engine.connect() as conn:
            count = conn.exec_driver_sql("SELECT count(*) FROM users").fetchone()
    finally:
        engine.dispose()

    assert count is not None
    assert count[0] == 0
    assert text("SELECT 1") is not None
