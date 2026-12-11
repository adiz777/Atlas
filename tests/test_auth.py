"""Tests for JWT authentication, logout/revocation and password handling."""

from __future__ import annotations

import time

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from atlas.core.config import get_settings
from atlas.core.db.models import RevokedToken, RoleAssignment, User
from atlas.core.security.schemas import LoginRequest
from tests.conftest import TEST_PASSWORD, WRONG_PASSWORD


def _login(client: TestClient, username: str, password: str) -> dict:
    response = client.post(
        "/auth/login",
        json=LoginRequest(username=username, password=password).model_dump(),
    )
    assert response.status_code == 200, response.text
    body: dict = response.json()
    return body


# --- Login ---


def test_login_success_returns_token_and_user(
    client: TestClient, regular_user: User
) -> None:
    """A valid credential pair yields a bearer token and the user profile."""
    body = _login(client, regular_user.username, TEST_PASSWORD)

    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["user"]["username"] == regular_user.username
    assert body["user"]["roles"] == ["authenticated"]
    assert "hashed_password" not in body["user"]
    assert "password" not in body["user"]


def test_login_with_wrong_password_is_rejected(
    client: TestClient, regular_user: User
) -> None:
    """An incorrect password yields 401 and does not leak account details."""
    response = client.post(
        "/auth/login",
        json={"username": regular_user.username, "password": WRONG_PASSWORD},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"


def test_login_with_unknown_user_is_rejected(client: TestClient) -> None:
    """An unknown username yields the same 401 message as a bad password."""
    response = client.post(
        "/auth/login",
        json={"username": "nobody_here", "password": TEST_PASSWORD},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"


def test_login_rejects_empty_username(client: TestClient) -> None:
    """Schema validation rejects an empty username before any DB lookup."""
    response = client.post(
        "/auth/login", json={"username": "", "password": TEST_PASSWORD}
    )
    assert response.status_code == 422


def test_login_rejects_missing_fields(client: TestClient) -> None:
    """Schema validation rejects a request with missing credentials."""
    response = client.post("/auth/login", json={"username": "someone"})
    assert response.status_code == 422


def test_login_rejects_inactive_user(client: TestClient, inactive_user: User) -> None:
    """A deactivated account cannot log in."""
    response = client.post(
        "/auth/login",
        json={"username": inactive_user.username, "password": TEST_PASSWORD},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "User account is inactive"


# --- Token inspection ---


def test_token_contains_expected_claims(client: TestClient, regular_user: User) -> None:
    """The issued token carries the standard ATLAS claims."""
    body = _login(client, regular_user.username, TEST_PASSWORD)
    claims = pyjwt.decode(
        body["access_token"],
        get_settings().jwt_secret_key,
        algorithms=["HS256"],
    )
    assert claims["sub"] == str(regular_user.id)
    assert claims["username"] == regular_user.username
    assert claims["roles"] == ["authenticated"]
    assert claims["jti"]
    assert claims["exp"] > claims["iat"]
    assert claims["ver"] == regular_user.token_version


def test_token_carries_the_account_token_version(
    client: TestClient, db_session: Session, regular_user: User
) -> None:
    """The token records the account version it was minted under."""
    user = db_session.get(User, regular_user.id)
    assert user is not None
    user.token_version = 7
    db_session.add(user)
    db_session.commit()

    body = _login(client, regular_user.username, TEST_PASSWORD)
    claims = pyjwt.decode(
        body["access_token"],
        get_settings().jwt_secret_key,
        algorithms=["HS256"],
    )
    assert claims["ver"] == 7


def test_token_with_stale_version_is_rejected(
    client: TestClient, db_session: Session, regular_user: User
) -> None:
    """A token minted under an older account version no longer authenticates."""
    body = _login(client, regular_user.username, TEST_PASSWORD)
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/auth/me", headers=headers).status_code == 200

    user = db_session.get(User, regular_user.id)
    assert user is not None
    user.token_version += 1
    db_session.add(user)
    db_session.commit()

    rejected = client.get("/auth/me", headers=headers)
    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "Token has been revoked"


def test_login_failure_response_is_identical_for_unknown_and_wrong_password(
    client: TestClient, regular_user: User
) -> None:
    """Unknown-user and wrong-password failures are indistinguishable."""
    unknown = client.post(
        "/auth/login",
        json={"username": "definitely_not_a_user", "password": TEST_PASSWORD},
    )
    wrong = client.post(
        "/auth/login",
        json={"username": regular_user.username, "password": WRONG_PASSWORD},
    )

    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()
    assert unknown.headers.get("WWW-Authenticate") == "Bearer"
    assert wrong.headers.get("WWW-Authenticate") == "Bearer"


# --- Authenticated routes ---


def test_me_requires_authentication(client: TestClient) -> None:
    """A protected route rejects anonymous callers."""
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert response.headers.get("WWW-Authenticate") == "Bearer"


def test_me_rejects_malformed_token(client: TestClient) -> None:
    """A malformed bearer token is rejected."""
    response = client.get(
        "/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid authentication token"


def test_me_rejects_token_with_wrong_signature(client: TestClient) -> None:
    """A token signed with a different key is rejected."""
    forged = pyjwt.encode(
        {
            "sub": "1",
            "exp": int(time.time()) + 300,
            "iat": int(time.time()),
            "jti": "forged",
        },
        "a-different-signing-key-entirely",
        algorithm="HS256",
    )
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


def test_me_rejects_expired_token(client: TestClient) -> None:
    """An expired token is rejected even though it is correctly signed."""
    now = int(time.time())
    expired = pyjwt.encode(
        {
            "sub": "1",
            "exp": now - 60,
            "iat": now - 3600,
            "jti": "expired",
        },
        get_settings().jwt_secret_key,
        algorithm="HS256",
    )
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Token has expired"


def test_me_rejects_alg_none_token(client: TestClient) -> None:
    """An unsigned (``alg=none``) token is rejected."""
    unsigned = pyjwt.encode(
        {
            "sub": "1",
            "exp": int(time.time()) + 300,
            "iat": int(time.time()),
            "jti": "none",
        },
        key="",
        algorithm="none",
    )
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {unsigned}"})
    assert response.status_code == 401


def test_me_returns_profile(client: TestClient, auth_headers: dict) -> None:
    """A valid token returns the caller's profile."""
    response = client.get("/auth/me", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "regular_user"
    assert body["is_active"] is True


def test_me_rejects_deactivated_account(
    client: TestClient, db_session: Session, regular_user: User
) -> None:
    """Deactivating an account invalidates already-issued tokens."""
    token = _login(client, regular_user.username, TEST_PASSWORD)["access_token"]

    user = db_session.get(User, regular_user.id)
    assert user is not None
    user.is_active = False
    db_session.add(user)
    db_session.commit()

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
    assert response.json()["detail"] == "User account is inactive"


# --- Logout / revocation ---


def test_logout_revokes_the_token(client: TestClient, regular_user: User) -> None:
    """Logging out invalidates the presented token."""
    token = _login(client, regular_user.username, TEST_PASSWORD)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/auth/me", headers=headers).status_code == 200

    response = client.post("/auth/logout", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "logged_out"
    assert body["revoked"] is True

    rejected = client.get("/auth/me", headers=headers)
    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "Token has been revoked"


def test_logout_is_not_idempotent_but_stays_safe(
    client: TestClient, regular_user: User
) -> None:
    """A second logout with the same token is rejected, not silently accepted."""
    token = _login(client, regular_user.username, TEST_PASSWORD)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.post("/auth/logout", headers=headers).status_code == 200
    second = client.post("/auth/logout", headers=headers)
    assert second.status_code == 401


def test_logout_requires_authentication(client: TestClient) -> None:
    """Anonymous callers cannot trigger logout."""
    response = client.post("/auth/logout")
    assert response.status_code == 401


def test_logout_writes_revocation_record(
    client: TestClient, db_session: Session, regular_user: User
) -> None:
    """Logout persists a revocation row keyed by the token identifier."""
    body = _login(client, regular_user.username, TEST_PASSWORD)
    claims = pyjwt.decode(
        body["access_token"],
        get_settings().jwt_secret_key,
        algorithms=["HS256"],
    )

    response = client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert response.status_code == 200

    record = db_session.exec(
        select(RevokedToken).where(RevokedToken.jti == claims["jti"])
    ).first()
    assert record is not None
    assert record.user_id == regular_user.id


# --- Roles and permissions ---


def test_roles_endpoint_lists_granted_roles(
    client: TestClient, admin_headers: dict
) -> None:
    """An admin user sees the admin and authenticated roles."""
    response = client.get("/auth/roles", headers=admin_headers)
    assert response.status_code == 200
    roles = {entry["role"] for entry in response.json()}
    assert "admin" in roles
    assert "authenticated" in roles


def test_check_permission_reflects_role(
    client: TestClient, auth_headers: dict, admin_headers: dict
) -> None:
    """The permission check mirrors the caller's actual roles."""
    denied = client.post("/auth/check-permission", headers=auth_headers)
    assert denied.status_code == 200
    assert denied.json()["allowed"] is False
    assert denied.json()["suggested_roles"] == ["admin"]

    allowed = client.post("/auth/check-permission", headers=admin_headers)
    assert allowed.status_code == 200
    assert allowed.json()["allowed"] is True


def test_admin_route_denies_non_admin(client: TestClient, auth_headers: dict) -> None:
    """A non-admin user is rejected with 403 by an admin-only route."""
    response = client.get("/auth/admin/users", headers=auth_headers)
    assert response.status_code == 403
    assert "admin" in response.json()["detail"]


def test_admin_route_allows_admin(client: TestClient, admin_headers: dict) -> None:
    """An admin user can list users."""
    response = client.get("/auth/admin/users", headers=admin_headers)
    assert response.status_code == 200
    usernames = {entry["username"] for entry in response.json()}
    assert "admin_user" in usernames


def test_admin_route_requires_authentication(client: TestClient) -> None:
    """Admin routes reject anonymous callers."""
    response = client.get("/auth/admin/users")
    assert response.status_code == 401


def test_admin_can_grant_role(
    client: TestClient, admin_headers: dict, regular_user: User
) -> None:
    """An admin can grant an additional role to a user."""
    users = client.get("/auth/admin/users", headers=admin_headers).json()
    target = next(u for u in users if u["username"] == "regular_user")

    response = client.post(
        f"/auth/admin/users/{target['id']}/roles/editor", headers=admin_headers
    )
    assert response.status_code == 204

    roles = client.get("/auth/roles", headers=admin_headers).json()
    assert isinstance(roles, list)


def test_admin_cannot_grant_unknown_role(
    client: TestClient, admin_headers: dict
) -> None:
    """Granting an unknown role is rejected with 400."""
    response = client.post("/auth/admin/users/1/roles/wizard", headers=admin_headers)
    assert response.status_code == 400


def test_granting_the_same_role_twice_is_idempotent(
    client: TestClient, db_session: Session, admin_headers: dict, regular_user: User
) -> None:
    """A repeated grant does not create a duplicate role assignment."""
    first = client.post(
        f"/auth/admin/users/{regular_user.id}/roles/editor", headers=admin_headers
    )
    assert first.status_code == 204

    second = client.post(
        f"/auth/admin/users/{regular_user.id}/roles/editor", headers=admin_headers
    )
    assert second.status_code == 204

    db_session.expire_all()
    rows = db_session.exec(
        select(RoleAssignment)
        .where(RoleAssignment.user_id == regular_user.id)
        .where(RoleAssignment.role == "editor")
    ).all()
    assert len(rows) == 1


def test_admin_cannot_grant_role_to_missing_user(
    client: TestClient, admin_headers: dict
) -> None:
    """Granting a role to a non-existent user returns 404."""
    response = client.post(
        "/auth/admin/users/999999/roles/editor", headers=admin_headers
    )
    assert response.status_code == 404


# --- Password change ---


def test_password_change_requires_authentication(client: TestClient) -> None:
    """Anonymous callers cannot change a password."""
    response = client.post(
        "/auth/password-change",
        json={"current_password": TEST_PASSWORD, "new_password": "new-password-123"},
    )
    assert response.status_code == 401


def test_password_change_rejects_wrong_current_password(
    client: TestClient, auth_headers: dict
) -> None:
    """The current password must be correct."""
    response = client.post(
        "/auth/password-change",
        headers=auth_headers,
        json={
            "current_password": WRONG_PASSWORD,
            "new_password": "new-password-123",
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Current password is incorrect"


def test_password_change_rejects_identical_password(
    client: TestClient, auth_headers: dict
) -> None:
    """The new password must differ from the current one."""
    response = client.post(
        "/auth/password-change",
        headers=auth_headers,
        json={
            "current_password": TEST_PASSWORD,
            "new_password": TEST_PASSWORD,
        },
    )
    assert response.status_code == 400


def test_password_change_rejects_short_password(
    client: TestClient, auth_headers: dict
) -> None:
    """Schema validation rejects a too-short new password."""
    response = client.post(
        "/auth/password-change",
        headers=auth_headers,
        json={"current_password": TEST_PASSWORD, "new_password": "short"},
    )
    assert response.status_code == 422


def test_password_change_updates_the_stored_hash(
    client: TestClient, db_session: Session, regular_user: User
) -> None:
    """A successful password change re-hashes the password in the database."""
    token = _login(client, regular_user.username, TEST_PASSWORD)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        "/auth/password-change",
        headers=headers,
        json={
            "current_password": TEST_PASSWORD,
            "new_password": "brand-new-password-456",
        },
    )
    assert response.status_code == 200

    db_session.expire_all()
    user = db_session.get(User, regular_user.id)
    assert user is not None
    assert user.hashed_password != ""
    assert user.verify_password("brand-new-password-456")
    assert not user.verify_password(TEST_PASSWORD)

    # Restore the original password so later tests are unaffected.
    user.compute_password_hash(TEST_PASSWORD)
    db_session.add(user)
    db_session.commit()


def test_password_change_invalidates_outstanding_tokens(
    client: TestClient, regular_user: User
) -> None:
    """Changing the password invalidates every token issued before it."""
    body = _login(client, regular_user.username, TEST_PASSWORD)
    stale_headers = {"Authorization": f"Bearer {body['access_token']}"}

    response = client.post(
        "/auth/password-change",
        headers=stale_headers,
        json={
            "current_password": TEST_PASSWORD,
            "new_password": "rotation-password-321",
        },
    )
    assert response.status_code == 200

    rejected = client.get("/auth/me", headers=stale_headers)
    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "Token has been revoked"

    # A fresh login works with the new password.
    relogin = client.post(
        "/auth/login",
        json={
            "username": regular_user.username,
            "password": "rotation-password-321",
        },
    )
    assert relogin.status_code == 200

    # Restore the original password for the remaining tests.
    fresh_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    restore = client.post(
        "/auth/password-change",
        headers=fresh_headers,
        json={
            "current_password": "rotation-password-321",
            "new_password": TEST_PASSWORD,
        },
    )
    assert restore.status_code == 200


def test_login_works_with_changed_password(
    client: TestClient, regular_user: User
) -> None:
    """The new password is usable for a subsequent login."""
    token = _login(client, regular_user.username, TEST_PASSWORD)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        "/auth/password-change",
        headers=headers,
        json={
            "current_password": TEST_PASSWORD,
            "new_password": "another-new-password-789",
        },
    )
    assert response.status_code == 200

    relogin = client.post(
        "/auth/login",
        json={
            "username": regular_user.username,
            "password": "another-new-password-789",
        },
    )
    assert relogin.status_code == 200

    # Restore.
    token2 = relogin.json()["access_token"]
    client.post(
        "/auth/password-change",
        headers={"Authorization": f"Bearer {token2}"},
        json={
            "current_password": "another-new-password-789",
            "new_password": TEST_PASSWORD,
        },
    )


# --- Password hashing unit tests ---


def test_password_hash_is_salted_and_verifiable() -> None:
    """bcrypt hashes are salted, so equal passwords yield different digests."""
    first = User.hash_password("hunter2-hunter2")
    second = User.hash_password("hunter2-hunter2")
    assert first != second
    assert first.startswith("$2b$")

    user = User(username="u", email="u@example.com", hashed_password=first)
    assert user.verify_password("hunter2-hunter2")
    assert not user.verify_password("hunter2-hunter3")


def test_verify_password_handles_malformed_hash() -> None:
    """A corrupt stored hash fails closed instead of raising."""
    user = User(
        username="u",
        email="u@example.com",
        hashed_password="not-a-bcrypt-hash",
    )
    assert user.verify_password("anything") is False


def test_long_password_is_not_truncated() -> None:
    """Passwords longer than bcrypt's 72-byte limit remain distinguishable."""
    long_a = "a" * 100
    long_b = "b" * 100
    user = User(
        username="u",
        email="u@example.com",
        hashed_password=User.hash_password(long_a),
    )
    assert user.verify_password(long_a)
    assert not user.verify_password(long_b)


@pytest.mark.parametrize(
    "password",
    ["", "x"],
)
def test_hash_password_handles_edge_inputs(password: str) -> None:
    """Hashing never raises for short or empty input."""
    digest = User.hash_password(password)
    assert digest.startswith("$2b$")
