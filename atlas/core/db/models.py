"""SQLModel models for ATLAS core engine."""

from sqlmodel import Field, SQLModel
from typing import Optional
from datetime import datetime, timezone


class Content(SQLModel, table=True):
    """Content entity for ATLAS core engine.

    Maps to the 'content' relational table. Full-text search is provided
    via a separate FTS5 virtual table and triggers (set up in db.base).
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(index=True, max_length=200)
    body: str = Field(index=True)
    tags: Optional[str] = Field(default=None)
    created_at: Optional[datetime] = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<Content(id={self.id}, title='{self.title}')>"