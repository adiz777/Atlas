"""Tests for database-backed API key authentication and management."""

from __future__ import annotations

import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from atlas.core.db.models import ApiKey, User


def _create_key(client: TestClient, headers: dict, name: str = "ci-key") -> dict:
    response = client.post("/auth/api-keys", headers=headers, json={"name": name})
    assert response.status_code == 201, response.text
    body: dict = response.json()
    return body


def test_create_api_key_returns_plaintext_once(
    client: TestClient, auth_headers: dict
) -> None:
    """Creating a key returns the plaintext exactly once."""
    body = _create_key(client, auth_headers)
    assert body["key"].startswith("atlas_")
    assert body["name"] == "ci-key"
    assert body["is_active"] is True


def test_api_key_is_not_stored_in_plaintext(
    client: TestClient, db_session: Session, auth_headers: dict
) -> None:
    """The database stores a hash, never the plaintext key."""
    body = _create_key(client, auth_headers, "hash-check")
    record = db_session.exec(select(ApiKey).where(ApiKey.id == body["id"])).first()
    assert record is not None
    assert record.key_hash != body["key"]
    assert record.key_hash in record.key_hash.lower()
    assert len(record.key_hash) == 64


def test_list_api_keys_does_not_expose_plaintext(
    client: TestClient, auth_headers: dict
) -> None:
    """Listing keys omits the secret material."""
    _create_key(client, auth_headers, "list-check")
    response = client.get("/auth/api-keys", headers=auth_headers)
    assert response.status_code == 200
    for entry in response.json():
        assert "key" not in entry
        assert "key_hash" not in entry


def test_api_key_authenticates_requests(
    client: TestClient, auth_headers: dict, regular_user: User
) -> None:
    """A valid API key identifies the owning user."""
    body = _create_key(client, auth_headers, "whoami-check")
    response = client.get("/auth/api-keys/whoami", headers={"X-API-Key": body["key"]})
    assert response.status_code == 200
    assert response.json()["username"] == regular_user.username


def test_api_key_updates_last_used_timestamp(
    client: TestClient, db_session: Session, auth_headers: dict
) -> None:
    """Successful use records the last-used timestamp."""
    body = _create_key(client, auth_headers, "timestamp-check")
    assert body["last_used_at"] is None

    response = client.get("/auth/api-keys/whoami", headers={"X-API-Key": body["key"]})
    assert response.status_code == 200

    db_session.expire_all()
    record = db_session.exec(select(ApiKey).where(ApiKey.id == body["id"])).first()
    assert record is not None
    assert record.last_used_at is not None


def test_missing_api_key_is_rejected(client: TestClient) -> None:
    """An absent API key yields 401."""
    response = client.get("/auth/api-keys/whoami")
    assert response.status_code == 401


def test_invalid_api_key_is_rejected(client: TestClient, auth_headers: dict) -> None:
    """An unknown API key yields 401 and does not authenticate."""
    response = client.get(
        "/auth/api-keys/whoami", headers={"X-API-Key": "atlas_deadbeefunknown"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid API key"


def test_revoked_api_key_is_rejected(client: TestClient, auth_headers: dict) -> None:
    """A deactivated API key no longer authenticates."""
    body = _create_key(client, auth_headers, "revoke-check")
    assert (
        client.get(
            "/auth/api-keys/whoami", headers={"X-API-Key": body["key"]}
        ).status_code
        == 200
    )

    deleted = client.delete(f"/auth/api-keys/{body['id']}", headers=auth_headers)
    assert deleted.status_code == 204

    rejected = client.get("/auth/api-keys/whoami", headers={"X-API-Key": body["key"]})
    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "API key is inactive or expired"


def test_api_key_cannot_be_created_already_expired(
    client: TestClient, auth_headers: dict
) -> None:
    """A key with an expiry in the past is refused at creation time."""
    past = datetime.datetime.now(datetime.UTC) - datetime.timedelta(hours=1)
    response = client.post(
        "/auth/api-keys",
        headers=auth_headers,
        json={"name": "expired-check", "expires_at": past.isoformat()},
    )
    assert response.status_code == 422


def test_expired_api_key_is_rejected(
    client: TestClient, db_session: Session, auth_headers: dict
) -> None:
    """A key whose expiry has passed no longer authenticates."""
    body = _create_key(client, auth_headers, "expiring-check")

    record = db_session.exec(select(ApiKey).where(ApiKey.id == body["id"])).first()
    assert record is not None
    record.expires_at = datetime.datetime.now(datetime.UTC) - datetime.timedelta(
        hours=1
    )
    db_session.add(record)
    db_session.commit()

    rejected = client.get("/auth/api-keys/whoami", headers={"X-API-Key": body["key"]})
    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "API key is inactive or expired"


def test_user_cannot_revoke_another_users_key(
    client: TestClient, auth_headers: dict, admin_headers: dict
) -> None:
    """A user may only revoke their own keys."""
    body = _create_key(client, admin_headers, "admin-owned")

    response = client.delete(f"/auth/api-keys/{body['id']}", headers=auth_headers)
    assert response.status_code == 404


def test_api_key_management_requires_authentication(client: TestClient) -> None:
    """Anonymous callers cannot manage API keys."""
    assert client.get("/auth/api-keys").status_code == 401
    assert client.post("/auth/api-keys", json={"name": "nope"}).status_code == 401


def test_api_key_name_is_required(client: TestClient, auth_headers: dict) -> None:
    """Schema validation rejects an empty key name."""
    response = client.post("/auth/api-keys", headers=auth_headers, json={"name": ""})
    assert response.status_code == 422


def test_api_key_helpers_are_consistent() -> None:
    """The key helpers produce a matching prefix, hash and verifier."""
    plaintext = ApiKey.generate_plaintext_key(8)
    assert plaintext.startswith("atlas_")

    prefix = ApiKey.extract_prefix(plaintext, 8)
    assert len(prefix) == 8
    # The prefix is the random identifier that follows the namespace marker.
    assert plaintext.startswith(f"atlas_{prefix}_")

    digest = ApiKey.hash_key(plaintext)
    assert len(digest) == 64

    record = ApiKey(
        name="unit",
        prefix=prefix,
        key_hash=digest,
    )
    assert record.verify_key(plaintext)
    assert not record.verify_key(plaintext + "x")


def test_malformed_key_has_no_lookup_prefix() -> None:
    """A key outside the ATLAS format never resolves to a stored prefix."""
    assert ApiKey.extract_prefix("not-an-atlas-key", 8) == ""
    assert ApiKey.extract_prefix("atlas_", 8) == ""


def test_generated_prefixes_are_random() -> None:
    """Each minted key gets its own random prefix."""
    prefixes = {
        ApiKey.extract_prefix(ApiKey.generate_plaintext_key(8), 8) for _ in range(20)
    }
    assert len(prefixes) == 20
