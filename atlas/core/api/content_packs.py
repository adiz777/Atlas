"""Shared content-pack API implementation for the versioned ATLAS endpoints.

This module holds the wire contracts (request/response schemas) and the route
handlers for the content-pack surface. Both ``/api/v1/content-packs`` and
``/api/v2/content-packs`` are built from :func:`build_content_packs_router`
so that the two versions cannot drift apart by accident — the version policy
in :mod:`atlas.core.api.versioning` only permits **additions** in v2, never
silent changes to a v1 response.

All persistence and download behaviour lives in
:mod:`atlas.core.services.content_packs`; this module only translates HTTP
into service calls and service results into HTTP.

The download surface is deliberately split into an explicit sequence of
endpoints — ``confirm``, ``defer``, ``pause``, ``resume``, ``retry``,
``cancel`` and ``install`` — so that the **user-confirmation gate** is
visible on the wire: ``install`` refuses to run unless the pack was confirmed
by the requesting user.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session

from atlas.core.api.errors import ApiError
from atlas.core.config import get_settings
from atlas.core.db.base import get_session
from atlas.core.db.models import ContentPack
from atlas.core.security.dependencies import UserRole, with_scopes
from atlas.core.security.schemas import UserSummary
from atlas.core.services import content_packs as pack_service

#: Fields a client may request through the ``fields`` query parameter.
CONTENT_PACK_FIELDS: tuple[str, ...] = (
    "pack_id",
    "name",
    "version",
    "description",
    "cuisines",
    "license",
    "license_category",
    "attribution_required",
    "attribution",
    "size_estimate",
    "size_actual",
    "download_size",
    "expected_hash",
    "actual_hash",
    "installed_hash",
    "state",
    "source_url",
    "install_path",
    "installed_version",
    "endpoints",
    "dependencies",
    "release_date",
    "enabled",
    "confirmed_at",
    "installed_at",
    "last_error",
    "created_at",
    "updated_at",
)


class ContentPackManifestRequest(BaseModel):
    """A content-pack manifest in the documented JSON format.

    The field names follow ``ARCHITECTURE.md`` exactly — including the
    camel-cased ``sizeEstimate`` and ``releaseDate`` members — so a manifest
    copied from a pack registry can be posted without translation.

    Unknown members are preserved rather than rejected: the authoritative
    validation lives in
    :func:`atlas.core.services.content_packs.validate_manifest`, which
    reports every structural problem with the manifest in one message.
    """

    model_config = ConfigDict(extra="allow")

    id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Stable content-pack identifier (atlas.<cuisine>.<label>)",
    )
    name: str = Field(..., min_length=1, max_length=200, description="Pack name")
    version: str = Field(..., min_length=1, max_length=64, description="SemVer version")
    description: str = Field(
        ..., min_length=1, description="Human-readable pack description"
    )
    cuisines: list[str] = Field(
        ..., min_length=1, description="Cuisine types the pack covers"
    )
    license: str = Field(
        ..., min_length=1, max_length=64, description="SPDX licence identifier"
    )
    sizeEstimate: int = Field(  # noqa: N815 — mirrors the documented manifest
        ..., ge=0, description="Estimated download size in bytes"
    )
    hash: str = Field(
        ...,
        min_length=1,
        max_length=80,
        description="Expected SHA-256 digest formatted as 'sha256:<64 hex digits>'",
    )
    sizeActual: int | None = Field(  # noqa: N815 — mirrors the documented manifest
        None, ge=0, description="Actual installed size in bytes, when known"
    )
    endpoints: list[dict[str, Any]] = Field(
        default_factory=list, description="API endpoints the pack requires"
    )
    dependencies: list[str] = Field(
        default_factory=list, description="Identifiers of packs this pack depends on"
    )
    releaseDate: str = Field(  # noqa: N815 — mirrors the documented manifest
        ..., min_length=1, max_length=32, description="ISO 8601 release date"
    )
    url: str | None = Field(None, max_length=2048, description="Optional download URL")


class ContentPackAttributionRequest(BaseModel):
    """Request body for recording a pack's attribution text."""

    attribution: str = Field(
        ...,
        max_length=2000,
        description="Attribution text that must be displayed for this pack",
    )


