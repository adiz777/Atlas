"""Configuration for ATLAS core engine — environment variables with safe defaults.

Security-critical settings fail closed:

* In ``production`` the JWT signing key **must** be supplied explicitly via
  ``ATLAS_SECRET_KEY``. The process refuses to start without it rather than
  silently falling back to a well-known development key.
* The development fallback key exists only to keep local iteration frictionless
  and emits a warning whenever it is used.
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass
from functools import lru_cache
from typing import Final

#: Minimum accepted length (in characters) for the JWT signing key in
#: production. 32 bytes is the minimum recommended size for an HS256 key.
MIN_SECRET_KEY_LENGTH: Final[int] = 32

#: Accepted bounds for the API key lookup-prefix length. The prefix is a
#: non-secret index used to narrow the candidate set before the constant-time
#: hash comparison; too short would collapse the index, too long would make
#: prefixes needlessly distinctive.
MIN_API_KEY_PREFIX_LENGTH: Final[int] = 4
MAX_API_KEY_PREFIX_LENGTH: Final[int] = 32

#: Key used only when ``ATLAS_ENV`` is not ``production`` and no explicit
#: signing key has been configured.
DEV_SECRET_KEY: Final[str] = "atlas-dev-secret-key-change-in-production"  # noqa: S105

_TRUTHY: Final[frozenset[str]] = frozenset({"1", "true", "yes", "on"})
_FALSY: Final[frozenset[str]] = frozenset({"0", "false", "no", "off"})


def _read_bool(name: str, default: bool) -> bool:
    """Read a boolean environment variable, tolerating common spellings."""
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in _TRUTHY:
        return True
    if value in _FALSY:
        return False
    raise RuntimeError(
        f"Environment variable {name} must be a boolean value, got {raw!r}"
    )


def _read_int(name: str, default: int) -> int:
    """Read an integer environment variable, failing loudly on bad input."""
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(
            f"Environment variable {name} must be an integer, got {raw!r}"
        ) from exc


def _read_csv(name: str, default: str = "") -> tuple[str, ...]:
    """Read a comma-separated environment variable into a tuple."""
    raw = os.getenv(name, default)
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def _read_bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    """Read an integer environment variable constrained to an inclusive range."""
    value = _read_int(name, default)
    if not minimum <= value <= maximum:
        raise RuntimeError(
            f"Environment variable {name} must be between {minimum} and {maximum}, "
            f"got {value}"
        )
    return value


@dataclass(frozen=True)
class Settings:
    """Immutable snapshot of the core engine configuration."""

    environment: str
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int
    refresh_token_expire_minutes: int
    session_expire_minutes: int
    api_key_prefix_length: int
    cors_origins: tuple[str, ...]
    enable_fts5: bool
    log_level: str
    content_root: str
    content_pack_source: str | None

    @property
    def is_production(self) -> bool:
        """Whether the engine is running with production hardening enabled."""
        return self.environment == "production"

    @property
    def uses_development_secret(self) -> bool:
        """Whether the built-in development signing key is in use."""
        return self.jwt_secret_key == DEV_SECRET_KEY


def _resolve_secret_key(environment: str) -> str:
    """Resolve the JWT signing key, refusing to guess in production."""
    configured = os.getenv("ATLAS_SECRET_KEY", "").strip()
    if configured:
        if environment == "production" and len(configured) < MIN_SECRET_KEY_LENGTH:
            raise RuntimeError(
                "ATLAS_SECRET_KEY must be at least "
                f"{MIN_SECRET_KEY_LENGTH} characters in production "
                f"(got {len(configured)} characters)"
            )
        return configured

    if environment == "production":
        raise RuntimeError(
            "ATLAS_SECRET_KEY is required when ATLAS_ENV=production. "
            "Refusing to start with the development signing key."
        )

    warnings.warn(
        "Using the built-in development JWT signing key. "
        "Set ATLAS_SECRET_KEY before deploying anywhere shared.",
        RuntimeWarning,
        stacklevel=2,
    )
    return DEV_SECRET_KEY


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached settings snapshot.

    Raises:
        RuntimeError: If the configuration is invalid or, in production, the
            JWT signing key is missing or too short.
    """
    environment = os.getenv("ATLAS_ENV", "development").strip().lower()
    if not environment:
        raise RuntimeError("ATLAS_ENV must not be empty")

    algorithm = os.getenv("ATLAS_JWT_ALGORITHM", "HS256").strip()
    if algorithm != "HS256":
        # Only HS256 is supported; allowing arbitrary algorithm strings from the
        # environment would open the door to algorithm-confusion attacks.
        raise RuntimeError(f"ATLAS_JWT_ALGORITHM must be 'HS256', got {algorithm!r}")

    access_token_expire_minutes = _read_int("ATLAS_ACCESS_TOKEN_EXPIRE_MINUTES", 60)
    if access_token_expire_minutes <= 0:
        raise RuntimeError(
            "ATLAS_ACCESS_TOKEN_EXPIRE_MINUTES must be a positive integer, "
            f"got {access_token_expire_minutes}"
        )

    content_root = os.getenv("ATLAS_CONTENT_ROOT", "content").strip()
    if not content_root:
        raise RuntimeError("ATLAS_CONTENT_ROOT must not be empty")

    # The pack source is opt-in: while it is unset the engine refuses every
    # download rather than reaching out to an unknown location. Only the
    # local mirror transport ships with the engine, so enabling it never
    # pulls anything from the network.
    raw_pack_source = os.getenv("ATLAS_CONTENT_PACK_SOURCE", "").strip()
    content_pack_source = raw_pack_source or None

    return Settings(
        environment=environment,
        database_url=os.getenv("ATLAS_DATABASE_URL", "sqlite:///atlas.db"),
        jwt_secret_key=_resolve_secret_key(environment),
        jwt_algorithm=algorithm,
        access_token_expire_minutes=access_token_expire_minutes,
        refresh_token_expire_minutes=_read_int(
            "ATLAS_REFRESH_TOKEN_EXPIRE_MINUTES", 60 * 24 * 7
        ),
        session_expire_minutes=_read_int("ATLAS_SESSION_EXPIRE_MINUTES", 60 * 24),
        api_key_prefix_length=_read_bounded_int(
            "ATLAS_API_KEY_PREFIX_LENGTH",
            8,
            MIN_API_KEY_PREFIX_LENGTH,
            MAX_API_KEY_PREFIX_LENGTH,
        ),
        cors_origins=_read_csv("ATLAS_CORS_ORIGINS"),
        enable_fts5=_read_bool("ATLAS_ENABLE_FTS5", True),
        log_level=os.getenv("ATLAS_LOG_LEVEL", "INFO").strip().upper(),
        content_root=content_root,
        content_pack_source=content_pack_source,
    )


def reset_settings_cache() -> None:
    """Clear the cached settings snapshot (used by tests)."""
    get_settings.cache_clear()


# Backwards-compatible module-level constants. These reflect the settings at
# import time; prefer injecting `get_settings()` where dynamic behaviour is
# required.
ENVIRONMENT: Final[str] = os.getenv("ATLAS_ENV", "development")
DATABASE_URL: Final[str] = os.getenv("ATLAS_DATABASE_URL", "sqlite:///atlas.db")
ENABLE_FTS5: Final[bool] = os.getenv("ATLAS_ENABLE_FTS5", "1") not in (
    "0",
    "false",
    "False",
)
CORS_ORIGINS: Final[list[str]] = list(_read_csv("ATLAS_CORS_ORIGINS"))
LOG_LEVEL: Final[str] = os.getenv("ATLAS_LOG_LEVEL", "INFO").strip().upper()
