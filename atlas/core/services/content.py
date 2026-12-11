"""Content service layer for the ATLAS core engine.

This module owns every persistence and query concern for the :class:`Content`
entity. It deliberately contains **no FastAPI imports**: the API layer turns
HTTP requests into calls on this module and translates the domain errors it
raises into HTTP responses. That split keeps the business rules independently
testable and reusable by the desktop, Android and home-server clients.

Full-text search uses the SQLite FTS5 virtual table (``content_fts``), which
is kept in sync with the ``content`` table by triggers. On backends without
FTS5 — or on a SQLite build without the extension — the service falls back to
a portable ``LIKE`` scan over the title and body.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import func, literal_column, or_, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import Session, col, select

from atlas.core.db.models import Content

#: Default number of records returned by a paginated query.
DEFAULT_PAGE_SIZE = 20

#: Largest page a client may request.
MAX_PAGE_SIZE = 100

#: Fields a client may sort by. Anything else is rejected rather than passed
#: through to SQL, so the sort parameter can never influence the query shape.
SORTABLE_FIELDS = ("id", "title", "created_at")

#: Accepted sort directions.
SORT_ORDERS = ("asc", "desc")


class ContentServiceError(Exception):
    """Base class for content domain errors.

    Subclasses carry the HTTP status and machine-readable error code that the
    API layer should surface, so the service can describe its failures
    precisely without knowing anything about HTTP.
    """

    status_code: int = 400
    code: str = "ERR_CONTENT"


class ContentNotFoundError(ContentServiceError):
    """Raised when a content record does not exist."""

    status_code = 404
    code = "ERR_CONTENT_NOT_FOUND"


class InvalidContentError(ContentServiceError):
    """Raised when content data fails validation."""

    status_code = 400
    code = "ERR_INVALID_CONTENT"


class InvalidPageError(ContentServiceError):
    """Raised when a pagination request is out of range."""

    status_code = 400
    code = "ERR_INVALID_PAGE"


class InvalidSortError(ContentServiceError):
    """Raised when an unknown sort field or sort order is requested."""

    status_code = 400
    code = "ERR_INVALID_SORT"


class InvalidFilterError(ContentServiceError):
    """Raised when a filter value cannot be interpreted."""

    status_code = 400
    code = "ERR_INVALID_FILTER"


class EmptySearchQueryError(ContentServiceError):
    """Raised when a search request carries no searchable terms."""

    status_code = 422
    code = "ERR_EMPTY_SEARCH"


@dataclass(frozen=True)
class Page[T]:
    """A single page of results.

    The field names match the pagination contract in
    :mod:`atlas.core.api.versioning` exactly.
    """

    page: int
    per_page: int
    total: int
    items: list[T]


@dataclass(frozen=True)
class ContentStats:
    """Aggregate statistics about the content library."""

    total: int
    tagged: int
    untagged: int
    tags: dict[str, int]


# --- Tag helpers -------------------------------------------------------


def normalize_tags(tags: Iterable[str] | None) -> list[str]:
    """Normalise tags into a sorted, de-duplicated list.

    Commas separate tags in the storage column, so they are stripped from the
    individual values. Tags are lower-cased so filtering is case-insensitive
    without needing a collation.
    """
    if not tags:
        return []

    cleaned: list[str] = []
    for tag in tags:
        value = tag.replace(",", " ").strip().lower()
        value = " ".join(value.split())
        if value:
            cleaned.append(value)

    return sorted(set(cleaned))


def serialize_tags(tags: Iterable[str] | None) -> str | None:
    """Render tags for storage in the comma-separated column.

    Returns ``None`` when there are no tags, so the column stays empty rather
    than holding a meaningless separator.
    """
    normalized = normalize_tags(tags)
    if not normalized:
        return None
    return ",".join(normalized)


def parse_tags(raw: str | None) -> list[str]:
    """Parse the stored comma-separated tag column back into a list."""
    if not raw:
        return []
    return normalize_tags(raw.split(","))


# --- Time helpers ------------------------------------------------------


def to_utc(value: datetime) -> datetime:
    """Normalise ``value`` to an aware UTC datetime.

    SQLModel's ``UTCDateTime`` column type rejects naive datetimes outright
    and converts aware ones to UTC on the way into the database. A client may
    legitimately send a timestamp without an offset, so a naive value is
    interpreted as UTC rather than passed through and rejected.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# --- Query building ----------------------------------------------------


