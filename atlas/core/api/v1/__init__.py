"""atlas.core.api.v1 — Versioned API routers for ATLAS core engine.

Each router module under this package is included in
*atlas.core.app* with a `/api/v1` prefix.
"""

# Include all v1 sub-routers directly in the package init
from .health import router as health_router

# Wire the v1 router into the package namespace so the app can include it
api_v1_router = health_router  # reuse the health router as the v1 API router
