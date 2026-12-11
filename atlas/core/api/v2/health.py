"""Version 2 API routers for ATLAS core engine — v2.

Registered under `/api/v2/` prefix in the FastAPI application.
"""

from fastapi import APIRouter, Depends, status
from sqlmodel import Session, select

from atlas.core.db.base import get_session
from atlas.core.db.models import Content  # noqa: F401 – used in type hints below


router = APIRouter(tags=["api v2"])


@router.get(
    "/health",
    summary="Health check at API v2",
    description="Verify the API and database are operational.",
    status_code=status.HTTP_200_OK,
)
async def v2_health_check(session: Session = Depends(get_session)) -> dict[str, str]:
    """Return basic health status for the v2 API."""
    # Verify database is operational by querying Content table
    statement = select(Content).limit(1)
    result = session.exec(statement).first()
    return {"status": "ok", "service": "atlas-core", "database": "connected"}