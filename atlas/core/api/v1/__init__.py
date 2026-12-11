"""atlas.core.api.v1 — Versioned API routers for ATLAS core engine.

Each router module under this package is included in
*atlas.core.app* with a `/api/v1` prefix.

Available routers:
- health: `/api/v1/health` — Health check endpoint
- content: `/api/v1/content` — Content CRUD and full-text search
- content_packs: `/api/v1/content-packs` — Content-pack manifest, download
  orchestration and integrity verification
"""

from .content import router as content_router
from .content_packs import router as content_packs_router
from .health import router as health_router

__all__ = ["content_packs_router", "content_router", "health_router"]
