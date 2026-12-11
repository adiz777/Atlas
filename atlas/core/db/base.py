"""Database configuration — SQLModel, SQLite with FTS5, and Alembic integration.

The engine is created from :func:`atlas.core.config.get_settings` so that the
database location is configurable via ``ATLAS_DATABASE_URL`` without editing
source. FTS5 setup is applied only for SQLite backends; other backends are
expected to provide their own full-text indexing.
"""

from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, create_engine

from atlas.core.config import get_settings
from atlas.core.db import models as _models  # noqa: F401 - registers model metadata

# Re-export SQLModel.metadata for Alembic target_metadata
metadata = SQLModel.metadata


def _build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine appropriate for the configured backend."""
    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        # SQLite connections are not safe to share across threads by default.
        connect_args["check_same_thread"] = False

    return create_engine(
        database_url, echo=False, future=True, connect_args=connect_args
    )


settings = get_settings()

# Database path (configurable via environment variable)
DATABASE_URL = settings.database_url

engine = _build_engine(DATABASE_URL)


def get_session() -> Generator[Session, None, None]:
    """Dependency-injected SQLModel session yield."""
    with Session(engine) as session:
        yield session


def create_db_and_tables() -> None:
    """Create all tables defined in SQLModel metadata (development only).

    In production, use Alembic migrations. After creating tables, this
    function also sets up the FTS5 virtual table and trigger for Content.
    """
    SQLModel.metadata.create_all(engine)

    # Set up FTS5 virtual table and trigger for Content.full_text_search
    _setup_fts5(engine)


def _setup_fts5(target_engine: Engine | None = None) -> None:
    """Create the FTS5 virtual table and sync triggers for Content.

    The setup is idempotent: if the virtual table already exists, the
    function returns without modifying the schema. Only SQLite supports the
    FTS5 extension used here, so other backends are skipped.
    """
    active_engine = target_engine or engine

    if active_engine.dialect.name != "sqlite":
        return

    with active_engine.connect() as conn:
        # Check if FTS5 is already set up
        result = conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='content_fts'"
        ).fetchone()

        if result:
            return  # Already configured

        # Create the FTS5 virtual table (content table already exists from create_all)
        conn.exec_driver_sql(
            """
            CREATE VIRTUAL TABLE content_fts USING fts5(title, body, content='content');
            """
        )

        # Create AFTER INSERT trigger (content table already exists from create_all)
        conn.exec_driver_sql(
            """
            CREATE TRIGGER content_ai AFTER INSERT ON content BEGIN
                INSERT INTO content_fts(rowid, title, body)
                VALUES (new.id, new.title, new.body);
            END;
            """
        )

        # Create AFTER DELETE trigger
        conn.exec_driver_sql(
            """
            CREATE TRIGGER content_ad AFTER DELETE ON content BEGIN
                INSERT INTO content_fts(content_fts, rowid, title, body)
                VALUES ('delete', old.id, old.title, old.body);
            END;
            """
        )

        # Create AFTER UPDATE trigger
        conn.exec_driver_sql(
            """
            CREATE TRIGGER content_au AFTER UPDATE ON content BEGIN
                INSERT INTO content_fts(content_fts, rowid, title, body)
                VALUES ('delete', old.id, old.title, old.body);
                INSERT INTO content_fts(rowid, title, body)
                VALUES (new.id, new.title, new.body);
            END;
            """
        )

        # Populate the FTS5 table from existing Content rows (after triggers are created)
        conn.exec_driver_sql(
            """
            INSERT INTO content_fts(rowid, title, body)
            SELECT id, title, body FROM content;
            """
        )


def reset_engine() -> None:
    """Rebuild the engine from the current environment settings.

    Used by tests that point ``ATLAS_DATABASE_URL`` at a temporary database.
    """
    global engine, DATABASE_URL, settings

    settings = get_settings()
    DATABASE_URL = settings.database_url
    engine = _build_engine(DATABASE_URL)
    os.environ.setdefault("ATLAS_DATABASE_URL", DATABASE_URL)
