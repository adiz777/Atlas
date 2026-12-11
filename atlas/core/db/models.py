"""SQLModel models for the ATLAS core engine.

This module defines the persistence layer entities:

* :class:`Content` — content metadata indexed by SQLite FTS5.
* :class:`User` — user accounts with bcrypt password hashing.
* :class:`RoleAssignment` — per-user role grants.
* :class:`ApiKey` — hashed, revocable service-to-service credentials.
* :class:`RevokedToken` — JWT identifiers invalidated on logout.
* :class:`ContentPack` — content-pack manifests, lifecycle state and the
  metadata needed to verify and roll back an installed pack.
* :class:`CuisinePreference` — the user's per-cuisine enable/disable choice.

Passwords are stored exclusively as bcrypt hashes. The plaintext password is
never persisted, logged, or returned by any API response.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime

import bcrypt
from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

#: Namespace marker that identifies an ATLAS-issued API key.
API_KEY_NAMESPACE = "atlas"


def utcnow() -> datetime:
    """Return the current UTC time as a timezone-aware datetime.

    ``datetime.utcnow()`` is deprecated from Python 3.12 onwards and returns a
    naive datetime, which silently breaks comparisons against aware values.
    """
    return datetime.now(UTC)


class Content(SQLModel, table=True):
    """Content entity for ATLAS core engine.

    Maps to the 'content' relational table. Full-text search is provided
    via a separate FTS5 virtual table and triggers (set up in db.base).
    """

    __tablename__ = "content"

    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True, max_length=200)
    body: str = Field(index=True)
    tags: str | None = Field(default=None)
    created_at: datetime | None = Field(
        default_factory=utcnow,
    )

    def __repr__(self) -> str:
        return f"<Content(id={self.id}, title='{self.title}')>"


class User(SQLModel, table=True):
    """User entity for authentication and authorization.

    Maps to the 'users' relational table. Stores bcrypt-hashed passwords
    and supports role-based access control through :class:`RoleAssignment`.
    """

    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(
        max_length=64,
        unique=True,
        index=True,
        description="User username for login",
    )
    email: str = Field(
        max_length=128,
        unique=True,
        index=True,
        description="User email address",
    )
    hashed_password: str = Field(
        max_length=256,
        description="Bcrypt hash of the user password",
    )
    is_active: bool = Field(
        default=True,
        index=True,
        description="Whether the user account is active",
    )
    is_superuser: bool = Field(
        default=False,
        description="Whether the user has administrative privileges",
    )
    is_verified: bool = Field(
        default=False,
        description="Whether the user email is verified",
    )
    token_version: int = Field(
        default=0,
        description=(
            "Incremented whenever the password changes. Access tokens carry the "
            "version they were issued under, so bumping it invalidates every "
            "outstanding token for this account."
        ),
    )
    created_at: datetime | None = Field(
        default_factory=utcnow,
        description="Account creation timestamp",
    )
    updated_at: datetime | None = Field(
        default_factory=utcnow,
        description="Last update timestamp",
    )

    # --- Password handling ---

    @staticmethod
    def hash_password(plain_password: str) -> str:
        """Return a bcrypt hash for ``plain_password``.

        bcrypt silently truncates input beyond 72 bytes. ATLAS hashes the
        UTF-8 encoded password with SHA-256 first so that long passphrases
        remain distinguishable, then bcrypts the digest. The digest is
        base64-encoded (44 ASCII characters) to stay within the 72-byte limit.
        """
        digest = hashlib.sha256(plain_password.encode("utf-8")).digest()
        # bcrypt truncates at 72 bytes; base64 of a SHA-256 digest is 44 bytes.
        prepared = base64.b64encode(digest)
        return bcrypt.hashpw(prepared, bcrypt.gensalt()).decode("utf-8")

    def verify_password(self, plain_password: str) -> bool:
        """Verify ``plain_password`` against the stored bcrypt hash.

        Returns ``False`` rather than raising when the stored hash is
        malformed or truncated, so a corrupt record cannot crash the
        authentication path.
        """
        if not self.hashed_password:
            return False
        try:
            digest = hashlib.sha256(plain_password.encode("utf-8")).digest()
            prepared = base64.b64encode(digest)
            return bcrypt.checkpw(prepared, self.hashed_password.encode("utf-8"))
        except (ValueError, TypeError):
            # Malformed hash in the database — treat as a failed verification
            # rather than propagating an exception to the caller.
            return False

    def compute_password_hash(self, plain_password: str) -> None:
        """Compute and store the bcrypt hash of ``plain_password``.

        The account's token version is bumped so that every access token
        issued before the change stops authenticating.
        """
        self.hashed_password = self.hash_password(plain_password)
        self.token_version += 1
        self.updated_at = utcnow()

    @property
    def role(self) -> str:
        """Return the primary role derived from the superuser flag.

        Detailed role assignments live in :class:`RoleAssignment`; this
        property provides the coarse-grained administrative flag.
        """
        return "admin" if self.is_superuser else "authenticated"

    def __repr__(self) -> str:
        return f"<User(id={self.id}, username='{self.username}')>"


class RoleAssignment(SQLModel, table=True):
    """A role granted to a user.

    Maps to the 'role_assignments' table. Roles are stored as plain strings
    (e.g. ``admin``, ``editor``, ``viewer``) and resolved by the
    authorization dependencies.
    """

    __tablename__ = "role_assignments"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "role",
            name="uq_role_assignments_user_id_role",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        foreign_key="users.id",
        index=True,
        description="Owning user account",
    )
    role: str = Field(
        max_length=32,
        index=True,
        description="Role name (admin, editor, viewer, authenticated)",
    )
    granted_at: datetime | None = Field(
        default_factory=utcnow,
        description="Timestamp when the role was granted",
    )

    def __repr__(self) -> str:
        return f"<RoleAssignment(user_id={self.user_id}, role='{self.role}')>"


class ApiKey(SQLModel, table=True):
    """A hashed, revocable API key for service-to-service authentication.

    Only a short, non-secret *prefix* and a SHA-256 hash of the full key are
    stored. The plaintext key is returned exactly once, at creation time.
    Lookup is by prefix; verification uses a constant-time comparison.
    """

    __tablename__ = "api_keys"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(
        max_length=128,
        description="Human-readable label for the key",
    )
    prefix: str = Field(
        max_length=32,
        index=True,
        description="Non-secret prefix used to locate the key",
    )
    key_hash: str = Field(
        max_length=64,
        index=True,
        description="SHA-256 hash of the full plaintext key",
    )
    user_id: int | None = Field(
        default=None,
        foreign_key="users.id",
        index=True,
        description="User the key acts on behalf of",
    )
    is_active: bool = Field(
        default=True,
        index=True,
        description="Whether the key may still be used",
    )
    created_at: datetime | None = Field(
        default_factory=utcnow,
        description="Key creation timestamp",
    )
    last_used_at: datetime | None = Field(
        default=None,
        description="Timestamp of the most recent successful use",
    )
    expires_at: datetime | None = Field(
        default=None,
        description="Optional expiry timestamp",
    )

    # --- Key material helpers ---

    @staticmethod
    def generate_plaintext_key(prefix_length: int = 8) -> str:
        """Return a new random API key with a readable prefix.

        The format is ``atlas_<prefix>_<secret>`` where ``prefix`` is a random
        hex identifier that narrows lookups and ``secret`` is 32 URL-safe
        random bytes. The prefix is deliberately non-secret: it is stored in
        clear so that an operator can identify a key without being able to
        reconstruct it.
        """
        prefix = secrets.token_hex((prefix_length + 1) // 2)[:prefix_length]
        secret = secrets.token_urlsafe(32)
        return f"{API_KEY_NAMESPACE}_{prefix}_{secret}"

    @staticmethod
    def hash_key(plaintext_key: str) -> str:
        """Return the SHA-256 hex digest used for storage and comparison."""
        return hashlib.sha256(plaintext_key.encode("utf-8")).hexdigest()

    @staticmethod
    def extract_prefix(plaintext_key: str, prefix_length: int = 8) -> str:
        """Return the lookup prefix for a plaintext key.

        Returns an empty string when the value does not use the ATLAS key
        format, so a malformed key can never collide with a stored prefix.
        """
        if prefix_length <= 0:
            return ""
        marker = f"{API_KEY_NAMESPACE}_"
        if not plaintext_key.startswith(marker):
            return ""
        return plaintext_key[len(marker) :][:prefix_length]

    def verify_key(self, plaintext_key: str) -> bool:
        """Constant-time verification of ``plaintext_key`` against this record."""
        return hmac.compare_digest(
            self.hash_key(plaintext_key).encode("utf-8"),
            self.key_hash.encode("utf-8"),
        )

    def is_expired(self, now: datetime | None = None) -> bool:
        """Whether the key has passed its expiry timestamp."""
        if self.expires_at is None:
            return False
        reference = now or utcnow()
        expires_at = self.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        return expires_at <= reference

    def is_usable(self, now: datetime | None = None) -> bool:
        """Whether the key may currently authenticate a request."""
        return bool(self.is_active) and not self.is_expired(now)

    def __repr__(self) -> str:
        return f"<ApiKey(id={self.id}, name='{self.name}', prefix='{self.prefix}')>"


class RevokedToken(SQLModel, table=True):
    """A JWT identifier invalidated before its natural expiry.

    Logout records the token's ``jti`` here. The authentication dependency
    rejects any token whose identifier appears in this table.
    """

    __tablename__ = "revoked_tokens"

    id: int | None = Field(default=None, primary_key=True)
    jti: str = Field(
        max_length=64,
        unique=True,
        index=True,
        description="JWT ID claim of the revoked token",
    )
    user_id: int | None = Field(
        default=None,
        foreign_key="users.id",
        index=True,
        description="User the token was issued to",
    )
    revoked_at: datetime | None = Field(
        default_factory=utcnow,
        description="Timestamp of revocation",
    )
    expires_at: datetime | None = Field(
        default=None,
        description="Token expiry — used to prune stale revocation records",
    )

    def __repr__(self) -> str:
        return f"<RevokedToken(jti='{self.jti}', user_id={self.user_id})>"


class ContentPack(SQLModel, table=True):
    """A content pack offered to, or installed on, the ATLAS engine.

    Maps to the ``content_packs`` table. The row carries the validated
    manifest metadata, the lifecycle state of the pack, the expected and
    observed SHA-256 digests, the size reported before and after the
    download, and the licence and attribution metadata that must be
    surfaced to the user.

    The ``cuisines``, ``endpoints`` and ``dependencies`` columns hold
    compact JSON arrays so that the manifest round-trips without a
    separate join table; the service layer is the only writer and always
    stores them through :func:`json.dumps` / :func:`json.loads`.
    """

    __tablename__ = "content_packs"

    id: int | None = Field(default=None, primary_key=True)

    pack_id: str = Field(
        max_length=128,
        unique=True,
        index=True,
        description="Stable content-pack identifier (atlas.<cuisine>.<label>)",
    )
    name: str = Field(
        max_length=200,
        index=True,
        description="Human-readable pack name",
    )
    version: str = Field(
        max_length=64,
        description="SemVer version of the offered pack",
    )
    description: str = Field(
        description="Human-readable pack description",
    )
    cuisines: str = Field(
        default="[]",
        description="JSON array of the cuisines the pack covers",
    )
    license: str = Field(
        max_length=64,
        index=True,
        description="Canonical SPDX licence identifier",
    )
    license_category: str = Field(
        max_length=32,
        default="allowed",
        description=(
            "Licence assessment: allowed, review_copyleft or review_noncommercial"
        ),
    )
    attribution_required: bool = Field(
        default=False,
        description="Whether the pack licence requires attribution to be shown",
    )
    attribution: str | None = Field(
        default=None,
        description="Attribution text that must be displayed for this pack",
    )

    size_estimate: int = Field(
        default=0,
        description="Download size estimate in bytes, taken from the manifest",
    )
    size_actual: int | None = Field(
        default=None,
        description="Installed size in bytes, measured after installation",
    )
    download_size: int | None = Field(
        default=None,
        description="Number of bytes actually downloaded",
    )

    expected_hash: str = Field(
        max_length=80,
        description="Expected SHA-256 digest from the manifest (sha256:<hex>)",
    )
    actual_hash: str | None = Field(
        default=None,
        max_length=64,
        description="SHA-256 digest observed during the last verification",
    )
    installed_hash: str | None = Field(
        default=None,
        max_length=64,
        description=(
            "SHA-256 digest of the archive that is actually installed. It is "
            "recorded separately from 'expected_hash' so that registering a "
            "newer manifest does not change what the installed files must "
            "match (D029)."
        ),
    )

    state: str = Field(
        default="discovered",
        index=True,
        description="Lifecycle state of the pack",
    )
    source_url: str | None = Field(
        default=None,
        description="Optional download URL declared by the manifest",
    )
    install_path: str | None = Field(
        default=None,
        description="Filesystem path of the installed pack directory",
    )
    installed_version: str | None = Field(
        default=None,
        max_length=64,
        description="Version of the pack that is currently installed",
    )
    endpoints: str = Field(
        default="[]",
        description="JSON array of the API endpoints the pack declares",
    )
    dependencies: str = Field(
        default="[]",
        description="JSON array of the pack identifiers this pack depends on",
    )
    release_date: str = Field(
        default="",
        max_length=32,
        description="ISO 8601 release date declared by the manifest",
    )
    enabled: bool = Field(
        default=True,
        index=True,
        description=(
            "Whether the pack is enabled. A pack is enabled while at least "
            "one of its cuisines is enabled; the per-cuisine preference "
            "itself is stored in the cuisine_preferences table (D030)."
        ),
    )

    confirmed_by: int | None = Field(
        default=None,
        foreign_key="users.id",
        index=True,
        description="User who confirmed the current download request",
    )
    confirmed_at: datetime | None = Field(
        default=None,
        description="Timestamp of the current confirmation",
    )
    installed_at: datetime | None = Field(
        default=None,
        description="Timestamp of the last successful installation",
    )
    last_error: str | None = Field(
        default=None,
        description="Description of the most recent failure, if any",
    )

    created_at: datetime | None = Field(default_factory=utcnow)
    updated_at: datetime | None = Field(default_factory=utcnow)

    def __repr__(self) -> str:
        return f"<ContentPack(pack_id='{self.pack_id}', state='{self.state}')>"


class CuisinePreference(SQLModel, table=True):
    """The user's per-cuisine enable/disable preference.

    Maps to the ``cuisine_preferences`` table. ``ARCHITECTURE.md`` lets a
    user enable or disable an entire cuisine category; a pack may declare
    more than one cuisine, so the preference is stored per cuisine rather
    than per pack. A cuisine with no row here is enabled — the table records
    only the choices the user has actually made (D030).

    The pack-level ``ContentPack.enabled`` flag is the denormalised result of
    these preferences: a pack is enabled while at least one of its cuisines
    is enabled. It is recomputed whenever a preference changes and whenever
    a manifest is registered, so the catalogue listing can filter on it
    without a join.
    """

    __tablename__ = "cuisine_preferences"

    cuisine: str = Field(
        primary_key=True,
        max_length=64,
        description="Normalised cuisine name",
    )
    enabled: bool = Field(
        default=True,
        description="Whether packs of this cuisine are offered to the user",
    )
    updated_at: datetime | None = Field(default_factory=utcnow)

    def __repr__(self) -> str:
        return f"<CuisinePreference(cuisine='{self.cuisine}', enabled={self.enabled})>"
