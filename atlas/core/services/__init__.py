"""Service layer for the ATLAS core engine.

The service layer owns persistence and domain rules. It is deliberately free
of FastAPI imports so the same logic can be exercised directly from tests,
the desktop client or the Android client without going through HTTP.

Each service module exposes a small set of functions that take an open
:class:`sqlmodel.Session` and raise typed domain errors. The API layer is
responsible for translating those errors into HTTP responses.
"""

from atlas.core.services.content import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    SORT_ORDERS,
    SORTABLE_FIELDS,
    ContentNotFoundError,
    ContentServiceError,
    ContentStats,
    EmptySearchQueryError,
    InvalidContentError,
    InvalidFilterError,
    InvalidPageError,
    InvalidSortError,
    Page,
    content_stats,
    create_content,
    delete_content,
    get_content,
    list_content,
    normalize_tags,
    parse_tags,
    search_content,
    serialize_tags,
    to_utc,
    update_content,
)

__all__ = [
    "DEFAULT_PAGE_SIZE",
    "MAX_PAGE_SIZE",
    "SORTABLE_FIELDS",
    "SORT_ORDERS",
    "ContentNotFoundError",
    "ContentServiceError",
    "ContentStats",
    "EmptySearchQueryError",
    "InvalidContentError",
    "InvalidFilterError",
    "InvalidPageError",
    "InvalidSortError",
    "Page",
    "content_stats",
    "create_content",
    "delete_content",
    "get_content",
    "list_content",
    "normalize_tags",
    "parse_tags",
    "search_content",
    "serialize_tags",
    "to_utc",
    "update_content",
]
