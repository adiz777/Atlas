"""Authentication and authorization dependencies for Project ATLAS Core Engine.

This module provides FastAPI dependency injection for authentication and
authorization, supporting Bearer tokens, API keys, and role-based access
control (RBAC).

Security properties enforced here:

* JWT signatures are verified with HS256 using the configured signing key.
* Expiration and issued-at claims are validated; expired tokens are rejected.
* Tokens revoked via logout are rejected even before their natural expiry.
* API keys are stored hashed and compared in constant time.
* Role checks are performed against the database, not against token claims,
  so a role change takes effect immediately.
"""

from __future__ import annotations

import datetime
import uuid
from collections.abc import Callable

import jwt as pyjwt
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session, select

from atlas.core.config import get_settings
from atlas.core.db.base import get_session
from atlas.core.db.models import (
    ApiKey,
    RevokedToken,
    RoleAssignment,
    User,
    utcnow,
)
from atlas.core.security.schemas import UserSummary

# --- Security Schemes ---

# Bearer token scheme for JWT access tokens.
bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="Bearer",
    description="JWT access token issued by POST /auth/login",
)

# API key header (for service-to-service or simple API key auth)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

#: JWT algorithm. Only HS256 is supported; the configuration layer rejects
#: any other value so that algorithm confusion is impossible.
ALGORITHM = "HS256"


def _unauthorized(detail: str) -> HTTPException:
    """Build a 401 response carrying the ``WWW-Authenticate`` header."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


# --- Token Utilities ---


def create_access_token(
    subject: str | int,
    *,
    username: str | None = None,
    roles: list[str] | None = None,
    token_version: int = 0,
    expires_delta: datetime.timedelta | None = None,
) -> str:
    """Create a JWT access token for the given subject.

    Args:
        subject: The token subject (typically the user id).
        username: Username embedded in the token for display purposes.
        roles: Role names embedded in the token for display purposes.
        token_version: The account's current token version. The version is
            embedded in the token so that a password change (which bumps the
            stored version) invalidates every previously issued token.
        expires_delta: Optional timedelta for token expiration.

    Returns:
        Encoded JWT string.
    """
    settings = get_settings()
    now = utcnow()
    expire = now + (
        expires_delta
        if expires_delta is not None
        else datetime.timedelta(minutes=settings.access_token_expire_minutes)
    )

    to_encode: dict[str, object] = {
        "exp": expire,
        "iat": now,
        "sub": str(subject),
        "jti": uuid.uuid4().hex,
        "ver": token_version,
    }
    if username is not None:
        to_encode["username"] = username
    if roles is not None:
        to_encode["roles"] = list(roles)

    return pyjwt.encode(to_encode, settings.jwt_secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token.

    Args:
        token: The JWT token string.

    Returns:
        The decoded claim set.

    Raises:
        HTTPException: 401 if the token is invalid, expired or malformed.
    """
    if not token:
        raise _unauthorized("Not authenticated")

    settings = get_settings()
    try:
        return pyjwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except pyjwt.ExpiredSignatureError as exc:
        raise _unauthorized("Token has expired") from exc
    except pyjwt.InvalidTokenError as exc:
        # Do not leak the underlying validation error — it can assist an
        # attacker in probing the token format.
        raise _unauthorized("Invalid authentication token") from exc


def revoke_token(
    session: Session,
    claims: dict,
    user_id: int | None = None,
) -> bool:
    """Record a token as revoked so it cannot be used again.

    Returns ``True`` if a revocation record was created, ``False`` if the
    token was already revoked.
    """
    jti = claims.get("jti")
    if not jti:
        return False

    existing = session.exec(select(RevokedToken).where(RevokedToken.jti == jti)).first()
    if existing:
        return False

    expires_at = None
    exp = claims.get("exp")
    if isinstance(exp, (int, float)):
        expires_at = datetime.datetime.fromtimestamp(exp, datetime.UTC)

    session.add(
        RevokedToken(
            jti=str(jti),
            user_id=user_id,
            expires_at=expires_at,
        )
    )
    session.commit()
    return True


