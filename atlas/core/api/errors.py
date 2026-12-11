"""Error envelope and exception handling for the ATLAS versioned API.

The contract standards in :mod:`atlas.core.api.versioning` require every
versioned endpoint to answer failures with::

    {"error": {"code": "ERR_xxx", "message": "..."}}

FastAPI's default failure body is ``{"detail": ...}``. The handlers installed
here bridge the two **for the versioned namespace only** (``/api/v1`` and
``/api/v2``). The authentication surface mounted at ``/auth`` keeps FastAPI's
default shape, so the auth contract established in T105 is preserved rather
than silently rewritten.

The same handlers translate the content service's domain errors into HTTP
responses: the service layer describes *what* went wrong with a status code
and a machine-readable code, and this module is the single place where those
domain errors become wire responses.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.exception_handlers import (
    http_exception_handler as default_http_exception_handler,
)
from fastapi.exception_handlers import (
    request_validation_exception_handler as default_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.responses import Response as FastAPIResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request as StarletteRequest

from atlas.core.services.content import ContentServiceError
from atlas.core.services.content_packs import ContentPackServiceError

#: URL prefixes covered by the versioned API contract.
VERSIONED_API_PREFIXES: tuple[str, ...] = ("/api/v1", "/api/v2")

#: Default error codes for the HTTP statuses the engine can emit.
_STATUS_ERROR_CODES: dict[int, str] = {
    400: "ERR_BAD_REQUEST",
    401: "ERR_UNAUTHORIZED",
    403: "ERR_FORBIDDEN",
    404: "ERR_NOT_FOUND",
    405: "ERR_METHOD_NOT_ALLOWED",
    409: "ERR_CONFLICT",
    413: "ERR_PAYLOAD_TOO_LARGE",
    415: "ERR_UNSUPPORTED_MEDIA_TYPE",
    422: "ERR_UNPROCESSABLE",
    429: "ERR_RATE_LIMITED",
    500: "ERR_INTERNAL",
}


class ApiError(HTTPException):
    """An HTTP error that carries a machine-readable ATLAS error code.

    Raising this from a route handler produces the contract error envelope
    with the supplied code instead of a generic status-derived code.
    """

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=message, headers=headers)
        self.code = code


class ErrorDetail(BaseModel):
    """The ``error`` member of the ATLAS error envelope."""

    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error description")


class ErrorEnvelope(BaseModel):
    """The ATLAS error envelope returned by every versioned endpoint."""

    error: ErrorDetail = Field(..., description="The error payload")


def status_code_to_error_code(status_code: int) -> str:
    """Return the default ATLAS error code for an HTTP status code."""
    return _STATUS_ERROR_CODES.get(status_code, "ERR_HTTP_ERROR")


def is_versioned_api_path(path: str) -> bool:
    """Whether ``path`` belongs to the versioned API namespace."""
    return any(
        path == prefix or path.startswith(f"{prefix}/")
        for prefix in VERSIONED_API_PREFIXES
    )


def error_envelope(code: str, message: str) -> dict[str, object]:
    """Build the contract error envelope body."""
    return {"error": {"code": code, "message": message}}


def _summarize_validation_errors(errors: Sequence[Any]) -> str:
    """Condense Pydantic validation errors into a single readable message.

    The contract envelope carries one message string, so the individual
    field errors are joined rather than returned as a structured list.
    """
    parts: list[str] = []
    for error in errors:
        if not isinstance(error, dict):
            parts.append(str(error))
            continue
        location_raw = error.get("loc", ())
        location = ".".join(str(item) for item in location_raw or ())
        message = str(error.get("msg", "Invalid value"))
        parts.append(f"{location}: {message}" if location else message)
    return "; ".join(parts) or "Request validation failed"


async def api_http_exception_handler(
    request: StarletteRequest, exc: Exception
) -> FastAPIResponse:
    """Return the contract error envelope for versioned routes.

    Routes outside the versioned namespace fall back to FastAPI's default
    handler, so the ``/auth`` surface keeps its existing response shape.
    """
    if not isinstance(exc, StarletteHTTPException):
        raise exc

    if not is_versioned_api_path(request.url.path):
        return await default_http_exception_handler(request, exc)

    code = (
        exc.code
        if isinstance(exc, ApiError)
        else status_code_to_error_code(exc.status_code)
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(code, str(exc.detail)),
        headers=exc.headers,
    )


async def api_validation_exception_handler(
    request: StarletteRequest, exc: Exception
) -> FastAPIResponse:
    """Return the contract error envelope for request validation failures."""
    if not isinstance(exc, RequestValidationError):
        raise exc

    if not is_versioned_api_path(request.url.path):
        return await default_validation_exception_handler(request, exc)

    return JSONResponse(
        status_code=422,
        content=error_envelope(
            "ERR_VALIDATION", _summarize_validation_errors(exc.errors())
        ),
    )


async def content_service_error_handler(
    request: StarletteRequest, exc: Exception
) -> FastAPIResponse:
    """Translate a content domain error into the contract error envelope."""
    if not isinstance(exc, ContentServiceError):
        raise exc

    if not is_versioned_api_path(request.url.path):
        return JSONResponse(
            status_code=500,
            content=error_envelope("ERR_INTERNAL", "Internal server error"),
        )

    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(exc.code, str(exc)),
    )


async def content_pack_service_error_handler(
    request: StarletteRequest, exc: Exception
) -> FastAPIResponse:
    """Translate a content-pack domain error into the contract error envelope."""
    if not isinstance(exc, ContentPackServiceError):
        raise exc

    if not is_versioned_api_path(request.url.path):
        return JSONResponse(
            status_code=500,
            content=error_envelope("ERR_INTERNAL", "Internal server error"),
        )

    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(exc.code, str(exc)),
    )


def install_error_handlers(app: FastAPI) -> None:
    """Install the ATLAS error handlers on ``app``.

    The handlers are registered for both :class:`fastapi.HTTPException` and
    :class:`starlette.exceptions.HTTPException`: FastAPI's default handler is
    registered for the former, so it must be overridden explicitly, while the
    latter is raised by the router itself for unknown paths and method
    mismatches.
    """
    app.add_exception_handler(StarletteHTTPException, api_http_exception_handler)
    app.add_exception_handler(HTTPException, api_http_exception_handler)
    app.add_exception_handler(RequestValidationError, api_validation_exception_handler)
    app.add_exception_handler(ContentServiceError, content_service_error_handler)
    app.add_exception_handler(
        ContentPackServiceError, content_pack_service_error_handler
    )


__all__ = [
    "VERSIONED_API_PREFIXES",
    "ApiError",
    "ErrorDetail",
    "ErrorEnvelope",
    "api_http_exception_handler",
    "api_validation_exception_handler",
    "content_pack_service_error_handler",
    "content_service_error_handler",
    "error_envelope",
    "install_error_handlers",
    "is_versioned_api_path",
    "status_code_to_error_code",
]
