"""Tests for the health, root and API-discovery endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_root_endpoint(client: TestClient) -> None:
    """The root endpoint advertises the API entry points."""
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Atlas Core Engine"
    assert body["api"] == "/api/v1/health"


def test_root_health(client: TestClient) -> None:
    """The root health endpoint reports a healthy service."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "atlas-core"}


def test_v1_health(client: TestClient) -> None:
    """The v1 health endpoint confirms database connectivity."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_v2_health(client: TestClient) -> None:
    """The v2 health endpoint mirrors the v1 contract."""
    response = client.get("/api/v2/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_api_versions(client: TestClient) -> None:
    """API discovery advertises both supported versions."""
    response = client.get("/api-versions")
    assert response.status_code == 200
    versions = response.json()["versions"]
    prefixes = {entry["prefix"] for entry in versions}
    assert prefixes == {"/api/v1", "/api/v2"}


def test_openapi_schema_is_valid(client: TestClient) -> None:
    """The generated OpenAPI document parses and exposes the auth routes."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert "openapi" in schema
    assert "/auth/login" in schema["paths"]
    assert "/auth/logout" in schema["paths"]