def _validate_page(page: int, per_page: int) -> None:
    """Reject pagination values outside the supported range."""
    if page < 1:
        raise InvalidPageError("page must be 1 or greater")
    if per_page < 1 or per_page > MAX_PAGE_SIZE:
        raise InvalidPageError(f"per_page must be between 1 and {MAX_PAGE_SIZE}")


def _sort_columns(sort: str, order: str) -> list[ColumnElement[Any]]:
    """Return the ordering expressions for a validated sort request."""
    if sort not in SORTABLE_FIELDS:
        raise InvalidSortError(
            f"Cannot sort by '{sort}'. Sortable fields: {', '.join(SORTABLE_FIELDS)}"
        )

    direction = order.strip().lower()
    if direction not in SORT_ORDERS:
        raise InvalidSortError(f"Sort order must be one of: {', '.join(SORT_ORDERS)}")

    if sort == "id":
        expression: ColumnElement[Any] = cast("ColumnElement[Any]", col(Content.id))
    elif sort == "title":
        expression = cast("ColumnElement[Any]", col(Content.title))
    else:
        expression = cast("ColumnElement[Any]", col(Content.created_at))

    if direction == "desc":
        return [expression.desc()]
    return [expression.asc()]


def _escape_like(value: str) -> str:
    """Escape the ``LIKE`` wildcards in ``value``.

    Without this, a tag such as ``100%`` would match every record, because
    ``%`` is a wildcard rather than a literal character.
    """
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _tag_contains(tag: str) -> ColumnElement[bool]:
    """Return a predicate matching an exact tag token.

    The stored column holds a normalised, comma-separated list such as
    ``"maps,offline"``. Padding both sides with commas before comparing means
    the match is token-exact: ``"map"`` does not match the tag ``"maps"``.
    """
    normalized = normalize_tags([tag])
    if not normalized:
        raise InvalidFilterError("tag must contain at least one letter or digit")

    needle = _escape_like(normalized[0])
    padding: ColumnElement[Any] = literal_column("','")
    tags = func.coalesce(col(Content.tags), "")
    wrapped = padding.op("||")(tags).op("||")(padding)
    return func.lower(wrapped).like(f"%,{needle},%", escape="\\")


def _filter_conditions(
    tags: Sequence[str] | None,
    created_after: datetime | None,
    created_before: datetime | None,
) -> list[ColumnElement[bool]]:
    """Build the list of predicates applied to a content query."""
    conditions: list[ColumnElement[bool]] = []

    if tags:
        for tag in tags:
            conditions.append(_tag_contains(tag))

    if created_after is not None:
        conditions.append(col(Content.created_at) >= to_utc(created_after))

    if created_before is not None:
        conditions.append(col(Content.created_at) <= to_utc(created_before))

    return conditions


def _count(session: Session, conditions: Sequence[ColumnElement[bool]]) -> int:
    """Return the number of rows matching ``conditions``."""
    statement = select(func.count(col(Content.id))).where(*conditions)
    return int(session.exec(statement).one())


# --- Public service API ------------------------------------------------


