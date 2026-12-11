"""Shared content API implementation for the versioned ATLAS endpoints.

This module holds the wire contracts (request/response schemas) and the route
handlers for the content CRUD surface. Both ``/api/v1/content`` and
``/api/v2/content`` are built from :func:`build_content_router` so that the
two versions cannot drift apart by accident — the version policy in
:mod:`atlas.core.api.versioning` only permits **additions** in v2, never
silent changes to a v1 response.

All persistence and query behaviour lives in
:mod:`atlas.core.services.content`; this module only translates HTTP into
service calls and service results into HTTP.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Self

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlmodel import Session

from atlas.core.api.errors import ApiError
from atlas.core.db.base import get_session
from atlas.core.db.models import Content
from atlas.core.security.dependencies import UserRole, with_scopes
from atlas.core.security.schemas import UserSummary
from atlas.core.services import content as content_service

#: Fields a client may request through the ``fields`` query parameter.
CONTENT_FIELDS: tuple[str, ...] = ("id", "title", "body", "tags", "created_at")

#: Maximum length of a content title. Matches the ``content.title`` column.
MAX_TITLE_LENGTH = 200

#: Maximum length of a content body, in characters.
MAX_BODY_LENGTH = 1_000_000

#: Maximum number of tags attached to a single content record.
MAX_TAGS = 50

#: Maximum length of an individual tag.
MAX_TAG_LENGTH = 64


def _validate_tag_values(tags: list[str] | None) -> list[str] | None:
    """Reject empty or oversized tag entries.

    Normalisation (lower-casing, de-duplication, sorting) happens in the
    service layer; this check only rejects input that cannot be normalised
    into a meaningful tag.
    """
    if tags is None:
        return None

    for tag in tags:
        value = tag.strip()
        if not value:
            raise ValueError("tags must not contain empty values")
        if len(value) > MAX_TAG_LENGTH:
            raise ValueError(f"each tag must be at most {MAX_TAG_LENGTH} characters")

    return tags


class ContentCreateRequest(BaseModel):
    """Request body for creating a content record."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=MAX_TITLE_LENGTH,
        description="Short human-readable title",
    )
    body: str = Field(
        ...,
        min_length=1,
        max_length=MAX_BODY_LENGTH,
        description="Full content text",
    )
    tags: list[str] = Field(
        default_factory=list,
        max_length=MAX_TAGS,
        description="Tags attached to the record",
    )

    @field_validator("tags")
    @classmethod
    def _check_tags(cls, tags: list[str] | None) -> list[str] | None:
        """Reject blank or oversized tags before they reach the service."""
        return _validate_tag_values(tags)


class ContentUpdateRequest(BaseModel):
    """Request body for a partial content update.

    Omitted fields keep their current value. An explicit ``tags`` list
    replaces the existing tags, so an empty list clears them.
    """

    title: str | None = Field(
        None,
        min_length=1,
        max_length=MAX_TITLE_LENGTH,
        description="Replacement title",
    )
    body: str | None = Field(
        None,
        min_length=1,
        max_length=MAX_BODY_LENGTH,
        description="Replacement body",
    )
    tags: list[str] | None = Field(
        None,
        max_length=MAX_TAGS,
        description="Replacement tag list — an empty list clears the tags",
    )

    @field_validator("tags")
    @classmethod
    def _check_tags(cls, tags: list[str] | None) -> list[str] | None:
        """Reject blank or oversized tags before they reach the service."""
        return _validate_tag_values(tags)

    @model_validator(mode="after")
    def _require_at_least_one_field(self) -> Self:
        """Reject an update body that would change nothing."""
        if self.title is None and self.body is None and self.tags is None:
            raise ValueError(
                "at least one of 'title', 'body' or 'tags' must be supplied"
            )
        return self


class ContentResponse(BaseModel):
    """A content record.

    Every field is optional because the ``fields`` query parameter may select
    a subset of them. Fields that were not selected are **absent** from the
    response body rather than being reported as ``null``.
    """

    id: int | None = Field(None, description="Database primary key")
    title: str | None = Field(None, description="Content title")
    body: str | None = Field(None, description="Content body")
    tags: list[str] | None = Field(None, description="Normalised, sorted tags")
    created_at: datetime | None = Field(None, description="Creation timestamp")


class ContentPageResponse(BaseModel):
    """A page of content records.

    The field names match the pagination contract in
    :mod:`atlas.core.api.versioning` exactly.
    """

    page: int = Field(..., description="1-based page number")
    per_page: int = Field(..., description="Number of records per page")
    total: int = Field(..., description="Total number of matching records")
    items: list[ContentResponse] = Field(..., description="Records on this page")