class ContentPackResponse(BaseModel):
    """A content pack as stored by the engine."""

    pack_id: str | None = Field(None, description="Stable content-pack identifier")
    name: str | None = Field(None, description="Human-readable pack name")
    version: str | None = Field(None, description="Version currently offered")
    description: str | None = Field(None, description="Pack description")
    cuisines: list[str] | None = Field(None, description="Cuisine types covered")
    license: str | None = Field(None, description="Canonical SPDX licence identifier")
    license_category: str | None = Field(
        None, description="Licence assessment category"
    )
    attribution_required: bool | None = Field(
        None, description="Whether the licence requires attribution to be shown"
    )
    attribution: str | None = Field(None, description="Recorded attribution text")
    size_estimate: int | None = Field(
        None, description="Estimated download size in bytes"
    )
    size_actual: int | None = Field(
        None, description="Installed size in bytes, measured after installation"
    )
    download_size: int | None = Field(
        None, description="Number of bytes actually downloaded"
    )
    expected_hash: str | None = Field(None, description="Expected manifest digest")
    actual_hash: str | None = Field(
        None, description="Digest observed during the last verification"
    )
    state: str | None = Field(None, description="Lifecycle state of the pack")
    source_url: str | None = Field(None, description="Optional manifest download URL")
    install_path: str | None = Field(None, description="Installed pack directory")
    installed_version: str | None = Field(
        None, description="Version of the pack that is currently installed"
    )
    endpoints: list[dict[str, Any]] | None = Field(
        None, description="API endpoints the pack declares"
    )
    dependencies: list[str] | None = Field(
        None, description="Identifiers of packs this pack depends on"
    )
    release_date: str | None = Field(None, description="Declared release date")
    confirmed_at: datetime | None = Field(
        None, description="Timestamp of the current confirmation"
    )
    installed_at: datetime | None = Field(
        None, description="Timestamp of the last successful installation"
    )
    last_error: str | None = Field(
        None, description="Description of the most recent failure, if any"
    )
    created_at: datetime | None = Field(None, description="Creation timestamp")
    updated_at: datetime | None = Field(None, description="Last update timestamp")


class ContentPackPageResponse(BaseModel):
    """A page of content packs.

    The field names match the pagination contract in
    :mod:`atlas.core.api.versioning` exactly.
    """

    page: int = Field(..., description="1-based page number")
    per_page: int = Field(..., description="Number of records per page")
    total: int = Field(..., description="Total number of matching records")
    items: list[ContentPackResponse] = Field(..., description="Records on this page")


class ContentPackLicenceResponse(BaseModel):
    """One entry of the curated SPDX licence catalogue."""

    identifier: str = Field(..., description="Canonical SPDX identifier")
    category: str = Field(..., description="Licence assessment category")
    attribution_required: bool = Field(
        ..., description="Whether the attribution must be displayed"
    )
    requires_review: bool = Field(..., description="Whether a review is required")


class ContentPackLicenceListResponse(BaseModel):
    """The curated SPDX licence catalogue used by ATLAS."""

    total: int = Field(..., description="Number of known licences")
    licenses: list[ContentPackLicenceResponse] = Field(
        ..., description="Known SPDX identifiers and their assessment"
    )


class ContentPackUpdateCandidateResponse(BaseModel):
    """A pack whose offered version is newer than the installed one."""

    pack_id: str = Field(..., description="Stable content-pack identifier")
    name: str = Field(..., description="Human-readable pack name")
    current_version: str = Field(..., description="Version currently installed")
    target_version: str = Field(..., description="Version on offer")
    size_estimate: int = Field(..., description="Estimated download size in bytes")
    cuisines: list[str] = Field(..., description="Cuisine types covered")
    dependencies: list[str] = Field(
        ..., description="Identifiers of packs this pack depends on"
    )
    license: str = Field(..., description="Canonical SPDX licence identifier")


