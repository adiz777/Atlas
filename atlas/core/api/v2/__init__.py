"""Version 2 API routers for Project ATLAS core engine.

Registered under `/api/v2/` prefix in the FastAPI application.

Available routers:
- health: `/api/v2/health` - Health check endpoint

Module contents:
- health: V2 health check endpoint
"""

from atlas.core.api.v2.health import router

# Export router at package level for convenient import
__all__ = ["router"]