def is_token_revoked(session: Session, claims: dict) -> bool:
    """Whether the token identified by ``claims`` has been revoked."""
    jti = claims.get("jti")
    if not jti:
        return False
    found = session.exec(
        select(RevokedToken).where(RevokedToken.jti == str(jti))
    ).first()
    return found is not None


# --- Role Helpers ---


def _token_version_is_current(claims: dict, user: User) -> bool:
    """Whether the token was issued under the account's current token version.

    Tokens minted before a password change carry a lower ``ver`` claim, so
    they stop authenticating as soon as the stored version is bumped.
    """
    raw = claims.get("ver", 0)
    try:
        version = int(raw)
    except (TypeError, ValueError):
        return False
    return version == user.token_version


def get_user_roles(session: Session, user: User) -> list[str]:
    """Return the effective role names for ``user``.

    The result always includes ``authenticated`` for an active user. Superusers
    additionally receive the ``admin`` role.
    """
    roles: list[str] = []

    if user.is_superuser:
        roles.append(UserRole.ADMIN)

    assignments = session.exec(
        select(RoleAssignment).where(RoleAssignment.user_id == user.id)
    ).all()
    for assignment in assignments:
        if assignment.role not in roles:
            roles.append(assignment.role)

    if UserRole.AUTHENTICATED not in roles:
        roles.append(UserRole.AUTHENTICATED)

    return roles


def build_user_summary(session: Session, user: User) -> UserSummary:
    """Build the public representation of ``user``."""
    return UserSummary(
        id=user.id or 0,
        username=user.username,
        email=user.email,
        is_active=bool(user.is_active),
        roles=get_user_roles(session, user),
    )


# --- Authentication Dependencies ---


async def _resolve_bearer_user(
    credentials: HTTPAuthorizationCredentials | None,
    session: Session,
) -> UserSummary:
    """Resolve the authenticated user from a Bearer token.

    The token signature, expiry and revocation state are all verified, and
    the user is re-read from the database so that deactivated accounts and
    role changes take effect without waiting for token expiry.
    """
    if credentials is None or not credentials.credentials:
        raise _unauthorized("Not authenticated")

    claims = decode_access_token(credentials.credentials)

    if is_token_revoked(session, claims):
        raise _unauthorized("Token has been revoked")

    subject = claims.get("sub")
    if subject is None:
        raise _unauthorized("Invalid authentication token")

    try:
        user_id = int(subject)
    except (TypeError, ValueError) as exc:
        raise _unauthorized("Invalid authentication token") from exc

    user = session.get(User, user_id)
    if user is None:
        raise _unauthorized("User not found")

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    if not _token_version_is_current(claims, user):
        # The account's password changed after this token was issued, so the
        # token is no longer trustworthy.
        raise _unauthorized("Token has been revoked")

    return build_user_summary(session, user)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    session: Session = Depends(get_session),
) -> UserSummary:
    """Resolve the authenticated user from a Bearer token.

    This dependency is deliberately Bearer-only: the ``/auth`` surface
    manages the token lifecycle (logout, password change) and therefore needs
    the token's own claims. Use [`get_authenticated_user`] for the versioned
    API, which also accepts an API key.
    """
    return await _resolve_bearer_user(credentials, session)


async def get_current_user_claims(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    session: Session = Depends(get_session),
) -> dict:
    """Return the decoded claims of the presented Bearer token.

    Used by routes that need the raw claims (notably logout, which needs the
    ``jti`` to revoke the token).
    """
    if credentials is None or not credentials.credentials:
        raise _unauthorized("Not authenticated")

    claims = decode_access_token(credentials.credentials)

    if is_token_revoked(session, claims):
        raise _unauthorized("Token has been revoked")

    return claims


