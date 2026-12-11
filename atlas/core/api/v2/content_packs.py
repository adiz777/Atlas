"""Version 2 content-pack router for the ATLAS core engine.

Registered under `/api/v2/` prefix in the FastAPI application.

The route definitions are shared with v1 through
:func:`atlas.core.api.content_packs.build_content_packs_router`, so the two
versions can only differ by *additions* — the policy described in
:mod:`atlas.core.api.versioning`. Version 2 additionally exposes the
`/api/v2/content-packs/license-policy` endpoint, which lists the curated
SPDX licence catalogue the engine validates manifests against.
"""

from atlas.core.api.content_packs import build_content_packs_router

router = build_content_packs_router("v2", include_extras=True)

__all__ = ["router"]
