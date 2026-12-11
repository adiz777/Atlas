"""Authentication and authorization routes for Project ATLAS Core Engine.

FastAPI routes for:
- User login with credential verification
- Token logout / revocation
- Current user info retrieval
- Password change
- Role/permission management
- API key management

All routes below ``/auth`` except the login endpoint require a valid Bearer
token. The login endpoint is the only route that accepts credentials.
"""

from __future__ import annotations

import base64
import hashlib

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from atlas.core.config import get_settings
from atlas.core.db.base import get_session
from atlas.core.db.models import (
    ApiKey,
    RoleAssignment,
    User,
    utcnow,
)
from atlas.core.security.dependencies import (
    UserRole,
    build_user_summary,
    create_access_token,
    get_api_key,
    get_current_user,
    get_current_user_claims,
    get_user_roles,
    revoke_token,
    with_scopes,
)
from atlas.core.security.schemas import (
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ApiKeyResponse,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    PasswordChangeRequest,
    PermissionCheck,
    UserSummary,
)
from atlas.core.security.schemas import (
    UserRole as UserRoleSchema,
)

router = APIRouter(tags=["auth"])

#: A pre-computed bcrypt hash used to equalise the cost of a login attempt
#: for an unknown username against one for a known username with a wrong
#: password. Without it, response time alone would reveal which usernames
#: exist.
_DUMMY_PASSWORD_HASH = User.hash_password("atlas-timing-equalisation-placeholder")


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="User login",
)
async def login(
    *,
    session: Session = Depends(get_session),
    form_data: LoginRequest,
) -> LoginResponse:
    """Authenticate a user and return an access token.

    Returns 401 with a generic message for both an unknown username and an
    incorrect password, so the endpoint cannot be used to enumerate accounts.
    """
    statement = select(User).where(User.username == form_data.username)
    user = session.exec(statement).first()

    if user is None:
        # Spend the same bcrypt time as a real verification would.
        bcrypt.checkpw(
            base64.b64encode(hashlib.sha256(form_data.password.encode()).digest()),
            _DUMMY_PASSWORD_HASH.encode(),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.verify_password(form_data.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    roles = get_user_roles(session, user)

    if user.id is None:
        # A persisted user always has an id; a missing one means the row was
        # never flushed and cannot identify a token subject.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="User record is incomplete",
        )

    access_token = create_access_token(
        subject=user.id,
        username=user.username,
        roles=roles,
        token_version=user.token_version,
    )

    settings = get_settings()
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",  # noqa: S106 - OAuth2 token type, not a secret
        expires_in=settings.access_token_expire_minutes * 60,
        user=build_user_summary(session, user),
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="User logout",
)
async def logout(
    *,
    session: Session = Depends(get_session),
    claims: dict = Depends(get_current_user_claims),
) -> LogoutResponse:
    """Revoke the presented access token.

    The token identifier (``jti``) is recorded in the revocation table; any
    later request presenting that token is rejected even if it has not yet
    expired.
    """
    subject = claims.get("sub")
    user_id = None
    if subject is not None:
        try:
            user_id = int(subject)
        except (TypeError, ValueError):
            user_id = None

    revoked = revoke_token(session, claims, user_id=user_id)

    return LogoutResponse(
        status="logged_out",
        revoked=revoked,
    )


@router.get(
    "/me",
    summary="Get current user info",
)
async def read_current_user(
    current_user: UserSummary = Depends(get_current_user),
) -> UserSummary:
    """Return the profile of the authenticated user."""
    return current_user


@router.post(
    "/password-change",
    summary="Change password",
    status_code=status.HTTP_200_OK,
)
async def change_password(
    *,
    session: Session = Depends(get_session),
    password_change: PasswordChangeRequest,
    current_user: UserSummary = Depends(get_current_user),
) -> dict[str, str]:
    """Change the current user's password.

    The current password must be supplied. On success every outstanding
    token for the user is invalidated: the account's token version is bumped,
    and access tokens carry the version they were issued under.
    """
    statement = select(User).where(User.id == current_user.id)
    user = session.exec(statement).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if not user.verify_password(password_change.current_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    if password_change.current_password == password_change.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from the current password",
        )

    user.compute_password_hash(password_change.new_password)
    session.add(user)
    session.commit()

    return {
        "status": "password_changed",
        "detail": "Password changed successfully",
    }


@router.get(
    "/roles",
    response_model=list[UserRoleSchema],
    summary="List user roles",
)
async def list_roles(
    current_user: UserSummary = Depends(get_current_user),
) -> list[UserRoleSchema]:
    """Return the roles granted to the authenticated user."""
    granted_at = utcnow().isoformat()
    return [
        UserRoleSchema(role=role, granted_at=granted_at) for role in current_user.roles
    ]