async def _resolve_api_key_user(api_key: str | None, session: Session) -> UserSummary:
    """Resolve the authenticated user from an API key.

    The key is looked up by its non-secret prefix and verified with a
    constant-time comparison against the stored hash. Raises 401 for any
    missing, unknown, revoked or expired key.
    """
    if not api_key:
        raise _unauthorized("Not authenticated")

    settings = get_settings()
    prefix = ApiKey.extract_prefix(api_key, settings.api_key_prefix_length)

    candidates = session.exec(select(ApiKey).where(ApiKey.prefix == prefix)).all()

    # Every candidate is verified, even after a match is found, so that the
    # work performed does not depend on where the match sits in the list.
    matched: ApiKey | None = None
    for candidate in candidates:
        if candidate.verify_key(api_key) and matched is None:
            matched = candidate

    if matched is None:
        raise _unauthorized("Invalid API key")

    if not matched.is_usable():
        raise _unauthorized("API key is inactive or expired")

    if matched.user_id is None:
        raise _unauthorized("API key is not associated with a user")

    user = session.get(User, matched.user_id)
    if user is None:
        raise _unauthorized("User not found")

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    matched.last_used_at = utcnow()
    session.add(matched)
    session.commit()

    return build_user_summary(session, user)


async def get_api_key(
    api_key: str | None = Security(api_key_header),
    session: Session = Depends(get_session),
) -> UserSummary:
    """Authenticate via an API key supplied in the ``X-API-Key`` header.

    The key is looked up by its non-secret prefix and verified with a
    constant-time comparison against the stored hash. Raises 401 for any
    missing, unknown, revoked or expired key.
    """
    return await _resolve_api_key_user(api_key, session)


async def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    api_key: str | None = Security(api_key_header),
    session: Session = Depends(get_session),
) -> UserSummary:
    """Resolve the caller from either a Bearer token or an API key.

    The versioned API (``/api/v1``, ``/api/v2``) is consumed by two very
    different kinds of client: a browser session that holds a JWT, and the
    native desktop client that holds a long-lived API key in the operating
    system's credential store. Both authenticate to the same routes with the
    same authority — the roles of the account the credential belongs to.

    A presented Bearer token always wins: if it is present but invalid the
    request is rejected rather than silently falling back to an API key, so
    a stale token can never be masked by a valid key.
    """
    if credentials is not None and credentials.credentials:
        return await _resolve_bearer_user(credentials, session)
    if api_key:
        return await _resolve_api_key_user(api_key, session)
    raise _unauthorized("Not authenticated")


# --- Authorization Dependencies ---


class UserRole:
    """Role constants for the ATLAS application."""

    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"
    AUTHENTICATED = "authenticated"


def check_scopes(
    current_user: UserSummary,
    required_scopes: list[str],
) -> UserSummary:
    """Verify that ``current_user`` holds every required scope.

    Raises:
        HTTPException: 403 when the user is missing a required scope.
    """
    if not required_scopes:
        return current_user

    granted = set(current_user.roles)
    missing = [scope for scope in required_scopes if scope not in granted]

    if missing:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Insufficient permissions — missing role(s): "
                + ", ".join(sorted(missing))
            ),
        )

    return current_user


def with_scopes(*scopes: str) -> Callable[..., UserSummary]:
    """Create a dependency that enforces the given scopes.

    The dependency accepts either credential form — a Bearer token or an
    ``X-API-Key`` header — because the versioned API is consumed by browser
    sessions and by native clients alike.

    Usage:
        @app.get("/admin")
        async def admin_endpoint(
            user: UserSummary = Depends(with_scopes(UserRole.ADMIN)),
        ) -> dict:
            ...
    """
    required = list(scopes)

    def dependency(
        current_user: UserSummary = Depends(get_authenticated_user),
    ) -> UserSummary:
        return check_scopes(current_user, required)

    return dependency
