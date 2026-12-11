"""Tests for the SQLite FTS5 full-text search integration."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlmodel import Session, select

from atlas.core.db import base as db_base
from atlas.core.db.models import Content


def _query(sql: str) -> list[str]:
    """Run a raw SQL query against the engine and return the first column."""
    with db_base.engine.connect() as conn:
        rows = conn.exec_driver_sql(sql).fetchall()
    return [str(row[0]) for row in rows]


@pytest.fixture
def content_rows(db_session: Session) -> list[Content]:
    """Insert a small corpus of content rows for the search tests."""
    rows = [
        Content(title="Offline maps", body="Vector tiles and PMTiles for offline use"),
        Content(title="Local search", body="SQLite FTS5 powers the full text index"),
        Content(
            title="Sync engine", body="Conflict resolution for device synchronisation"
        ),
    ]
    for row in rows:
        db_session.add(row)
    db_session.commit()
    return rows


def test_fts5_virtual_table_exists() -> None:
    """The FTS5 virtual table is created alongside the schema."""
    tables = _query("SELECT name FROM sqlite_master WHERE name = 'content_fts'")
    assert tables == ["content_fts"]


def test_fts5_index_is_populated_on_insert(
    db_session: Session, content_rows: list[Content]
) -> None:
    """Inserting content rows populates the FTS5 index."""
    count = int(_query("SELECT count(*) FROM content_fts")[0])
    assert count >= 3


def test_fts5_matches_on_title(
    db_session: Session, content_rows: list[Content]
) -> None:
    """The index supports matching against the title column."""
    hits = _query("SELECT title FROM content_fts WHERE content_fts MATCH 'maps'")
    assert any("Offline maps" in hit for hit in hits)


def test_fts5_matches_on_body(db_session: Session, content_rows: list[Content]) -> None:
    """The index supports matching against the body column."""
    hits = _query("SELECT title FROM content_fts WHERE content_fts MATCH 'FTS5'")
    assert any("Local search" in hit for hit in hits)


def test_fts5_no_match_returns_no_rows(
    db_session: Session, content_rows: list[Content]
) -> None:
    """A term that does not occur produces no hits."""
    hits = _query(
        "SELECT title FROM content_fts WHERE content_fts MATCH 'zzzznotpresentzzzz'"
    )
    assert hits == []


def test_fts5_trigger_removes_deleted_content(
    db_session: Session, content_rows: list[Content]
) -> None:
    """Deleting a content row removes it from the search index."""
    target = content_rows[0]
    db_session.delete(target)
    db_session.commit()

    hits = _query("SELECT title FROM content_fts WHERE content_fts MATCH 'maps'")
    assert not any("Offline maps" in hit for hit in hits)


def test_fts5_trigger_updates_changed_content(
    db_session: Session, content_rows: list[Content]
) -> None:
    """Updating a content row refreshes its index entry."""
    target = content_rows[0]
    target.title = "Renamed maps"
    db_session.add(target)
    db_session.commit()

    assert _query("SELECT title FROM content_fts WHERE content_fts MATCH 'maps'")
    old_hits = _query(
        "SELECT title FROM content_fts WHERE content_fts MATCH '\"Offline maps\"'"
    )
    assert not any("Offline maps" in hit for hit in old_hits)


def test_fts5_setup_is_idempotent() -> None:
    """Re-running the FTS5 setup does not raise or duplicate objects."""
    db_base._setup_fts5(db_base.engine)
    db_base._setup_fts5(db_base.engine)

    triggers = _query(
        "SELECT name FROM sqlite_master WHERE type='trigger' AND name='content_ai'"
    )
    assert triggers == ["content_ai"]


def test_content_model_round_trip(db_session: Session) -> None:
    """Content rows persist and are readable through the ORM."""
    row = Content(title="Round trip", body="Persisted body")
    db_session.add(row)
    db_session.commit()
    db_session.refresh(row)

    fetched = db_session.exec(select(Content).where(Content.id == row.id)).first()
    assert fetched is not None
    assert fetched.title == "Round trip"
    assert fetched.created_at is not None


def test_fts5_rebuild_is_consistent(db_session: Session) -> None:
    """The FTS index can be rebuilt from the relational table."""
    db_session.add(Content(title="Rebuild me", body="Full rebuild check"))
    db_session.commit()

    with db_base.engine.connect() as conn:
        conn.exec_driver_sql("INSERT INTO content_fts(content_fts) VALUES('rebuild')")
        conn.commit()

    hits = _query("SELECT title FROM content_fts WHERE content_fts MATCH 'rebuild'")
    assert any("Rebuild me" in hit for hit in hits)


def test_text_sqlalchemy_text_is_bound() -> None:
    """The raw helper returns plain Python values, not SQLAlchemy rows."""
    result = _query("SELECT 1")
    assert result == ["1"]
    assert text("SELECT 1") is not None