class ContentPackInstalledResponse(BaseModel):
    """A read-only summary of an installed content pack."""

    pack_id: str = Field(..., description="Stable content-pack identifier")
    name: str = Field(..., description="Human-readable pack name")
    installed_version: str = Field(..., description="Version currently installed")
    offered_version: str = Field(..., description="Version currently on offer")
    state: str = Field(..., description="Lifecycle state of the pack")
    enabled: bool = Field(..., description="Whether the pack is enabled")
    install_path: str | None = Field(None, description="Installed pack directory")
    size_actual: int | None = Field(None, description="Installed size in bytes")
    installed_at: datetime | None = Field(
        None, description="Timestamp of the last successful installation"
    )


class ContentPackStatusResponse(BaseModel):
    """The read-only "what is installed / what is out of date" surface."""

    total: int = Field(..., description="Number of packs known to the engine")
    installed: int = Field(..., description="Number of installed packs")
    out_of_date: int = Field(..., description="Number of packs with a newer version")
    installed_packs: list[ContentPackInstalledResponse] = Field(
        ..., description="The installed packs"
    )
    update_candidates: list[ContentPackUpdateCandidateResponse] = Field(
        ..., description="The packs that have a newer version on offer"
    )


class ContentPackUpdateStepResponse(BaseModel):
    """One step of a dependency-aware update plan."""

    pack_id: str = Field(..., description="Stable content-pack identifier")
    action: str = Field(
        ...,
        description=(
            "What has to happen — one of update, install, current, unavailable"
        ),
    )
    current_version: str | None = Field(None, description="Version currently installed")
    target_version: str | None = Field(None, description="Version on offer")
    satisfied: bool = Field(
        ..., description="Whether this step needs no further action"
    )
    reason: str | None = Field(None, description="Why the step is not satisfied")


class ContentPackUpdatePlanResponse(BaseModel):
    """The ordered, dependency-aware plan for updating one content pack."""

    pack_id: str = Field(..., description="Stable content-pack identifier")
    current_version: str | None = Field(None, description="Version currently installed")
    target_version: str = Field(..., description="Version on offer")
    steps: list[ContentPackUpdateStepResponse] = Field(
        ..., description="The steps, dependencies first"
    )
    missing_dependencies: list[str] = Field(
        ...,
        description=(
            "Dependencies that are not installed. They must be confirmed and "
            "installed separately — ATLAS never downloads them implicitly."
        ),
    )
    blocked: bool = Field(
        ..., description="Whether the update cannot proceed as it stands"
    )
    blocking_reason: str | None = Field(None, description="Why the update is blocked")


class ContentPackCuisineResponse(BaseModel):
    """The enable/disable state of one cuisine category."""

    cuisine: str = Field(..., description="Normalised cuisine name")
    enabled: bool = Field(..., description="Whether the cuisine is enabled")
    pack_count: int = Field(..., description="Number of packs covering the cuisine")


class ContentPackCuisineListResponse(BaseModel):
    """Every known cuisine with its enable state."""

    total: int = Field(..., description="Number of known cuisines")
    cuisines: list[ContentPackCuisineResponse] = Field(
        ..., description="The known cuisines"
    )


class ContentPackCuisineUpdateRequest(BaseModel):
    """Request body for enabling or disabling a cuisine."""

    enabled: bool = Field(..., description="Whether the cuisine should be enabled")


class ContentPackVerificationResultResponse(BaseModel):
    """The outcome of re-verifying one installed pack."""

    pack_id: str = Field(..., description="Stable content-pack identifier")
    status: str = Field(..., description="verified or failed")
    expected_hash: str | None = Field(None, description="Expected digest")
    actual_hash: str | None = Field(None, description="Observed digest")
    checked_at: datetime = Field(..., description="When the check ran")
    error: str | None = Field(None, description="Why the check failed")


