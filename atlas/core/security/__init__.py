"""Authentication module for Project ATLAS Core Engine.

Exports the router and authentication infrastructure for inclusion
in the FastAPI application.

Usage:
    from atlas.core.security import router as auth_router
    app.include_router(auth_router, prefix="/auth")
"""

from atlas.core.security.auth_routes import router
from atlas.core.security.dependencies import (
    UserRole,
    check_scopes,
    create_access_token,
    decode_access_token,
    get_api_key,
    get_authenticated_user,
    get_current_user,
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
    TokenPayload,
    UserSummary,
)
from atlas.core.security.schemas import (
    UserRole as UserRoleSchema,
)

__all__ = [
    "ApiKeyCreateRequest",
    "ApiKeyCreatedResponse",
    "ApiKeyResponse",
    "LoginRequest",
    "LoginResponse",
    "LogoutResponse",
    "PasswordChangeRequest",
    "PermissionCheck",
    "TokenPayload",
    "UserRole",
    "UserRoleSchema",
    "UserSummary",
    "check_scopes",
    "create_access_token",
    "decode_access_token",
    "get_api_key",
    "get_authenticated_user",
    "get_current_user",
    "router",
    "with_scopes",
]
