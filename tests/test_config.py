"""Tests for the ATLAS configuration layer.

The configuration is the first line of defence for the auth stack: a
production deployment must never start with a well-known signing key.
"""

from __future__ import annotations

import importlib
import warnings

import pytest

from atlas.core import config as config_module


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """Ensure each test observes a freshly resolved settings snapshot."""
    config_module.reset_settings_cache()
    yield
    config_module.reset_settings_cache()


def test_development_uses_the_builtin_key_with_a_warning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Outside production the development key is allowed, but warned about."""
    monkeypatch.delenv("ATLAS_SECRET_KEY", raising=False)
    monkeypatch.setenv("ATLAS_ENV", "development")

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        settings = config_module.get_settings()

    assert settings.jwt_secret_key == config_module.DEV_SECRET_KEY
    assert settings.uses_development_secret
    assert any(issubclass(w.category, RuntimeWarning) for w in caught)


def test_production_requires_an_explicit_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production refuses to start without an explicit signing key."""
    monkeypatch.delenv("ATLAS_SECRET_KEY", raising=False)
    monkeypatch.setenv("ATLAS_ENV", "production")

    with pytest.raises(RuntimeError, match="ATLAS_SECRET_KEY is required"):
        config_module.get_settings()


def test_production_rejects_a_short_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production rejects a signing key that is too short for HS256."""
    monkeypatch.setenv("ATLAS_ENV", "production")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "too-short")

    with pytest.raises(RuntimeError, match="at least 32 characters"):
        config_module.get_settings()


def test_production_accepts_a_long_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production accepts an explicitly configured key of sufficient length."""
    monkeypatch.setenv("ATLAS_ENV", "production")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a" * 64)

    settings = config_module.get_settings()
    assert settings.is_production
    assert not settings.uses_development_secret


def test_configured_secret_is_used_verbatim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An explicitly configured key is used as-is in every environment."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        settings = config_module.get_settings()

    assert settings.jwt_secret_key == "a-unique-development-key"


def test_only_hs256_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    """An arbitrary JWT algorithm cannot be configured via the environment."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")
    monkeypatch.setenv("ATLAS_JWT_ALGORITHM", "none")

    with pytest.raises(RuntimeError, match="must be 'HS256'"):
        config_module.get_settings()


def test_boolean_environment_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Boolean environment variables accept the usual spellings."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")

    for raw, expected in (
        ("1", True),
        ("true", True),
        ("YES", True),
        ("on", True),
        ("0", False),
        ("false", False),
        ("No", False),
        ("off", False),
    ):
        monkeypatch.setenv("ATLAS_ENABLE_FTS5", raw)
        config_module.reset_settings_cache()
        assert config_module.get_settings().enable_fts5 is expected


def test_invalid_boolean_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """A malformed boolean environment variable fails loudly."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")
    monkeypatch.setenv("ATLAS_ENABLE_FTS5", "maybe")

    with pytest.raises(RuntimeError, match="must be a boolean"):
        config_module.get_settings()


def test_invalid_integer_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """A malformed integer environment variable fails loudly."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")
    monkeypatch.setenv("ATLAS_ACCESS_TOKEN_EXPIRE_MINUTES", "soon")

    with pytest.raises(RuntimeError, match="must be an integer"):
        config_module.get_settings()


def test_non_positive_token_expiry_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A non-positive access-token lifetime is rejected."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")
    monkeypatch.setenv("ATLAS_ACCESS_TOKEN_EXPIRE_MINUTES", "0")

    with pytest.raises(RuntimeError, match="must be a positive integer"):
        config_module.get_settings()


@pytest.mark.parametrize("raw", ["4", "8", "32"])
def test_api_key_prefix_length_is_bounded(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    """The API key lookup prefix length must stay inside safe bounds."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")
    monkeypatch.setenv("ATLAS_API_KEY_PREFIX_LENGTH", raw)

    settings = config_module.get_settings()
    assert settings.api_key_prefix_length == int(raw)


@pytest.mark.parametrize("raw", ["1", "2", "3", "33", "64", "1024"])
def test_api_key_prefix_length_outside_bounds_is_rejected(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    """A prefix that is too short or too long fails loudly."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")
    monkeypatch.setenv("ATLAS_API_KEY_PREFIX_LENGTH", raw)

    with pytest.raises(RuntimeError, match="ATLAS_API_KEY_PREFIX_LENGTH"):
        config_module.get_settings()


def test_cors_origins_are_parsed_as_a_csv(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CORS origins are parsed into a tuple of trimmed values."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")
    monkeypatch.setenv(
        "ATLAS_CORS_ORIGINS", "http://localhost:1420, http://127.0.0.1:1420"
    )

    settings = config_module.get_settings()
    assert settings.cors_origins == ("http://localhost:1420", "http://127.0.0.1:1420")


def test_cors_origins_default_to_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CORS stays disabled unless origins are configured explicitly."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")
    monkeypatch.delenv("ATLAS_CORS_ORIGINS", raising=False)

    assert config_module.get_settings().cors_origins == ()


def test_settings_snapshot_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    """The settings snapshot is cached until the cache is reset."""
    monkeypatch.setenv("ATLAS_ENV", "development")
    monkeypatch.setenv("ATLAS_SECRET_KEY", "a-unique-development-key")

    first = config_module.get_settings()
    monkeypatch.setenv("ATLAS_ACCESS_TOKEN_EXPIRE_MINUTES", "5")
    assert config_module.get_settings() is first

    config_module.reset_settings_cache()
    assert config_module.get_settings().access_token_expire_minutes == 5


def test_config_module_reimport_is_safe() -> None:
    """The module can be imported repeatedly without side effects."""
    module = importlib.import_module("atlas.core.config")
    assert module.get_settings is not None