class ContentPackStartupVerificationResponse(BaseModel):
    """The outcome of the start-up integrity sweep."""

    checked_at: datetime = Field(..., description="When the sweep ran")
    verified: int = Field(..., description="Number of packs that passed")
    failed: int = Field(..., description="Number of packs that failed")
    results: list[ContentPackVerificationResultResponse] = Field(
        ..., description="One entry per installed pack"
    )


def _parse_fields(fields: str | None) -> set[str] | None:
    """Validate the ``fields`` query parameter and return the selection.

    Returns ``None`` when no selection was requested, meaning every field is
    returned.
    """
    if fields is None:
        return None

    requested = [item.strip() for item in fields.split(",") if item.strip()]
    if not requested:
        return None

    unknown = [name for name in requested if name not in CONTENT_PACK_FIELDS]
    if unknown:
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "ERR_INVALID_FIELD_SELECTION",
            (
                f"Unknown field(s): {', '.join(unknown)}. "
                f"Available fields: {', '.join(CONTENT_PACK_FIELDS)}"
            ),
        )

    return set(requested)


def _load_json_array(raw: str | None) -> list[Any]:
    """Parse a JSON array column, returning an empty list when absent."""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(parsed, list):
        return []
    return parsed


def _pack_to_response(
    pack: ContentPack, selected: set[str] | None
) -> ContentPackResponse:
    """Convert a stored pack into its wire representation."""
    payload: dict[str, Any] = {
        "pack_id": pack.pack_id,
        "name": pack.name,
        "version": pack.version,
        "description": pack.description,
        "cuisines": _load_json_array(pack.cuisines),
        "license": pack.license,
        "license_category": pack.license_category,
        "attribution_required": pack.attribution_required,
        "attribution": pack.attribution,
        "size_estimate": pack.size_estimate,
        "size_actual": pack.size_actual,
        "download_size": pack.download_size,
        "expected_hash": pack.expected_hash,
        "actual_hash": pack.actual_hash,
        "state": pack.state,
        "source_url": pack.source_url,
        "install_path": pack.install_path,
        "installed_version": pack.installed_version,
        "endpoints": _load_json_array(pack.endpoints),
        "dependencies": _load_json_array(pack.dependencies),
        "release_date": pack.release_date,
        "confirmed_at": pack.confirmed_at,
        "installed_at": pack.installed_at,
        "last_error": pack.last_error,
        "created_at": pack.created_at,
        "updated_at": pack.updated_at,
    }
    if selected is not None:
        payload = {key: value for key, value in payload.items() if key in selected}
    return ContentPackResponse.model_validate(payload)


def _page_to_response(
    page: pack_service.Page[ContentPack], selected: set[str] | None
) -> ContentPackPageResponse:
    """Convert a service page into its wire representation."""
    return ContentPackPageResponse(
        page=page.page,
        per_page=page.per_page,
        total=page.total,
        items=[_pack_to_response(record, selected) for record in page.items],
    )


def _candidate_to_response(
    candidate: pack_service.UpdateCandidate,
) -> ContentPackUpdateCandidateResponse:
    """Convert an update candidate into its wire representation."""
    return ContentPackUpdateCandidateResponse(
        pack_id=candidate.pack_id,
        name=candidate.name,
        current_version=candidate.current_version,
        target_version=candidate.target_version,
        size_estimate=candidate.size_estimate,
        cuisines=list(candidate.cuisines),
        dependencies=list(candidate.dependencies),
        license=candidate.license,
    )


def _status_to_response(
    status: pack_service.ContentPackStatus,
) -> ContentPackStatusResponse:
    """Convert the service status into its wire representation."""
    return ContentPackStatusResponse(
        total=status.total,
        installed=status.installed,
        out_of_date=status.out_of_date,
        installed_packs=[
            ContentPackInstalledResponse(
                pack_id=item.pack_id,
                name=item.name,
                installed_version=item.installed_version,
                offered_version=item.offered_version,
                state=item.state,
                enabled=item.enabled,
                install_path=item.install_path,
                size_actual=item.size_actual,
                installed_at=item.installed_at,
            )
            for item in status.installed_packs
        ],
        update_candidates=[
            _candidate_to_response(candidate) for candidate in status.update_candidates
        ],
    )


