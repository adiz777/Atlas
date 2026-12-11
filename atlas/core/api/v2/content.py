"""Version 2 content CRUD router for the ATLAS core engine.

Registered under `/api/v2/` prefix in the FastAPI application.

v2 exposes the same content surface as v1 plus two additive endpoints:

* ``GET /api/v2/content/stats`` — aggregate library statistics
* ``GET /api/v2/content/tags``  — every tag with its usage count

The shared route definitions come from
:func:`atlas.core.api.content.build_content_router`, so v1 and v2 cannot
drift apart by accident.
"""

from atlas.core.api.content import build_content_router

router = build_content_router("v2", include_extras=True)

__all__ = ["router"]