@router.post(
    "/check-permission",
    summary="Check permission",
)
async def check_permission(
    *,
    current_user: UserSummary = Depends(get_current_user),
) -> PermissionCheck:
    """Report whether the authenticated user may perform admin operations."""
    allowed = UserRole.ADMIN in current_user.roles
    return PermissionCheck(
        allowed=allowed,
        reason=None if allowed else "Administrator role required",
        suggested_roles=[UserRole.ADMIN] if not allowed else [],
    )


# --- API key management ---


@router.post(
    "/api-keys",
    response_model=ApiKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an API key",
)
async def create_api_key(
    *,
    session: Session = Depends(get_session),
    payload: ApiKeyCreateRequest,
    current_user: UserSummary = Depends(get_current_user),
) -> ApiKeyCreatedResponse:
    """Mint a new API key for the authenticated user.

    The plaintext key is returned in this response only. It is stored hashed
    and cannot be retrieved again.
    """
    settings = get_settings()
    plaintext = ApiKey.generate_plaintext_key(settings.api_key_prefix_length)

    record = ApiKey(
        name=payload.name,
        prefix=ApiKey.extract_prefix(plaintext, settings.api_key_prefix_length),
        key_hash=ApiKey.hash_key(plaintext),
        user_id=current_user.id,
        expires_at=payload.expires_at,
    )
    session.add(record)
    session.commit()
    session.refresh(record)

    return ApiKeyCreatedResponse(
        id=record.id or 0,
        name=record.name,
        prefix=record.prefix,
        is_active=record.is_active,
        created_at=record.created_at,
        last_used_at=record.last_used_at,
        expires_at=record.expires_at,
        key=plaintext,
    )


@router.get(
    "/api-keys",
    response_model=list[ApiKeyResponse],
    summary="List API keys",
)
async def list_api_keys(
    *,
    session: Session = Depends(get_session),
    current_user: UserSummary = Depends(get_current_user),
) -> list[ApiKeyResponse]:
    """List the API keys belonging to the authenticated user."""
    records = session.exec(
        select(ApiKey).where(ApiKey.user_id == current_user.id)
    ).all()

    return [
        ApiKeyResponse(
            id=record.id or 0,
            name=record.name,
            prefix=record.prefix,
            is_active=record.is_active,
            created_at=record.created_at,
            last_used_at=record.last_used_at,
            expires_at=record.expires_at,
        )
        for record in records
    ]


@router.delete(
    "/api-keys/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke an API key",
)
async def revoke_api_key(
    *,
    key_id: int,
    session: Session = Depends(get_session),
    current_user: UserSummary = Depends(get_current_user),
) -> None:
    """Deactivate one of the authenticated user's API keys."""
    record = session.get(ApiKey, key_id)
    if record is None or record.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        )

    record.is_active = False
    session.add(record)
    session.commit()
    return None


@router.get(
    "/api-keys/whoami",
    summary="Identify the caller of an API key",
)
async def api_key_identity(
    current_user: UserSummary = Depends(get_api_key),
) -> UserSummary:
    """Return the identity associated with the presented ``X-API-Key``."""
    return current_user


@router.get(
    "/admin/users",
    response_model=list[UserSummary],
    summary="List all users (admin only)",
)
async def admin_list_users(
    *,
    session: Session = Depends(get_session),
    current_user: UserSummary = Depends(with_scopes(UserRole.ADMIN)),
) -> list[UserSummary]:
    """List every user account. Requires the ``admin`` role."""
    users = session.exec(select(User)).all()
    return [build_user_summary(session, user) for user in users]


@router.post(
    "/admin/users/{user_id}/roles/{role}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Grant a role to a user (admin only)",
)
async def admin_grant_role(
    *,
    user_id: int,
    role: str,
    session: Session = Depends(get_session),
    current_user: UserSummary = Depends(with_scopes(UserRole.ADMIN)),
) -> None:
    """Grant ``role`` to the user identified by ``user_id``."""
    if role not in {
        UserRole.ADMIN,
        UserRole.EDITOR,
        UserRole.VIEWER,
        UserRole.AUTHENTICATED,
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown role: {role}",
        )

    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    existing = session.exec(
        select(RoleAssignment)
        .where(RoleAssignment.user_id == user_id)
        .where(RoleAssignment.role == role)
    ).first()
    if existing is None:
        session.add(RoleAssignment(user_id=user_id, role=role))
        session.commit()

    return None