def _plan_to_response(plan: pack_service.UpdatePlan) -> ContentPackUpdatePlanResponse:
    """Convert an update plan into its wire representation."""
    return ContentPackUpdatePlanResponse(
        pack_id=plan.pack_id,
        current_version=plan.current_version,
        target_version=plan.target_version,
        steps=[
            ContentPackUpdateStepResponse(
                pack_id=step.pack_id,
                action=step.action,
                current_version=step.current_version,
                target_version=step.target_version,
                satisfied=step.satisfied,
                reason=step.reason,
            )
            for step in plan.steps
        ],
        missing_dependencies=list(plan.missing_dependencies),
        blocked=plan.blocked,
        blocking_reason=plan.blocking_reason,
    )


def get_content_pack_orchestrator() -> pack_service.ContentPackOrchestrator:
    """Build the orchestrator used by the content-pack routes.

    The transport is **opt-in**: while ``ATLAS_CONTENT_PACK_SOURCE`` is unset
    the orchestrator has no source at all and every download is refused with
    ``ERR_PACK_SOURCE_UNAVAILABLE``. The only transport shipped with the
    engine reads from a local directory, so even when a source is configured
    the engine never reaches out to the network.
    """
    settings = get_settings()
    root = Path(settings.content_root).expanduser()
    source = None
    if settings.content_pack_source:
        source = pack_service.LocalPackSource(
            Path(settings.content_pack_source).expanduser()
        )
    return pack_service.ContentPackOrchestrator(
        install_root=root / "packs",
        source=source,
        licence_root=root / "licenses",
    )