def list_content(
    session: Session,
    *,
    page: int = 1,
    per_page: int = DEFAULT_PAGE_SIZE,
    sort: str = "id",
    order: str = "asc",
    tags: Sequence[str] | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
) -> Page[Content]:
    """Return a filtered, sorted page of content records.

    Args:
        session: Active database session.
        page: 1-based page number.
        per_page: Number of records per page.
        sort: Field to sort by — one of :data:`SORTABLE_FIELDS`.
        order: Sort direction — ``asc`` or ``desc``.
        tags: Tags that every returned record must carry.
        created_after: Only records created at or after this instant.
        created_before: Only records created at or before this instant.

    Raises:
        InvalidPageError: The page or page size is out of range.
        InvalidSortError: The sort field or order is not supported.
        InvalidFilterError: A filter value could not be interpreted.
    """
    _validate_page(page, per_page)
    ordering = _sort_columns(sort, order)
    conditions = _filter_conditions(tags, created_after, created_before)

    total = _count(session, conditions)

    statement = select(Content).where(*conditions).order_by(*ordering)
    statement = statement.offset((page - 1) * per_page).limit(per_page)
    items = list(session.exec(statement).all())

    return Page(page=page, per_page=per_page, total=total, items=items)


def get_content(session: Session, content_id: int) -> Content:
    """Return a single content record.

    Raises:
        ContentNotFoundError: No record with that id exists.
    """
    record = session.get(Content, content_id)
    if record is None:
        raise ContentNotFoundError(f"Content {content_id} not found")
    return record


