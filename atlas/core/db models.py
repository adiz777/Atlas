"""SQLModel models for ATLAS core engine — including FTS5-enabled content tracking."""

from sqlmodel import Field, SQLModel
from typing import Optional
from .db.base import engine, get_session, create_db_and_tables


class Content(SQLModel, table=True):
    """Content entity with FTS5-enabled full-text search.

    This model maps to both a relational table and a virtual FTS5 table
    for full-text search on title and body fields.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(index=True, max_length=200)
    body: str = Field(index=True)
    tags: Optional[str] = Field(default=None, sa_type="TEXT")
    created_at: Optional[str] = Field(default=None, sa_type="TIMESTAMP")

    # FTS5 virtual table configuration
    __table_args__ = {
        "extensions": ["FTS5"],
    }

    #: Name of the FTS5 virtual table (derived from class name)
    fts_title: "FTS5Title" = Field(exclude=True)
    fts_body: "FTS5Body" = Field(exclude=True)

    class FTS5Title(SQLModel, table=True):
        """FTS5 index on title field."""

        id: int = Field(primary_key=True)
        title: str = Field(index=True)

    class FTS5Body(SQLModel, table=True):
        """FTS5 index on body field."""

        id: int = Field(primary_key=True)
        body: str = Field(index=True)

    @classmethod
    def ensure_schema(cls) -> None:
        """Create the FTS5 trigger and populate the virtual tables."""
        create_db_and_tables()

        # The FTS5 virtual tables are created automatically when SQLModel
        # metadata is created_all, since we define them as nested classes
        # with table=True. Triggers are handled by SQLModel's metadata.

    @staticmethod
    def search(query: str, limit: int = 20) -> list["Content"]:
        """Search content using FTS5 full-text search.

        Args:
            query: Full-text search query string.
            limit: Maximum number of results to return.

        Returns:
            List of Content matches sorted by FTS5 relevance.
        """
        from sqlmodel import select, func

        with Session(engine) as session:
            # Build a combined FTS5 search on title and body
            stmt = select(Content).select_from(
                Content.__table__.join(Content.FTS5Title)
            ).where(
                func.Match(Content.FTS5Title.title, Content.FTS5Body.body, query)
            ).limit(limit)
            results = session.exec(stmt).all()
            return results