"""atlas.core.api.v2 — Version 2 API routers for ATLAS core engine.

Registered under `/api/v2/` prefix in the FastAPI application.

Available routers:
- health: `/api/v2/health` — Health check endpoint
- content: `/api/v2/content` — Content CRUD and full-text search, plus the
  additive `/api/v2/content/stats` and `/api/v2/content/tags` endpoints

Module contents:
- health: V2 health check endpoint
- content: V2 content CRUD router
"""

from atlas.core.api.v2.content import router as content_router
from atlas.core.api.v2.health import router as health_router

__all__ = ["content_router", "health_router"]