def create_content(
    session: Session,
    *,
    title: str,
    body: str,
    tags: Sequence[str] | None = None,
) -> Content:
    """Create and persist a new content record.

    Raises:
        InvalidContentError: The title or body is empty.
    """
    cleaned_title = title.strip()
    if not cleaned_title:
        raise InvalidContentError("title must not be empty")
    if not body.strip():
        raise InvalidContentError("body must not be empty")

    record = Content(
        title=cleaned_title,
        body=body,
        tags=serialize_tags(tags),
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def update_content(
    session: Session,
    content_id: int,
    *,
    title: str | None = None,
    body: str | None = None,
    tags: Sequence[str] | None = None,
) -> Content:
    """Apply a partial update to a content record.

    Only the arguments that are not ``None`` are changed, so an omitted field
    keeps its current value.

    Raises:
        ContentNotFoundError: No record with that id exists.
        InvalidContentError: The supplied title or body is empty.
    """
    record = get_content(session, content_id)

    if title is not None:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise InvalidContentError("title must not be empty")
        record.title = cleaned_title

    if body is not None:
        if not body.strip():
            raise InvalidContentError("body must not be empty")
        record.body = body

    if tags is not None:
        record.tags = serialize_tags(tags)

    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def delete_content(session: Session, content_id: int) -> None:
    """Delete a content record.

    The FTS5 ``content_ad`` trigger removes the row from the search index.

    Raises:
        ContentNotFoundError: No record with that id exists.
    """
    record = get_content(session, content_id)
    session.delete(record)
    session.commit()


# --- Full-text search --------------------------------------------------


def _build_fts_match(query: str) -> str:
    """Turn free text into a safe FTS5 ``MATCH`` expression.

    Each term is wrapped in a double-quoted phrase. Quoting makes FTS5
    operators (``*``, ``NEAR``, ``:``, ``^``) literal, so user input can never
    alter the query structure, and terms without any alphanumeric character
    are dropped so the expression always parses.
    """
    # Quote characters are stripped before the terms are extracted: FTS5
    # phrases cannot contain an escaped quote, and the user's own quoting is
    # redundant once every term is quoted individually.
    cleaned = query.replace('"', " ")
    terms = [
        term
        for term in cleaned.split()
        if any(character.isalnum() for character in term)
    ]
    if not terms:
        raise EmptySearchQueryError("Search query must contain at least one term")

    quoted = ['"' + term + '"' for term in terms]
    return " ".join(quoted)


def _is_sqlite(session: Session) -> bool:
    """Whether the session is bound to a SQLite backend."""
    return session.get_bind().dialect.name == "sqlite"


def _fts5_index_exists(session: Session) -> bool:
    """Whether the ``content_fts`` virtual table is present in the database."""
    connection = session.connection()
    result = connection.execute(
        text("SELECT name FROM sqlite_master WHERE type='table' AND name='content_fts'")
    ).fetchone()
    return result is not None


def _load_by_ids(session: Session, ids: Sequence[int]) -> list[Content]:
    """Load content records by id, preserving the order of ``ids``."""
    if not ids:
        return []

    statement = select(Content).where(col(Content.id).in_(list(ids)))
    by_id = {row.id: row for row in session.exec(statement).all()}
    return [by_id[value] for value in ids if value in by_id]


def _search_ids_sqlite(
    session: Session,
    match: str,
    *,
    page: int,
    per_page: int,
) -> tuple[list[int], int]:
    """Search the FTS5 index and return the matching ids and total."""
    connection = session.connection()

    id_sql = text(
        """
        SELECT content_fts.rowid
        FROM content_fts
        JOIN content ON content.id = content_fts.rowid
        WHERE content_fts MATCH :match
        ORDER BY content_fts.rank
        LIMIT :limit OFFSET :offset
        """
    )
    count_sql = text(
        """
        SELECT count(*)
        FROM content_fts
        JOIN content ON content.id = content_fts.rowid
        WHERE content_fts MATCH :match
        """
    )

    params = {
        "match": match,
        "limit": per_page,
        "offset": (page - 1) * per_page,
    }

    ids = [int(row[0]) for row in connection.execute(id_sql, params).fetchall()]
    total = int(connection.execute(count_sql, {"match": match}).scalar_one())
    return ids, total


def _search_ids_fallback(
    session: Session,
    query: str,
    *,
    page: int,
    per_page: int,
) -> tuple[list[int], int]:
    """Search by substring match on backends without FTS5."""
    pattern = f"%{_escape_like(query)}%"
    conditions: list[ColumnElement[bool]] = [
        or_(
            col(Content.title).like(pattern, escape="\\"),
            col(Content.body).like(pattern, escape="\\"),
        )
    ]

    total = _count(session, conditions)

    statement = select(col(Content.id)).where(*conditions)
    statement = statement.offset((page - 1) * per_page).limit(per_page)
    raw_ids = session.exec(statement).all()
    ids = [int(value) for value in raw_ids if value is not None]
    return ids, total


def search_content(
    session: Session,
    query: str,
    *,
    page: int = 1,
    per_page: int = DEFAULT_PAGE_SIZE,
) -> Page[Content]:
    """Full-text search across the content library.

    Args:
        session: Active database session.
        query: Free-text search query.
        page: 1-based page number.
        per_page: Number of records per page.

    Raises:
        InvalidPageError: The page or page size is out of range.
        EmptySearchQueryError: The query holds no searchable terms.
    """
    _validate_page(page, per_page)
    match = _build_fts_match(query)

    if _is_sqlite(session) and _fts5_index_exists(session):
        try:
            ids, total = _search_ids_sqlite(
                session, match, page=page, per_page=per_page
            )
        except OperationalError:
            # A malformed FTS5 expression or a SQLite build without the
            # extension — fall back to a portable substring scan rather than
            # failing the request.
            session.rollback()
            ids, total = _search_ids_fallback(
                session, query, page=page, per_page=per_page
            )
    else:
        ids, total = _search_ids_fallback(session, query, page=page, per_page=per_page)

    return Page(
        page=page,
        per_page=per_page,
        total=total,
        items=_load_by_ids(session, ids),
    )


def content_stats(session: Session) -> ContentStats:
    """Return aggregate statistics about the content library."""
    rows = session.exec(select(col(Content.tags))).all()

    counts: dict[str, int] = {}
    tagged = 0
    for raw in rows:
        tags = parse_tags(raw)
        if not tags:
            continue
        tagged += 1
        for tag in tags:
            counts[tag] = counts.get(tag, 0) + 1

    total = len(rows)
    return ContentStats(
        total=total,
        tagged=tagged,
        untagged=total - tagged,
        tags=dict(sorted(counts.items())),
    )