class ContentStatsResponse(BaseModel):
    """Aggregate statistics about the content library."""

    total: int = Field(..., description="Total number of content records")
    tagged: int = Field(..., description="Number of records carrying tags")
    untagged: int = Field(..., description="Number of records without tags")
    tags: dict[str, int] = Field(
        ..., description="Tag name to number of records carrying that tag"
    )


class ContentTagResponse(BaseModel):
    """A single tag and the number of records carrying it."""

    name: str = Field(..., description="Normalised tag name")
    count: int = Field(..., description="Number of records carrying the tag")


class ContentTagListResponse(BaseModel):
    """The tags present in the content library."""

    total: int = Field(..., description="Number of distinct tags")
    tags: list[ContentTagResponse] = Field(
        ..., description="Tags ordered by descending usage"
    )


def _parse_fields(fields: str | None) -> set[str] | None:
    """Validate the ``fields`` query parameter and return the selection.

    Returns ``None`` when no selection was requested, meaning every field is
    returned.

    Raises:
        ApiError: The parameter names no field, or names an unknown field.
    """
    if fields is None:
        return None

    requested = [item.strip() for item in fields.split(",") if item.strip()]
    if not requested:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "ERR_INVALID_FIELD_SELECTION",
            "The 'fields' parameter must name at least one field",
        )

    unknown = [name for name in requested if name not in CONTENT_FIELDS]
    if unknown:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "ERR_INVALID_FIELD_SELECTION",
            (
                f"Unknown field(s): {', '.join(unknown)}. "
                f"Available fields: {', '.join(CONTENT_FIELDS)}"
            ),
        )

    return set(requested)


def _select_fields(
    payload: dict[str, Any], selected: set[str] | None
) -> dict[str, Any]:
    """Restrict ``payload`` to the selected fields."""
    if selected is None:
        return payload
    return {key: value for key, value in payload.items() if key in selected}


def _content_to_response(record: Content, selected: set[str] | None) -> ContentResponse:
    """Convert a stored record into its wire representation."""
    payload: dict[str, Any] = {
        "id": record.id,
        "title": record.title,
        "body": record.body,
        "tags": content_service.parse_tags(record.tags),
        "created_at": record.created_at,
    }
    return ContentResponse.model_validate(_select_fields(payload, selected))


def _page_to_response(
    page: content_service.Page[Content], selected: set[str] | None
) -> ContentPageResponse:
    """Convert a service page into its wire representation."""
    return ContentPageResponse(
        page=page.page,
        per_page=page.per_page,
        total=page.total,
        items=[_content_to_response(record, selected) for record in page.items],
    )


