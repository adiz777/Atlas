"""Tests for API key authentication on the versioned API.

The desktop client holds an API key in the operating system's credential
store rather than a browser session cookie, so the versioned ``/api/v1``
routes have to accept an ``X-API-Key`` header as well as a Bearer token.
These tests pin that behaviour down, including the negative paths.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


def _mint_key(client: TestClient, headers: dict, name: str = "versioned-route") -> dict:
    """Create an API key for the authenticated account and return its body."""
    response = client.post("/auth/api-keys", headers=headers, json={"name": name})
    assert response.status_code == 201, response.text
    body: dict = response.json()
    return body


def _key_of(body: dict) -> str:
    """Return the plaintext key from a creation response."""
    key: str = body["key"]
    return key


def test_an_api_key_authenticates_a_versioned_route(
    client: TestClient, auth_headers: dict
) -> None:
    """A valid API key opens the content-pack status route."""
    key = _key_of(_mint_key(client, auth_headers))

    response = client.get(
        "/api/v1/content-packs/status",
        headers={"X-API-Key": key},
    )
    assert response.status_code == 200, response.text
    assert "installed_packs" in response.json()


def test_an_api_key_authenticates_the_startup_verification_route(
    client: TestClient, auth_headers: dict
) -> None:
    """The start-up integrity sweep is reachable with an API key."""
    key = _key_of(_mint_key(client, auth_headers, "sweep-key"))

    response = client.post(
        "/api/v1/content-packs/startup-verification",
        headers={"X-API-Key": key},
    )
    assert response.status_code == 200, response.text


def test_a_versioned_route_rejects_an_anonymous_caller(client: TestClient) -> None:
    """No credential at all yields 401."""
    assert client.get("/api/v1/content-packs/status").status_code == 401


def test_a_versioned_route_rejects_an_unknown_api_key(client: TestClient) -> None:
    """An unknown key yields 401 and does not authenticate."""
    response = client.get(
        "/api/v1/content-packs/status",
        headers={"X-API-Key": "atlas_deadbeefunknown"},
    )
    assert response.status_code == 401


def test_a_versioned_route_rejects_a_revoked_api_key(
    client: TestClient, auth_headers: dict
) -> None:
    """Deactivating the key revokes access to the versioned API as well."""
    body = _mint_key(client, auth_headers, "revoked-route-key")
    key = _key_of(body)

    revoked = client.delete(f"/auth/api-keys/{body['id']}", headers=auth_headers)
    assert revoked.status_code == 204

    response = client.get(
        "/api/v1/content-packs/status",
        headers={"X-API-Key": key},
    )
    assert response.status_code == 401


def test_a_bearer_token_still_authenticates_a_versioned_route(
    client: TestClient, auth_headers: dict
) -> None:
    """The Bearer credential keeps working on the versioned API."""
    response = client.get("/api/v1/content-packs/status", headers=auth_headers)
    assert response.status_code == 200, response.text


def test_an_invalid_bearer_token_is_not_masked_by_a_valid_api_key(
    client: TestClient, auth_headers: dict
) -> None:
    """A presented but broken token is rejected instead of falling back."""
    key = _key_of(_mint_key(client, auth_headers, "precedence-key"))

    response = client.get(
        "/api/v1/content-packs/status",
        headers={
            "Authorization": "Bearer not-a-real-token",
            "X-API-Key": key,
        },
    )
    assert response.status_code == 401


def test_an_api_key_carries_the_roles_of_its_owner(
    client: TestClient, auth_headers: dict, admin_headers: dict
) -> None:
    """The key is subject to the same role checks as the owner's token."""
    regular_key = _key_of(_mint_key(client, auth_headers, "regular-key"))
    admin_key = _key_of(_mint_key(client, admin_headers, "admin-key"))

    denied = client.get("/auth/admin/users", headers={"X-API-Key": regular_key})
    assert denied.status_code == 403

    allowed = client.get("/auth/admin/users", headers={"X-API-Key": admin_key})
    assert allowed.status_code == 200, allowed.text


def test_the_auth_routes_stay_bearer_only(
    client: TestClient, auth_headers: dict
) -> None:
    """The token lifecycle surface does not accept an API key."""
    key = _key_of(_mint_key(client, auth_headers, "lifecycle-key"))

    response = client.get("/auth/me", headers={"X-API-Key": key})
    assert response.status_code == 401
