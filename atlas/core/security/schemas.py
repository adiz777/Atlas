"""Pydantic schemas for Project ATLAS Authentication and Authorization.

These are the wire contracts for the auth API. Request/response schemas never
expose password material or token secrets beyond the token issued at login.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserRole(BaseModel):
    """Role assignment for a user."""

    role: str = Field(..., description="Role name (admin, editor, viewer)")
    granted_at: str = Field(..., description="ISO timestamp when role was granted")


class UserSummary(BaseModel):
    """Minimal user info for JWT tokens and API responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Database primary key")
    username: str = Field(..., min_length=1, max_length=64)
    email: str | None = Field(None, max_length=128, description="User email")
    is_active: bool = Field(True, description="Whether the user account is active")
    roles: list[str] = Field(
        default_factory=list,
        description="List of assigned role names",
    )


class LoginRequest(BaseModel):
    """Request body for user login."""

    username: str = Field(..., min_length=1, max_length=64, description="Username")
    password: str = Field(..., min_length=1, description="Plaintext password")

    model_config = {
        "json_schema_extra": {
            "example": {
                "username": "demo_user",
                # Documentation placeholder — never a real credential.
                "password": "example-password",
            }
        }
    }


class LoginResponse(BaseModel):
    """Response body for successful login."""

    access_token: str = Field(..., description="JWT bearer token")
    token_type: str = Field(default="bearer", description="Token type")
    expires_in: int = Field(..., description="Token lifetime in seconds")
    user: UserSummary = Field(..., description="Authenticated user profile")

    model_config = {
        "json_schema_extra": {
            "example": {
                # Truncated, non-functional JWT used for documentation only.
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "token_type": "bearer",
                "expires_in": 3600,
                "user": {
                    "id": 1,
                    "username": "demo_user",
                    "email": "demo@example.com",
                    "roles": ["editor"],
                },
            }
        }
    }


class TokenPayload(BaseModel):
    """Decoded JWT token payload claims.

    Every field except ``roles`` and ``jti`` is guaranteed to be present in
    tokens minted by :func:`atlas.core.security.dependencies.create_access_token`.
    """

    model_config = ConfigDict(extra="allow")

    sub: str = Field(..., description="Subject (user identifier)")
    username: str | None = Field(None, description="Username the token was issued for")
    roles: list[str] = Field(
        default_factory=list,
        description="User roles/permissions",
    )
    exp: int = Field(
        ...,
        description="Expiration time (UTC epoch seconds)",
    )
    iat: int = Field(
        ...,
        description="Issued-at time (UTC epoch seconds)",
    )
    jti: str | None = Field(
        None,
        description="JWT ID for token revocation tracking",
    )
    ver: int = Field(
        0,
        description=(
            "Token version of the account the token was issued under. A "
            "password change bumps the stored version and invalidates every "
            "token issued under an older version."
        ),
    )


class PasswordChangeRequest(BaseModel):
    """Request body for changing user password."""

    current_password: str = Field(..., min_length=1, description="Current password")
    new_password: str = Field(..., min_length=8, description="New password")

    model_config = {
        "json_schema_extra": {
            "example": {
                # Documentation placeholders — never real credentials.
                "current_password": "example-current-password",
                "new_password": "example-new-password",
            }
        }
    }


class PermissionCheck(BaseModel):
    """Result of a permission check."""

    allowed: bool = Field(..., description="Whether the operation is allowed")
    reason: str | None = Field(None, description="Reason if denied")
    suggested_roles: list[str] = Field(
        default_factory=list,
        description="Roles that would allow this operation",
    )


class ApiKeyCreateRequest(BaseModel):
    """Request body for minting a new API key."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Human-readable label for the key",
    )
    expires_at: datetime | None = Field(None, description="Optional expiry timestamp")

    @field_validator("expires_at")
    @classmethod
    def _expiry_must_be_in_the_future(cls, value: datetime | None) -> datetime | None:
        """Reject an expiry that is already in the past.

        Such a key would be minted already dead, which is almost always a
        caller mistake rather than an intent.
        """
        if value is None:
            return None
        expiry = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        if expiry <= datetime.now(UTC):
            raise ValueError("expires_at must be in the future")
        return value


class ApiKeyResponse(BaseModel):
    """An API key record.

    The plaintext key is only ever present in :class:`ApiKeyCreatedResponse`.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Database primary key")
    name: str = Field(..., description="Human-readable label")
    prefix: str = Field(..., description="Non-secret lookup prefix")
    is_active: bool = Field(..., description="Whether the key is usable")
    created_at: datetime | None = Field(None, description="Creation timestamp")
    last_used_at: datetime | None = Field(None, description="Last use timestamp")
    expires_at: datetime | None = Field(None, description="Expiry timestamp")


class ApiKeyCreatedResponse(ApiKeyResponse):
    """Response returned once, immediately after an API key is created."""

    key: str = Field(
        ...,
        description=("Plaintext API key — shown once and never retrievable again"),
    )


class LogoutResponse(BaseModel):
    """Response confirming a successful logout."""

    status: str = Field(..., description="Outcome of the logout request")
    revoked: bool = Field(..., description="Whether a token was actually revoked")
