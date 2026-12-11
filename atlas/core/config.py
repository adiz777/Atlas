"""Configuration for ATLAS core engine — environment variables with safe defaults."""

import os
from typing import Final

# Database configuration
DATABASE_URL: Final[str] = os.getenv(
    "ATLAS_DATABASE_URL",
    "sqlite:///atlas.db",
)

# Environment mode
ENVIRONMENT: Final[str] = os.getenv("ATLAS_ENV", "development")

# Enable FTS5 full-text search
ENABLE_FTS5: Final[bool] = os.getenv("ATLAS_ENABLE_FTS5", "1") not in ("0", "false", "False")

# Safe defaults for production
if ENVIRONMENT == "production":
    ENABLE_FTS5 = True  # FTS5 always on in production for content search

# CORS origins (comma-separated)
_CORS_ORIGINS = os.getenv("ATLAS_CORS_ORIGINS", "")
CORS_ORIGINS: Final[list[str]] = [
    origin.strip() for origin in _CORS_ORIGINS.split(",") if origin.strip()
]

# Logging configuration
LOG_LEVEL: Final[str] = os.getenv("ATLAS_LOG_LEVEL", "INFO")