def build_content_router(
    api_version: str,
    *,
    include_extras: bool = False,
) -> APIRouter:
    """Build the content router for one API version.

    Args:
        api_version: The version label used in the OpenAPI tags.
        include_extras: When true, the router also exposes the v2-only
            ``/content/stats`` and ``/content/tags`` endpoints. The version
            policy allows v2 to *add* endpoints but never to change an
            existing one.

    Returns:
        An :class:`fastapi.APIRouter` serving the content CRUD surface.
    """
    router = APIRouter(tags=[f"content {api_version}"])

    @router.get(
        "/content",
        response_model=ContentPageResponse,
        response_model_exclude_unset=True,
        summary="List content records",
        description=(
            "Return a filtered, sorted page of content records. Reads are "
            "public so that the library can be browsed without a session."
        ),
    )
    async def list_content_endpoint(
        session: Session = Depends(get_session),
        page: int = Query(1, ge=1, description="1-based page number"),
        per_page: int = Query(
            content_service.DEFAULT_PAGE_SIZE,
            ge=1,
            le=content_service.MAX_PAGE_SIZE,
            description="Number of records per page",
        ),
        sort: str = Query(
            "id",
            description=(
                "Field to sort by — one of "
                f"{', '.join(content_service.SORTABLE_FIELDS)}"
            ),
        ),
        order: str = Query("asc", description="Sort direction — asc or desc"),
        tag: list[str] | None = Query(
            None, description="Only records carrying this tag (repeatable)"
        ),
        created_after: datetime | None = Query(
            None, description="Only records created at or after this instant"
        ),
        created_before: datetime | None = Query(
            None, description="Only records created at or before this instant"
        ),
        fields: str | None = Query(
            None,
            description=(
                "Comma-separated list of fields to return — "
                f"{', '.join(CONTENT_FIELDS)}"
            ),
        ),
    ) -> ContentPageResponse:
        """Return a page of content records."""
        selected = _parse_fields(fields)
        result = content_service.list_content(
            session,
            page=page,
            per_page=per_page,
            sort=sort,
            order=order,
            tags=tag,
            created_after=created_after,
            created_before=created_before,
        )
        return _page_to_response(result, selected)

    @router.get(
        "/content/search",
        response_model=ContentPageResponse,
        response_model_exclude_unset=True,
        summary="Search content",
        description=(
            "Full-text search across the content library, backed by the "
            "SQLite FTS5 index and its synchronisation triggers."
        ),
    )
    async def search_content_endpoint(
        q: str = Query(..., min_length=1, description="Full-text search query"),
        session: Session = Depends(get_session),
        page: int = Query(1, ge=1, description="1-based page number"),
        per_page: int = Query(
            content_service.DEFAULT_PAGE_SIZE,
            ge=1,
            le=content_service.MAX_PAGE_SIZE,
            description="Number of records per page",
        ),
        fields: str | None = Query(
            None,
            description=(
                "Comma-separated list of fields to return — "
                f"{', '.join(CONTENT_FIELDS)}"
            ),
        ),
    ) -> ContentPageResponse:
        """Return a page of content records matching a full-text query."""
        selected = _parse_fields(fields)
        result = content_service.search_content(
            session, q, page=page, per_page=per_page
        )
        return _page_to_response(result, selected)

    if include_extras:

        @router.get(
            "/content/stats",
            response_model=ContentStatsResponse,
            summary="Content library statistics",
            description="Return aggregate statistics about the content library.",
        )
        async def content_stats_endpoint(
            session: Session = Depends(get_session),
        ) -> ContentStatsResponse:
            """Return aggregate statistics about the content library."""
            stats = content_service.content_stats(session)
            return ContentStatsResponse(
                total=stats.total,
                tagged=stats.tagged,
                untagged=stats.untagged,
                tags=stats.tags,
            )

        @router.get(
            "/content/tags",
            response_model=ContentTagListResponse,
            summary="List content tags",
            description="Return every tag in the library with its usage count.",
        )
        async def content_tags_endpoint(
            session: Session = Depends(get_session),
        ) -> ContentTagListResponse:
            """Return every tag in the library with its usage count."""
            stats = content_service.content_stats(session)
            ordered = sorted(stats.tags.items(), key=lambda item: (-item[1], item[0]))
            return ContentTagListResponse(
                total=len(ordered),
                tags=[
                    ContentTagResponse(name=name, count=count)
                    for name, count in ordered
                ],
            )

    @router.get(
        "/content/{content_id}",
        response_model=ContentResponse,
        response_model_exclude_unset=True,
        summary="Get a content record",
        description="Return a single content record by its identifier.",
    )
    async def get_content_endpoint(
        content_id: int,
        session: Session = Depends(get_session),
        fields: str | None = Query(
            None,
            description=(
                "Comma-separated list of fields to return — "
                f"{', '.join(CONTENT_FIELDS)}"
            ),
        ),
    ) -> ContentResponse:
        """Return a single content record."""
        selected = _parse_fields(fields)
        record = content_service.get_content(session, content_id)
        return _content_to_response(record, selected)

    @router.post(
        "/content",
        response_model=ContentResponse,
        response_model_exclude_unset=True,
        status_code=status.HTTP_201_CREATED,
        summary="Create a content record",
        description="Create a new content record. Requires authentication.",
    )
    async def create_content_endpoint(
        payload: ContentCreateRequest,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        fields: str | None = Query(
            None,
            description=(
                "Comma-separated list of fields to return — "
                f"{', '.join(CONTENT_FIELDS)}"
            ),
        ),
    ) -> ContentResponse:
        """Create a new content record."""
        selected = _parse_fields(fields)
        record = content_service.create_content(
            session,
            title=payload.title,
            body=payload.body,
            tags=payload.tags,
        )
        return _content_to_response(record, selected)

    @router.patch(
        "/content/{content_id}",
        response_model=ContentResponse,
        response_model_exclude_unset=True,
        summary="Update a content record",
        description=(
            "Apply a partial update to a content record. Requires authentication."
        ),
    )
    async def update_content_endpoint(
        content_id: int,
        payload: ContentUpdateRequest,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        fields: str | None = Query(
            None,
            description=(
                "Comma-separated list of fields to return — "
                f"{', '.join(CONTENT_FIELDS)}"
            ),
        ),
    ) -> ContentResponse:
        """Apply a partial update to a content record."""
        selected = _parse_fields(fields)
        record = content_service.update_content(
            session,
            content_id,
            title=payload.title,
            body=payload.body,
            tags=payload.tags,
        )
        return _content_to_response(record, selected)

    @router.delete(
        "/content/{content_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        response_class=Response,
        summary="Delete a content record",
        description="Delete a content record. Requires authentication.",
    )
    async def delete_content_endpoint(
        content_id: int,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> Response:
        """Delete a content record."""
        content_service.delete_content(session, content_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router


__all__ = [
    "CONTENT_FIELDS",
    "ContentCreateRequest",
    "ContentPageResponse",
    "ContentResponse",
    "ContentStatsResponse",
    "ContentTagListResponse",
    "ContentTagResponse",
    "ContentUpdateRequest",
    "build_content_router",
]
