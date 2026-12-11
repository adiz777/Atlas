"""Version 1 content-pack router for the ATLAS core engine.

Registered under `/api/v1/` prefix in the FastAPI application.

The route definitions are shared with v2 through
:func:`atlas.core.api.content_packs.build_content_packs_router`, so the two
versions can only differ by *additions* — the policy described in
:mod:`atlas.core.api.versioning`.
"""

from atlas.core.api.content_packs import build_content_packs_router

router = build_content_packs_router("v1")

__all__ = ["router"]
