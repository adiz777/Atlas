"""Database configuration - SQLModel, SQLite with FTS5, and Alembic integration."""

import os
from datetime import datetime, timezone
from sqlmodel import SQLModel, create_engine, Session
from typing import Generator

from atlas.core.db.models import Content  # noqa: F401 - registers Content model metadata

# Re-export SQLModel.metadata for Alembic target_metadata
metadata = SQLModel.metadata

# Database path (configurable via environment variable)
DATABASE_URL = os.getenv(
    "ATLAS_DATABASE_URL",
    "sqlite:///atlas.db",
)

engine = create_engine(
    DATABASE_URL,
    echo=False,
    future=True,
)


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
    _setup_fts5()


def _setup_fts5() -> None:
    """Create FTS5 virtual table and AFTER INSERT/DELETE/UPDATE trigger for Content."""
    if not os.path.exists("atlas.db"):
        return

    with engine.connect() as conn:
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