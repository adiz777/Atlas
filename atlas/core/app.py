"""FastAPI application factory for Project ATLAS core engine."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from atlas.core.api.errors import install_error_handlers
from atlas.core.api.v1.content import router as v1_content_router
from atlas.core.api.v1.content_packs import router as v1_content_packs_router
from atlas.core.api.v1.health import router as v1_health_router
from atlas.core.api.v2.content import router as v2_content_router
from atlas.core.api.v2.content_packs import router as v2_content_packs_router
from atlas.core.api.v2.health import router as v2_health_router
from atlas.core.config import get_settings
from atlas.core.db.base import create_db_and_tables
from atlas.core.security import router as auth_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    # Initialize database tables (development) + FTS5 setup
    create_db_and_tables()

    app = FastAPI(
        title="Atlas Core Engine",
        description=(
            "Modular monolith core engine — FastAPI backend for the ATLAS "
            "offline-first platform"
        ),
        version="0.1.0",
    )

    # CORS is opt-in: an empty origin list keeps the engine local-only.
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # Include versioned API routers. The content routers are built from a
    # single shared implementation, so v1 and v2 can only differ by additions.
    app.include_router(v1_health_router, prefix="/api/v1")
    app.include_router(v1_content_router, prefix="/api/v1")
    app.include_router(v1_content_packs_router, prefix="/api/v1")
    app.include_router(v2_health_router, prefix="/api/v2")
    app.include_router(v2_content_router, prefix="/api/v2")
    app.include_router(v2_content_packs_router, prefix="/api/v2")
    app.include_router(auth_router, prefix="/auth")

    # Versioned endpoints answer failures with the ATLAS error envelope.
    # The /auth surface keeps FastAPI's default {"detail": ...} shape.
    install_error_handlers(app)

    # Version discovery endpoint
    @app.get(
        "/api-versions",
        tags=["api"],
        summary="List available API versions",
    )
    async def api_versions() -> dict[str, list[dict[str, str]]]:
        """Return a list of available API versions and their status."""
        return {
            "versions": [
                {
                    "version": "v1",
                    "status": "stable",
                    "deprecated": "false",
                    "prefix": "/api/v1",
                },
                {
                    "version": "v2",
                    "status": "active",
                    "deprecated": "false",
                    "prefix": "/api/v2",
                },
            ]
        }

    # Health check endpoint (also at root /health)
    @app.get("/health", tags=["root"], summary="Health check")
    async def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "atlas-core"}

    # Root endpoint
    @app.get("/", tags=["root"], summary="Root API endpoint")
    async def root() -> dict[str, str]:
        return {
            "message": "Atlas Core Engine",
            "docs": "/docs",
            "api": "/api/v1/health",
        }

    return app


app = create_app()
