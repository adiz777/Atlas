"""FastAPI application factory for Project ATLAS core engine."""

from fastapi import FastAPI

from atlas.core.db.base import create_db_and_tables, engine
from atlas.core.api.v1.health import router as v1_health_router
from atlas.core.api.v2.health import router as v2_health_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    # Initialize database tables (development) + FTS5 setup
    create_db_and_tables()

    app = FastAPI(
        title="Atlas Core Engine",
        description="Modular monolith core engine — FastAPI backend for ATLAS offline-first platform",
        version="0.1.0",
    )

    # Include versioned API routers
    app.include_router(v1_health_router, prefix="/api/v1")
    app.include_router(v2_health_router, prefix="/api/v2")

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