def build_content_packs_router(
    api_version: str,
    *,
    include_extras: bool = False,
) -> APIRouter:
    """Build the content-pack router for one API version.

    Args:
        api_version: The version label used in the OpenAPI tags.
        include_extras: When true, the router also exposes the v2-only
            ``/content-packs/license-policy`` endpoint. The version policy
            allows v2 to *add* endpoints but never to change an existing one.

    Returns:
        An :class:`fastapi.APIRouter` serving the content-pack surface.
    """
    router = APIRouter(tags=[f"content-packs {api_version}"])

    @router.get(
        "/content-packs",
        response_model=ContentPackPageResponse,
        response_model_exclude_unset=True,
        summary="List content packs",
        description=(
            "Return a filtered, sorted page of the content packs the engine "
            "knows about. Requires authentication."
        ),
    )
    async def list_content_packs_endpoint(
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        page: int = Query(1, ge=1, description="1-based page number"),
        per_page: int = Query(
            pack_service.DEFAULT_PAGE_SIZE,
            ge=1,
            le=pack_service.MAX_PAGE_SIZE,
            description="Number of records per page",
        ),
        sort: str = Query(
            "pack_id",
            description=(
                f"Field to sort by — one of {', '.join(pack_service.SORTABLE_FIELDS)}"
            ),
        ),
        order: str = Query("asc", description="Sort direction — asc or desc"),
        pack_state: str | None = Query(
            None,
            alias="state",
            description=(
                "Only packs in this lifecycle state — one of "
                f"{', '.join(pack_service.PackState.ALL)}"
            ),
        ),
        cuisine: str | None = Query(
            None, description="Only packs covering this cuisine"
        ),
        enabled_only: bool = Query(
            False,
            description=(
                "Only packs that are enabled — a pack is disabled when every "
                "one of its cuisines has been disabled by the user"
            ),
        ),
        fields: str | None = Query(
            None,
            description=(
                "Comma-separated list of fields to return — "
                f"{', '.join(CONTENT_PACK_FIELDS)}"
            ),
        ),
    ) -> ContentPackPageResponse:
        """Return a page of content packs."""
        selected = _parse_fields(fields)
        result = pack_service.list_packs(
            session,
            page=page,
            per_page=per_page,
            sort=sort,
            order=order,
            state=pack_state,
            cuisine=cuisine,
            enabled_only=enabled_only,
        )
        return _page_to_response(result, selected)

    # The routes below are registered *before* ``/content-packs/{pack_id}`` so
    # that their fixed paths cannot be shadowed by the path parameter.

    @router.get(
        "/content-packs/status",
        response_model=ContentPackStatusResponse,
        summary="Show what is installed and what is out of date",
        description=(
            "Return the read-only installation and update status of the "
            "content-pack catalogue. The status is assembled from the local "
            "catalogue only, so it is available offline and never downloads "
            "anything."
        ),
    )
    async def content_pack_status_endpoint(
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        enabled_only: bool = Query(
            False,
            description="Only report packs that are currently enabled",
        ),
    ) -> ContentPackStatusResponse:
        """Return the installation and update status."""
        return _status_to_response(
            pack_service.pack_status(session, enabled_only=enabled_only)
        )

    @router.get(
        "/content-packs/cuisines",
        response_model=ContentPackCuisineListResponse,
        summary="List the cuisine categories and their state",
        description=(
            "Return every known cuisine together with the user's enable/disable "
            "choice and the number of packs that cover it."
        ),
    )
    async def content_pack_cuisines_endpoint(
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackCuisineListResponse:
        """Return every known cuisine with its enable state."""
        entries = [
            ContentPackCuisineResponse(
                cuisine=item.cuisine,
                enabled=item.enabled,
                pack_count=item.pack_count,
            )
            for item in pack_service.list_cuisines(session)
        ]
        return ContentPackCuisineListResponse(
            total=len(entries),
            cuisines=entries,
        )

    @router.put(
        "/content-packs/cuisines/{cuisine}",
        response_model=ContentPackCuisineResponse,
        summary="Enable or disable a cuisine category",
        description=(
            "Enable or disable every pack of a cuisine. The choice is "
            "persisted, so it survives a restart, and the catalogue listing "
            "honours it."
        ),
    )
    async def set_content_pack_cuisine_endpoint(
        cuisine: str,
        payload: ContentPackCuisineUpdateRequest,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackCuisineResponse:
        """Enable or disable a cuisine category."""
        state = pack_service.set_cuisine_enabled(
            session, cuisine, enabled=payload.enabled
        )
        return ContentPackCuisineResponse(
            cuisine=state.cuisine,
            enabled=state.enabled,
            pack_count=state.pack_count,
        )

    @router.post(
        "/content-packs/startup-verification",
        response_model=ContentPackStartupVerificationResponse,
        summary="Re-verify every installed content pack",
        description=(
            "Run the start-up integrity sweep: every installed pack is "
            "re-hashed against its recorded digest and a pack that no longer "
            "matches is rolled back. The sweep is entirely local, so it works "
            "while offline, and it is idempotent."
        ),
    )
    async def content_pack_startup_verification_endpoint(
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        orchestrator: pack_service.ContentPackOrchestrator = Depends(
            get_content_pack_orchestrator
        ),
    ) -> ContentPackStartupVerificationResponse:
        """Run the start-up integrity sweep."""
        report = orchestrator.verify_installed_packs(session)
        return ContentPackStartupVerificationResponse(
            checked_at=report.checked_at,
            verified=report.verified,
            failed=report.failed,
            results=[
                ContentPackVerificationResultResponse(
                    pack_id=item.pack_id,
                    status=item.status,
                    expected_hash=item.expected_hash,
                    actual_hash=item.actual_hash,
                    checked_at=item.checked_at,
                    error=item.error,
                )
                for item in report.results
            ],
        )

    if include_extras:

        @router.get(
            "/content-packs/license-policy",
            response_model=ContentPackLicenceListResponse,
            summary="List the supported SPDX licences",
            description=(
                "Return the curated SPDX licence catalogue ATLAS validates "
                "against, together with the assessment of each identifier."
            ),
        )
        async def content_pack_licenses_endpoint(
            current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        ) -> ContentPackLicenceListResponse:
            """Return the curated SPDX licence catalogue."""
            entries = []
            for identifier in sorted(pack_service.SPDX_KNOWN):
                assessment = pack_service.assess_licence(identifier)
                entries.append(
                    ContentPackLicenceResponse(
                        identifier=assessment.identifier,
                        category=assessment.category,
                        attribution_required=assessment.attribution_required,
                        requires_review=assessment.requires_review,
                    )
                )
            return ContentPackLicenceListResponse(
                total=len(entries),
                licenses=entries,
            )

    @router.get(
        "/content-packs/{pack_id}",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Get a content pack",
        description="Return a single content pack by its identifier.",
    )
    async def get_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        fields: str | None = Query(
            None,
            description=(
                "Comma-separated list of fields to return — "
                f"{', '.join(CONTENT_PACK_FIELDS)}"
            ),
        ),
    ) -> ContentPackResponse:
        """Return a single content pack."""
        selected = _parse_fields(fields)
        pack = pack_service.get_pack(session, pack_id)
        return _pack_to_response(pack, selected)

    @router.get(
        "/content-packs/{pack_id}/update-plan",
        response_model=ContentPackUpdatePlanResponse,
        summary="Show the dependency-aware update plan",
        description=(
            "Return the ordered plan that brings the pack to the version on "
            "offer. Dependencies come first; a dependency that is not "
            "installed is reported as missing and never downloaded "
            "implicitly — it has to be confirmed and installed separately."
        ),
    )
    async def content_pack_update_plan_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackUpdatePlanResponse:
        """Return the dependency-aware update plan for a content pack."""
        plan = pack_service.build_update_plan(session, pack_id)
        return _plan_to_response(plan)

    @router.post(
        "/content-packs",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        status_code=status.HTTP_201_CREATED,
        summary="Register a content-pack manifest",
        description=(
            "Register or refresh the manifest of a content pack. Registration "
            "never installs anything: the pack is offered for download and "
            "the user must confirm it first. Requires the admin role."
        ),
    )
    async def register_content_pack_endpoint(
        payload: ContentPackManifestRequest,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.ADMIN)),
    ) -> ContentPackResponse:
        """Register a content-pack manifest."""
        manifest = pack_service.validate_manifest(payload.model_dump())
        pack = pack_service.register_pack(session, manifest)
        return _pack_to_response(pack, None)

    @router.post(
        "/content-packs/{pack_id}/confirm",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Confirm a content-pack download",
        description=(
            "Record the explicit user confirmation that authorises a "
            "download. No download may begin before this call succeeds."
        ),
    )
    async def confirm_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackResponse:
        """Confirm a content-pack download."""
        pack = pack_service.confirm_pack(session, pack_id, user_id=current_user.id)
        return _pack_to_response(pack, None)

    @router.post(
        "/content-packs/{pack_id}/defer",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Defer a content-pack download",
        description="Postpone the decision to download a content pack.",
    )
    async def defer_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackResponse:
        """Defer a content-pack download."""
        pack = pack_service.defer_pack(session, pack_id)
        return _pack_to_response(pack, None)

    @router.post(
        "/content-packs/{pack_id}/pause",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Pause a content-pack download",
        description="Pause a pending or failing content-pack download.",
    )
    async def pause_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackResponse:
        """Pause a content-pack download."""
        pack = pack_service.pause_pack(session, pack_id)
        return _pack_to_response(pack, None)

    @router.post(
        "/content-packs/{pack_id}/resume",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Resume a paused content-pack download",
        description=("Resume a paused download by re-arming its confirmed request."),
    )
    async def resume_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackResponse:
        """Resume a paused content-pack download."""
        pack = pack_service.resume_pack(session, pack_id)
        return _pack_to_response(pack, None)

    @router.post(
        "/content-packs/{pack_id}/retry",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Retry a failed content-pack download",
        description="Re-arm a failed or corrupted download for another attempt.",
    )
    async def retry_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackResponse:
        """Retry a failed content-pack download."""
        pack = pack_service.retry_pack(session, pack_id)
        return _pack_to_response(pack, None)

    @router.post(
        "/content-packs/{pack_id}/cancel",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Cancel a content-pack download",
        description="Cancel a pending content-pack download.",
    )
    async def cancel_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
    ) -> ContentPackResponse:
        """Cancel a content-pack download."""
        pack = pack_service.cancel_pack(session, pack_id)
        return _pack_to_response(pack, None)

    @router.post(
        "/content-packs/{pack_id}/install",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Download, verify and install a content pack",
        description=(
            "Download the confirmed pack, verify its SHA-256 digest against "
            "the manifest and install it atomically. The pack must have been "
            "confirmed by the requesting user; without that confirmation the "
            "request is refused."
        ),
    )
    async def install_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        orchestrator: pack_service.ContentPackOrchestrator = Depends(
            get_content_pack_orchestrator
        ),
    ) -> ContentPackResponse:
        """Download, verify and install a content pack."""
        pack = pack_service.get_pack(session, pack_id)
        installed = orchestrator.install(session, pack, user_id=current_user.id)
        return _pack_to_response(installed, None)

    @router.get(
        "/content-packs/{pack_id}/verify",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Re-verify an installed content pack",
        description=(
            "Re-verify an installed pack against its manifest hash. The check "
            "is entirely local, so it works while offline."
        ),
    )
    async def verify_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        orchestrator: pack_service.ContentPackOrchestrator = Depends(
            get_content_pack_orchestrator
        ),
    ) -> ContentPackResponse:
        """Re-verify an installed content pack."""
        pack = pack_service.get_pack(session, pack_id)
        verified = orchestrator.verify_installed(session, pack)
        return _pack_to_response(verified, None)

    @router.delete(
        "/content-packs/{pack_id}",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Remove an installed content pack",
        description=(
            "Remove the installed pack from disk and mark the record as removed."
        ),
    )
    async def remove_content_pack_endpoint(
        pack_id: str,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.AUTHENTICATED)),
        orchestrator: pack_service.ContentPackOrchestrator = Depends(
            get_content_pack_orchestrator
        ),
    ) -> ContentPackResponse:
        """Remove an installed content pack."""
        pack = pack_service.get_pack(session, pack_id)
        removed = orchestrator.remove(session, pack)
        return _pack_to_response(removed, None)

    @router.put(
        "/content-packs/{pack_id}/attribution",
        response_model=ContentPackResponse,
        response_model_exclude_unset=True,
        summary="Record a content pack's attribution",
        description=(
            "Record the attribution text that must be displayed for a pack. "
            "Requires the admin role."
        ),
    )
    async def set_attribution_endpoint(
        pack_id: str,
        payload: ContentPackAttributionRequest,
        session: Session = Depends(get_session),
        current_user: UserSummary = Depends(with_scopes(UserRole.ADMIN)),
    ) -> ContentPackResponse:
        """Record a content pack's attribution text."""
        pack = pack_service.set_attribution(
            session, pack_id, attribution=payload.attribution
        )
        return _pack_to_response(pack, None)

    return router


__all__ = [
    "CONTENT_PACK_FIELDS",
    "ContentPackAttributionRequest",
    "ContentPackCuisineListResponse",
    "ContentPackCuisineResponse",
    "ContentPackCuisineUpdateRequest",
    "ContentPackInstalledResponse",
    "ContentPackLicenceListResponse",
    "ContentPackLicenceResponse",
    "ContentPackManifestRequest",
    "ContentPackPageResponse",
    "ContentPackResponse",
    "ContentPackStartupVerificationResponse",
    "ContentPackStatusResponse",
    "ContentPackUpdateCandidateResponse",
    "ContentPackUpdatePlanResponse",
    "ContentPackUpdateStepResponse",
    "ContentPackVerificationResultResponse",
    "build_content_packs_router",
    "get_content_pack_orchestrator",
]
