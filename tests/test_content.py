"""Tests for the ATLAS content service layer and content CRUD API (T106).

The suite is split in two halves:

* **Service tests** exercise :mod:`atlas.core.services.content` directly,
  without going through HTTP. They prove the business rules are usable by
  non-HTTP clients (desktop, Android, home server) and that the domain
  errors are raised rather than leaked as framework exceptions.
* **API tests** exercise the versioned HTTP surface and prove the contract
  in :mod:`atlas.core.api.versioning` is honoured: the error envelope, the
  pagination envelope, the sorting parameters and the field selection.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from atlas.core.services import content as content_service
from atlas.core.services.content import (
    ContentNotFoundError,
    EmptySearchQueryError,
    InvalidContentError,
    InvalidFilterError,
    InvalidPageError,
    InvalidSortError,
)

# --- Helpers -------------------------------------------------------------


def _make_content(
    session: Session,
    title: str,
    body: str = "body text",
    tags: list[str] | None = None,
) -> content_service.Content:
    """Create a content record through the service layer."""
    return content_service.create_content(session, title=title, body=body, tags=tags)


def _assert_error_envelope(response, status_code: int, code: str) -> dict[str, Any]:
    """Assert the response carries the ATLAS error envelope."""
    assert response.status_code == status_code, response.text
    body: dict[str, Any] = response.json()
    assert set(body) == {"error"}, body
    assert set(body["error"]) == {"code", "message"}, body
    assert body["error"]["code"] == code, body
    assert isinstance(body["error"]["message"], str), body
    return body


# --- Service: tag helpers ------------------------------------------------


class TestTagHelpers:
    """Tag normalisation, serialisation and parsing."""

    def test_normalize_tags_lowercases_deduplicates_and_sorts(self) -> None:
        assert content_service.normalize_tags(["Maps", "maps", "Offline"]) == [
            "maps",
            "offline",
        ]

    def test_normalize_tags_replaces_commas_and_collapses_whitespace(self) -> None:
        assert content_service.normalize_tags(["  web,  maps "]) == ["web maps"]

    def test_normalize_tags_drops_empty_values(self) -> None:
        assert content_service.normalize_tags(["", "  ", "maps"]) == ["maps"]

    def test_normalize_tags_handles_none_and_empty(self) -> None:
        assert content_service.normalize_tags(None) == []
        assert content_service.normalize_tags([]) == []

    def test_serialize_tags_returns_none_when_empty(self) -> None:
        assert content_service.serialize_tags([]) is None
        assert content_service.serialize_tags(None) is None

    def test_serialize_tags_joins_with_commas(self) -> None:
        assert content_service.serialize_tags(["b", "a"]) == "a,b"

    def test_parse_tags_round_trips(self) -> None:
        serialized = content_service.serialize_tags(["b", "a"])
        assert content_service.parse_tags(serialized) == ["a", "b"]

    def test_parse_tags_handles_none_and_empty(self) -> None:
        assert content_service.parse_tags(None) == []
        assert content_service.parse_tags("") == []


class TestToUtc:
    """Datetime normalisation for the timezone-aware UTC column."""

    def test_naive_datetime_is_interpreted_as_utc(self) -> None:
        naive = datetime(2026, 1, 2, 3, 4, 5)
        result = content_service.to_utc(naive)
        assert result.tzinfo is not None
        assert result == naive.replace(tzinfo=UTC)

    def test_aware_datetime_is_converted_to_utc(self) -> None:
        aware = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
        assert content_service.to_utc(aware) == aware


# --- Service: CRUD -------------------------------------------------------


class TestContentServiceCrud:
    """Create, read, update and delete through the service layer."""

    def test_create_content_normalises_title_and_tags(
        self, db_session: Session
    ) -> None:
        record = _make_content(
            db_session, "  Alpine Maps  ", "Body", ["Maps", "maps", "Offline"]
        )
        assert record.id is not None
        assert record.title == "Alpine Maps"
        assert record.tags == "maps,offline"

    def test_create_content_rejects_empty_title(self, db_session: Session) -> None:
        with pytest.raises(InvalidContentError):
            _make_content(db_session, "   ", "Body")

    def test_create_content_rejects_empty_body(self, db_session: Session) -> None:
        with pytest.raises(InvalidContentError):
            _make_content(db_session, "Title", "   ")

    def test_get_content_returns_the_record(self, db_session: Session) -> None:
        created = _make_content(db_session, "Get Me")
        fetched = content_service.get_content(db_session, created.id or 0)
        assert fetched.id == created.id
        assert fetched.title == "Get Me"

    def test_get_content_raises_for_missing_record(self, db_session: Session) -> None:
        with pytest.raises(ContentNotFoundError):
            content_service.get_content(db_session, 9999)

    def test_update_content_changes_only_supplied_fields(
        self, db_session: Session
    ) -> None:
        created = _make_content(db_session, "Original", "Original body", ["one"])
        updated = content_service.update_content(
            db_session, created.id or 0, title="Updated"
        )
        assert updated.title == "Updated"
        assert updated.body == "Original body"
        assert updated.tags == "one"

    def test_update_content_replaces_tags(self, db_session: Session) -> None:
        created = _make_content(db_session, "Title", "Body", ["one", "two"])
        updated = content_service.update_content(
            db_session, created.id or 0, tags=["three"]
        )
        assert updated.tags == "three"

    def test_update_content_can_clear_tags(self, db_session: Session) -> None:
        created = _make_content(db_session, "Title", "Body", ["one"])
        updated = content_service.update_content(db_session, created.id or 0, tags=[])
        assert updated.tags is None

    def test_update_content_rejects_empty_body(self, db_session: Session) -> None:
        created = _make_content(db_session, "Title")
        with pytest.raises(InvalidContentError):
            content_service.update_content(db_session, created.id or 0, body="  ")

    def test_update_content_raises_for_missing_record(
        self, db_session: Session
    ) -> None:
        with pytest.raises(ContentNotFoundError):
            content_service.update_content(db_session, 9999, title="Nope")

    def test_delete_content_removes_the_record(self, db_session: Session) -> None:
        created = _make_content(db_session, "Delete Me")
        content_service.delete_content(db_session, created.id or 0)
        with pytest.raises(ContentNotFoundError):
            content_service.get_content(db_session, created.id or 0)

    def test_delete_content_raises_for_missing_record(
        self, db_session: Session
    ) -> None:
        with pytest.raises(ContentNotFoundError):
            content_service.delete_content(db_session, 9999)


# --- Service: listing ----------------------------------------------------


class TestContentServiceList:
    """Pagination, sorting and filtering."""

    def test_list_content_paginates(self, db_session: Session) -> None:
        for index in range(5):
            _make_content(db_session, f"Item {index}")

        first = content_service.list_content(db_session, page=1, per_page=2)
        second = content_service.list_content(db_session, page=2, per_page=2)

        assert first.total == 5
        assert first.per_page == 2
        assert len(first.items) == 2
        assert len(second.items) == 2
        assert first.items[0].id != second.items[0].id

    def test_list_content_rejects_invalid_page(self, db_session: Session) -> None:
        with pytest.raises(InvalidPageError):
            content_service.list_content(db_session, page=0)

    def test_list_content_rejects_oversized_page(self, db_session: Session) -> None:
        with pytest.raises(InvalidPageError):
            content_service.list_content(
                db_session, per_page=content_service.MAX_PAGE_SIZE + 1
            )

    def test_list_content_sorts_ascending_and_descending(
        self, db_session: Session
    ) -> None:
        for title in ("Alpha", "Bravo", "Charlie"):
            _make_content(db_session, title)

        ascending = content_service.list_content(db_session, sort="title")
        descending = content_service.list_content(
            db_session, sort="title", order="desc"
        )

        assert [item.title for item in ascending.items] == [
            "Alpha",
            "Bravo",
            "Charlie",
        ]
        assert [item.title for item in descending.items] == [
            "Charlie",
            "Bravo",
            "Alpha",
        ]

    def test_list_content_rejects_unknown_sort_field(self, db_session: Session) -> None:
        with pytest.raises(InvalidSortError):
            content_service.list_content(db_session, sort="body; DROP TABLE content")

    def test_list_content_rejects_unknown_sort_order(self, db_session: Session) -> None:
        with pytest.raises(InvalidSortError):
            content_service.list_content(db_session, order="sideways")

    def test_list_content_filters_by_tag(self, db_session: Session) -> None:
        _make_content(db_session, "Tagged", "Body", ["maps"])
        _make_content(db_session, "Untagged", "Body")

        result = content_service.list_content(db_session, tags=["maps"])

        assert result.total == 1
        assert result.items[0].title == "Tagged"

    def test_list_content_tag_filter_is_token_exact(self, db_session: Session) -> None:
        _make_content(db_session, "Plain", "Body", ["plain"])

        result = content_service.list_content(db_session, tags=["pl"])

        assert result.total == 0

    def test_list_content_requires_all_requested_tags(
        self, db_session: Session
    ) -> None:
        _make_content(db_session, "Both", "Body", ["maps", "offline"])
        _make_content(db_session, "One", "Body", ["maps"])

        result = content_service.list_content(db_session, tags=["maps", "offline"])

        assert result.total == 1
        assert result.items[0].title == "Both"

    def test_list_content_rejects_blank_tag_filter(self, db_session: Session) -> None:
        with pytest.raises(InvalidFilterError):
            content_service.list_content(db_session, tags=["  "])

    def test_list_content_filters_by_creation_window(self, db_session: Session) -> None:
        created = _make_content(db_session, "Windowed")

        after = content_service.list_content(
            db_session,
            created_after=datetime.now(UTC) - timedelta(minutes=5),
        )
        before = content_service.list_content(
            db_session,
            created_before=datetime.now(UTC) + timedelta(minutes=5),
        )
        outside = content_service.list_content(
            db_session,
            created_after=datetime.now(UTC) + timedelta(minutes=5),
        )

        assert after.total == 1
        assert before.total == 1
        assert outside.total == 0
        assert created.id is not None


# --- Service: search -----------------------------------------------------


class TestContentServiceSearch:
    """Full-text search and its portable fallback."""

    def test_search_finds_matching_content(self, db_session: Session) -> None:
        _make_content(db_session, "Alpine guide", "Mountain hiking routes")
        _make_content(db_session, "City guide", "Museums and restaurants")

        result = content_service.search_content(db_session, "alpine")

        assert result.total == 1
        assert result.items[0].title == "Alpine guide"

    def test_search_matches_body_text(self, db_session: Session) -> None:
        _make_content(db_session, "Title", "A story about lighthouses")

        result = content_service.search_content(db_session, "lighthouses")

        assert result.total == 1

    def test_search_requires_a_term(self, db_session: Session) -> None:
        with pytest.raises(EmptySearchQueryError):
            content_service.search_content(db_session, "   ")

    def test_search_treats_fts_operators_as_literal_text(
        self, db_session: Session
    ) -> None:
        _make_content(db_session, "Operators", "NEAR and * are just words")

        # A bare FTS5 expression would raise; the service quotes each term.
        result = content_service.search_content(db_session, "NEAR *")

        assert result.total == 1

    def test_search_paginates(self, db_session: Session) -> None:
        for index in range(4):
            _make_content(db_session, f"Repeat {index}", "shared keyword")

        first = content_service.search_content(
            db_session, "keyword", page=1, per_page=2
        )
        second = content_service.search_content(
            db_session, "keyword", page=2, per_page=2
        )

        assert first.total == 4
        assert len(first.items) == 2
        assert len(second.items) == 2

    def test_search_rejects_invalid_page(self, db_session: Session) -> None:
        with pytest.raises(InvalidPageError):
            content_service.search_content(db_session, "term", page=0)

    def test_search_index_follows_updates_and_deletes(
        self, db_session: Session
    ) -> None:
        created = _make_content(db_session, "Ephemeral", "temporary keyword")
        assert content_service.search_content(db_session, "temporary").total == 1

        content_service.update_content(
            db_session, created.id or 0, body="permanent wording"
        )
        assert content_service.search_content(db_session, "temporary").total == 0
        assert content_service.search_content(db_session, "permanent").total == 1

        content_service.delete_content(db_session, created.id or 0)
        assert content_service.search_content(db_session, "permanent").total == 0


# --- Service: statistics -------------------------------------------------


class TestContentServiceStats:
    """Aggregate statistics over the content library."""

    def test_content_stats_counts_records_and_tags(self, db_session: Session) -> None:
        _make_content(db_session, "One", "Body", ["maps", "offline"])
        _make_content(db_session, "Two", "Body", ["maps"])
        _make_content(db_session, "Three", "Body")

        stats = content_service.content_stats(db_session)

        assert stats.total == 3
        assert stats.tagged == 2
        assert stats.untagged == 1
        assert stats.tags == {"maps": 2, "offline": 1}


# --- API: reads ----------------------------------------------------------


class TestContentApiReads:
    """Read endpoints are public and follow the API contract."""

    def test_list_content_is_public_and_paginated(
        self, client: TestClient, db_session: Session
    ) -> None:
        for index in range(3):
            _make_content(db_session, f"Public {index}")

        response = client.get("/api/v1/content", params={"per_page": 2})

        assert response.status_code == 200, response.text
        body = response.json()
        assert set(body) == {"page", "per_page", "total", "items"}
        assert body["page"] == 1
        assert body["per_page"] == 2
        assert body["total"] == 3
        assert len(body["items"]) == 2

    def test_list_content_supports_field_selection(
        self, client: TestClient, db_session: Session
    ) -> None:
        _make_content(db_session, "Selected", "Body")

        response = client.get("/api/v1/content", params={"fields": "id,title"})

        assert response.status_code == 200, response.text
        item = response.json()["items"][0]
        assert set(item) == {"id", "title"}

    def test_list_content_rejects_unknown_field(self, client: TestClient) -> None:
        response = client.get("/api/v1/content", params={"fields": "id,secret"})

        _assert_error_envelope(response, 400, "ERR_INVALID_FIELD_SELECTION")

    def test_list_content_rejects_unknown_sort_field(self, client: TestClient) -> None:
        response = client.get("/api/v1/content", params={"sort": "body"})

        _assert_error_envelope(response, 400, "ERR_INVALID_SORT")

    def test_list_content_rejects_unknown_sort_order(self, client: TestClient) -> None:
        response = client.get("/api/v1/content", params={"order": "sideways"})

        _assert_error_envelope(response, 400, "ERR_INVALID_SORT")

    def test_list_content_rejects_invalid_page(self, client: TestClient) -> None:
        response = client.get("/api/v1/content", params={"page": 0})

        _assert_error_envelope(response, 422, "ERR_VALIDATION")

    def test_list_content_filters_by_tag(
        self, client: TestClient, db_session: Session
    ) -> None:
        _make_content(db_session, "Tagged", "Body", ["maps"])
        _make_content(db_session, "Other", "Body")

        response = client.get("/api/v1/content", params={"tag": "maps"})

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["total"] == 1
        assert body["items"][0]["title"] == "Tagged"

    def test_get_content_returns_the_record(
        self, client: TestClient, db_session: Session
    ) -> None:
        created = _make_content(db_session, "Fetched", "Body", ["maps"])

        response = client.get(f"/api/v1/content/{created.id}")

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["title"] == "Fetched"
        assert body["tags"] == ["maps"]
        assert body["created_at"] is not None

    def test_get_content_missing_returns_error_envelope(
        self, client: TestClient
    ) -> None:
        response = client.get("/api/v1/content/9999")

        _assert_error_envelope(response, 404, "ERR_CONTENT_NOT_FOUND")

    def test_get_content_rejects_non_numeric_id(self, client: TestClient) -> None:
        response = client.get("/api/v1/content/not-a-number")

        _assert_error_envelope(response, 422, "ERR_VALIDATION")

    def test_search_content_is_public(
        self, client: TestClient, db_session: Session
    ) -> None:
        _make_content(db_session, "Searchable", "A distinctive phrase")

        response = client.get("/api/v1/content/search", params={"q": "distinctive"})

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["total"] == 1
        assert body["items"][0]["title"] == "Searchable"

    def test_search_content_requires_a_query(self, client: TestClient) -> None:
        response = client.get("/api/v1/content/search", params={"q": ""})

        _assert_error_envelope(response, 422, "ERR_VALIDATION")

    def test_search_content_rejects_a_whitespace_only_query(
        self, client: TestClient
    ) -> None:
        response = client.get("/api/v1/content/search", params={"q": "   "})

        _assert_error_envelope(response, 422, "ERR_EMPTY_SEARCH")


# --- API: writes ---------------------------------------------------------


class TestContentApiWrites:
    """Write endpoints require authentication and behave consistently."""

    def test_create_content_requires_authentication(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/content", json={"title": "Anon", "body": "Body"}
        )

        _assert_error_envelope(response, 401, "ERR_UNAUTHORIZED")
        assert response.headers.get("WWW-Authenticate") == "Bearer"

    def test_create_content_stores_the_record(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/content",
            json={"title": "Created", "body": "Body", "tags": ["Maps", "maps"]},
            headers=auth_headers,
        )

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["title"] == "Created"
        assert body["tags"] == ["maps"]
        assert body["id"] is not None

    def test_create_content_rejects_a_missing_body(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/content", json={"title": "No body"}, headers=auth_headers
        )

        _assert_error_envelope(response, 422, "ERR_VALIDATION")

    def test_create_content_rejects_a_blank_tag(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/content",
            json={"title": "Bad tag", "body": "Body", "tags": ["  "]},
            headers=auth_headers,
        )

        _assert_error_envelope(response, 422, "ERR_VALIDATION")

    def test_create_content_rejects_an_empty_update_like_body(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/content",
            json={"title": "", "body": "Body"},
            headers=auth_headers,
        )

        _assert_error_envelope(response, 422, "ERR_VALIDATION")

    def test_update_content_requires_authentication(
        self, client: TestClient, db_session: Session
    ) -> None:
        created = _make_content(db_session, "Target")

        response = client.patch(
            f"/api/v1/content/{created.id}", json={"title": "Changed"}
        )

        _assert_error_envelope(response, 401, "ERR_UNAUTHORIZED")

    def test_update_content_applies_a_partial_update(
        self, client: TestClient, auth_headers: dict[str, str], db_session: Session
    ) -> None:
        created = _make_content(db_session, "Before", "Body", ["one"])

        response = client.patch(
            f"/api/v1/content/{created.id}",
            json={"title": "After"},
            headers=auth_headers,
        )

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["title"] == "After"
        assert body["body"] == "Body"
        assert body["tags"] == ["one"]

    def test_update_content_rejects_an_empty_payload(
        self, client: TestClient, auth_headers: dict[str, str], db_session: Session
    ) -> None:
        created = _make_content(db_session, "Target")

        response = client.patch(
            f"/api/v1/content/{created.id}", json={}, headers=auth_headers
        )

        _assert_error_envelope(response, 422, "ERR_VALIDATION")

    def test_update_content_missing_returns_error_envelope(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.patch(
            "/api/v1/content/9999", json={"title": "Ghost"}, headers=auth_headers
        )

        _assert_error_envelope(response, 404, "ERR_CONTENT_NOT_FOUND")

    def test_delete_content_requires_authentication(
        self, client: TestClient, db_session: Session
    ) -> None:
        created = _make_content(db_session, "Target")

        response = client.delete(f"/api/v1/content/{created.id}")

        _assert_error_envelope(response, 401, "ERR_UNAUTHORIZED")

    def test_delete_content_removes_the_record(
        self, client: TestClient, auth_headers: dict[str, str], db_session: Session
    ) -> None:
        created = _make_content(db_session, "Target")

        response = client.delete(f"/api/v1/content/{created.id}", headers=auth_headers)

        assert response.status_code == 204, response.text
        assert response.content == b""
        assert client.get(f"/api/v1/content/{created.id}").status_code == 404

    def test_delete_content_missing_returns_error_envelope(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.delete("/api/v1/content/9999", headers=auth_headers)

        _assert_error_envelope(response, 404, "ERR_CONTENT_NOT_FOUND")


# --- API: versioning -----------------------------------------------------


class TestContentApiVersioning:
    """v1 and v2 share one implementation; v2 only adds endpoints."""

    def test_v1_does_not_expose_the_v2_extras(self, client: TestClient) -> None:
        # The v1 router has no stats/tags endpoints, so these paths fall
        # through to the {content_id} route and fail identifier validation
        # rather than returning the v2 payloads.
        for path in ("/api/v1/content/stats", "/api/v1/content/tags"):
            response = client.get(path)
            assert response.status_code != 200, path
            assert "error" in response.json(), path

    def test_v2_exposes_stats(self, client: TestClient, db_session: Session) -> None:
        _make_content(db_session, "Counted", "Body", ["maps"])

        response = client.get("/api/v2/content/stats")

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["total"] == 1
        assert body["tagged"] == 1
        assert body["untagged"] == 0
        assert body["tags"] == {"maps": 1}

    def test_v2_exposes_tags(self, client: TestClient, db_session: Session) -> None:
        _make_content(db_session, "One", "Body", ["maps", "offline"])
        _make_content(db_session, "Two", "Body", ["maps"])

        response = client.get("/api/v2/content/tags")

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["total"] == 2
        assert body["tags"] == [
            {"name": "maps", "count": 2},
            {"name": "offline", "count": 1},
        ]

    def test_both_versions_expose_the_same_crud_surface(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        for version in ("v1", "v2"):
            created = client.post(
                f"/api/{version}/content",
                json={"title": f"Version {version}", "body": "Body"},
                headers=auth_headers,
            )
            assert created.status_code == 201, created.text
            content_id = created.json()["id"]

            listed = client.get(f"/api/{version}/content")
            assert listed.status_code == 200, listed.text
            assert listed.json()["total"] == 1

            searched = client.get(
                f"/api/{version}/content/search", params={"q": "Version"}
            )
            assert searched.status_code == 200, searched.text
            assert searched.json()["total"] == 1

            fetched = client.get(f"/api/{version}/content/{content_id}")
            assert fetched.status_code == 200, fetched.text

            patched = client.patch(
                f"/api/{version}/content/{content_id}",
                json={"title": "Patched"},
                headers=auth_headers,
            )
            assert patched.status_code == 200, patched.text
            assert patched.json()["title"] == "Patched"

            deleted = client.delete(
                f"/api/{version}/content/{content_id}", headers=auth_headers
            )
            assert deleted.status_code == 204, deleted.text

    def test_unknown_versioned_route_uses_the_error_envelope(
        self, client: TestClient
    ) -> None:
        response = client.get("/api/v1/does-not-exist")

        _assert_error_envelope(response, 404, "ERR_NOT_FOUND")

    def test_auth_routes_keep_the_default_detail_shape(
        self, client: TestClient
    ) -> None:
        response = client.post(
            "/auth/login", json={"username": "nobody", "password": "wrong"}
        )

        assert response.status_code == 401, response.text
        body = response.json()
        assert "detail" in body
        assert "error" not in body
