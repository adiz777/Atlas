"""Content-pack service layer for the ATLAS core engine (T107).

This module owns the complete content-pack lifecycle:

* **Manifest validation** — every pack manifest is checked against the
  format documented in ``ARCHITECTURE.md`` before it is accepted, and the
  licence identifier is resolved against a curated SPDX set (DECISIONS.md
  D012).
* **State machine** — ``confirm``, ``defer``, ``pause``, ``resume``,
  ``retry``, ``cancel`` and ``remove`` are explicit, validated transitions.
  Illegal transitions are rejected rather than allowed to corrupt a pack
  directory.
* **Transport-agnostic download** — the orchestrator talks to a
  :class:`PackSource` protocol. The only built-in transport reads from a
  local directory, so neither the test suite nor a default runtime
  installation reaches the network.
* **Integrity verification** — the downloaded archive is hashed with
  SHA-256 and compared against the manifest ``hash``.
* **Atomic install with rollback** — the pack is unpacked into a staging
  directory and swapped into place with a single rename. A failure at any
  point removes the partial state and leaves the previously installed pack
  untouched and usable.

Like :mod:`atlas.core.services.content`, this module contains **no FastAPI
imports**. The API layer turns HTTP requests into calls on this module and
translates the domain errors it raises into HTTP responses.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import uuid
import zipfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Protocol

from sqlmodel import Session, col, func, select

from atlas.core.db.models import ContentPack, utcnow
from atlas.core.services.pagination import Page

logger = logging.getLogger(__name__)

#: Default number of records returned by a paginated query.
DEFAULT_PAGE_SIZE = 20

#: Largest page a client may request.
MAX_PAGE_SIZE = 100

#: Fields a client may sort packs by.
SORTABLE_FIELDS: tuple[str, ...] = (
    "pack_id",
    "name",
    "version",
    "size_estimate",
    "state",
    "created_at",
    "updated_at",
)

#: Accepted sort directions.
SORT_ORDERS: tuple[str, ...] = ("asc", "desc")


# --- Domain errors -------------------------------------------------------


class ContentPackServiceError(Exception):
    """Base class for content-pack domain errors.

    Subclasses carry the HTTP status and machine-readable error code that the
    API layer should surface, so the service can describe its failures
    precisely without knowing anything about HTTP.
    """

    status_code: int = 400
    code: str = "ERR_CONTENT_PACK"


class ContentPackNotFoundError(ContentPackServiceError):
    """Raised when a content pack does not exist."""

    status_code = 404
    code = "ERR_CONTENT_PACK_NOT_FOUND"


class InvalidManifestError(ContentPackServiceError):
    """Raised when a manifest does not satisfy the documented format."""

    status_code = 400
    code = "ERR_INVALID_MANIFEST"


class InvalidLicenceError(ContentPackServiceError):
    """Raised when a manifest carries an unknown licence identifier."""

    status_code = 400
    code = "ERR_INVALID_LICENSE"


class PackConfirmationRequiredError(ContentPackServiceError):
    """Raised when a download is attempted without a confirmed request."""

    status_code = 409
    code = "ERR_PACK_CONFIRMATION_REQUIRED"


class InvalidPackTransitionError(ContentPackServiceError):
    """Raised when a pack state change is not a legal transition."""

    status_code = 409
    code = "ERR_INVALID_PACK_TRANSITION"


class PackSourceUnavailableError(ContentPackServiceError):
    """Raised when the configured pack source cannot serve the request."""

    status_code = 503
    code = "ERR_PACK_SOURCE_UNAVAILABLE"


class IntegrityVerificationError(ContentPackServiceError):
    """Raised when the downloaded payload does not match the manifest hash."""

    status_code = 409
    code = "ERR_PACK_INTEGRITY"


class PackInstallationError(ContentPackServiceError):
    """Raised when a verified pack cannot be installed atomically."""

    status_code = 500
    code = "ERR_PACK_INSTALL"


class InvalidPackError(ContentPackServiceError):
    """Raised when a pack query carries invalid parameters."""

    status_code = 400
    code = "ERR_INVALID_PACK"


# --- Licence identifiers --------------------------------------------------

#: Licence category — the identifier may be integrated without further review.
LICENCE_ALLOWED = "allowed"

#: Licence category — copyleft terms need a compatibility review.
LICENCE_REVIEW_COPYLEFT = "review_copyleft"

#: Licence category — non-commercial terms need a commercial review.
LICENCE_REVIEW_NONCOMMERCIAL = "review_noncommercial"

#: SPDX identifiers ATLAS accepts without further review (D012).
SPDX_ALLOWED: frozenset[str] = frozenset(
    {
        "CC-BY-4.0",
        "CC-BY-SA-4.0",
        "CC0-1.0",
        "MIT",
        "Apache-2.0",
        "ODbL-1.0",
    }
)

#: SPDX identifiers that require a copyleft compatibility review.
SPDX_REVIEW_COPYLEFT: frozenset[str] = frozenset(
    {
        "GPL-2.0-only",
        "GPL-3.0-only",
        "GPL-3.0-or-later",
        "AGPL-3.0-only",
        "AGPL-3.0-or-later",
    }
)

#: SPDX identifiers that require a non-commercial licensing review.
SPDX_REVIEW_NONCOMMERCIAL: frozenset[str] = frozenset(
    {
        "CC-BY-NC-4.0",
        "CC-BY-NC-SA-4.0",
        "CC-BY-NC-ND-4.0",
    }
)

#: Every identifier the curated SPDX set knows about.
SPDX_KNOWN: frozenset[str] = (
    SPDX_ALLOWED | SPDX_REVIEW_COPYLEFT | SPDX_REVIEW_NONCOMMERCIAL
)

#: Licences whose terms require the attribution to be displayed.
SPDX_REQUIRES_ATTRIBUTION: frozenset[str] = frozenset(SPDX_KNOWN - {"CC0-1.0"})

#: Deprecated SPDX spellings mapped onto their current canonical identifier.
_LICENCE_ALIASES: dict[str, str] = {
    "GPL-2.0": "GPL-2.0-only",
    "GPL-3.0": "GPL-3.0-only",
    "AGPL-3.0": "AGPL-3.0-only",
}


@dataclass(frozen=True)
class LicenceAssessment:
    """The outcome of checking a manifest licence identifier.

    Attributes:
        identifier: The canonical SPDX identifier.
        category: One of :data:`LICENCE_ALLOWED`,
            :data:`LICENCE_REVIEW_COPYLEFT` or
            :data:`LICENCE_REVIEW_NONCOMMERCIAL`.
        attribution_required: Whether the attribution must be displayed.
        requires_review: Whether the licence still needs a human review.
    """

    identifier: str
    category: str
    attribution_required: bool
    requires_review: bool


def _licence_index() -> dict[str, str]:
    """Return a lower-cased lookup of every known licence identifier."""
    return {identifier.lower(): identifier for identifier in SPDX_KNOWN}


_LICENCE_LOOKUP: dict[str, str] = _licence_index()


def normalise_licence(raw: str) -> str | None:
    """Return the canonical SPDX identifier for ``raw``.

    ATLAS manifests are written with both SPDX spellings in circulation —
    ``CC_BY_4.0`` in the ROADMAP appendix and ``CC-BY-4.0`` in the
    architecture document — so underscores are folded to hyphens before the
    lookup. The comparison itself is case-insensitive; the canonical casing
    is always returned.

    Returns:
        The canonical SPDX identifier, or ``None`` when it is not known.
    """
    candidate = raw.strip().replace("_", "-")
    if not candidate:
        return None

    alias = _LICENCE_ALIASES.get(candidate)
    if alias is not None:
        candidate = alias

    return _LICENCE_LOOKUP.get(candidate.lower())


def assess_licence(raw: str) -> LicenceAssessment:
    """Check a licence identifier against the curated SPDX set.

    Raises:
        InvalidLicenceError: The identifier is empty or unknown.
    """
    if not raw or not raw.strip():
        raise InvalidLicenceError("license must not be empty")

    identifier = normalise_licence(raw)
    if identifier is None:
        raise InvalidLicenceError(
            f"Unknown SPDX licence identifier: {raw!r}. "
            "Supported identifiers are validated against the ATLAS SPDX set."
        )

    if identifier in SPDX_ALLOWED:
        category = LICENCE_ALLOWED
    elif identifier in SPDX_REVIEW_COPYLEFT:
        category = LICENCE_REVIEW_COPYLEFT
    else:
        category = LICENCE_REVIEW_NONCOMMERCIAL

    return LicenceAssessment(
        identifier=identifier,
        category=category,
        attribution_required=identifier in SPDX_REQUIRES_ATTRIBUTION,
        requires_review=category != LICENCE_ALLOWED,
    )


# --- Manifest model ------------------------------------------------------

#: Pack identifiers follow ``atlas.<cuisine>.<label>`` — e.g. ``atlas.italian.v1``.
PACK_ID_PATTERN = re.compile(
    r"^atlas\.[a-z0-9]+(?:-[a-z0-9]+)*\.[a-z0-9]+(?:-[a-z0-9]+)*$"
)

#: Pack versions are SemVer 2.0.0.
SEMVER_PATTERN = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$"
)

#: The manifest hash is a SHA-256 digest prefixed with its algorithm.
HASH_PATTERN = re.compile(r"^sha256:([0-9a-fA-F]{64})$")

#: Authentication modes a pack endpoint may declare.
ALLOWED_AUTH_MODES: frozenset[str] = frozenset({"none", "bearer", "api-key"})

#: HTTP methods a pack endpoint may declare.
ALLOWED_HTTP_METHODS: frozenset[str] = frozenset(
    {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
)

#: Schemes accepted for a manifest download URL.
ALLOWED_URL_SCHEMES: frozenset[str] = frozenset({"http", "https", "file"})

#: Upper bound on the uncompressed size of a pack archive (zip-bomb guard).
MAX_UNPACKED_BYTES = 4 * 1024**3


@dataclass(frozen=True)
class PackEndpoint:
    """An API endpoint a content pack declares.

    Attributes:
        method: The HTTP method.
        path: The path relative to the API base.
        auth: The authentication requirement — ``none``, ``bearer`` or
            ``api-key``.
    """

    method: str
    path: str
    auth: str


@dataclass(frozen=True)
class PackManifest:
    """A validated content-pack manifest.

    Attributes:
        id: The unique pack identifier.
        name: Human-readable pack name.
        version: SemVer pack version.
        description: Human-readable description.
        cuisines: The cuisines the pack covers.
        license: The canonical SPDX licence identifier.
        size_estimate: Estimated download size in bytes.
        hash: The expected SHA-256 digest, prefixed with ``sha256:``.
        endpoints: The API endpoints the pack requires.
        dependencies: The identifiers of packs this pack depends on.
        release_date: The ISO 8601 release date.
        url: The optional download URL.
        size_actual: The optional known installed size in bytes.
    """

    id: str
    name: str
    version: str
    description: str
    cuisines: tuple[str, ...]
    license: str
    size_estimate: int
    hash: str
    endpoints: tuple[PackEndpoint, ...]
    dependencies: tuple[str, ...]
    release_date: str
    url: str | None = None
    size_actual: int | None = None


def _require_text(raw: Mapping[str, Any], key: str, issues: list[str]) -> str:
    """Return a required, non-empty string field or record an issue."""
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        issues.append(f"'{key}' must be a non-empty string")
        return ""
    return value.strip()


def _require_size(raw: Mapping[str, Any], key: str, issues: list[str]) -> int:
    """Return a required, non-negative integer size field or record an issue."""
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        issues.append(f"'{key}' must be an integer number of bytes")
        return 0
    if value < 0:
        issues.append(f"'{key}' must not be negative")
        return 0
    return value


def _normalise_cuisines(values: Iterable[str]) -> tuple[str, ...]:
    """Normalise cuisine names to lower case, de-duplicated and ordered."""
    seen: list[str] = []
    for value in values:
        cleaned = " ".join(value.strip().lower().split())
        if cleaned and cleaned not in seen:
            seen.append(cleaned)
    return tuple(seen)


def _parse_release_date(value: str) -> bool:
    """Whether ``value`` is an ISO 8601 date or date-time."""
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        pass
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_manifest(raw: Mapping[str, Any]) -> PackManifest:
    """Validate a manifest against the format in ``ARCHITECTURE.md``.

    The licence identifier is resolved against the curated SPDX set; a copyleft
    or non-commercial licence is accepted but flagged for review.

    Raises:
        InvalidManifestError: At least one field violates the format.
        InvalidLicenceError: The licence identifier is not a known SPDX one.
    """
    if not isinstance(raw, Mapping):
        raise InvalidManifestError("manifest must be a JSON object")

    issues: list[str] = []

    pack_id = _require_text(raw, "id", issues)
    if pack_id and not PACK_ID_PATTERN.match(pack_id):
        issues.append(
            "'id' must match the 'atlas.<cuisine>.<label>' format "
            "(for example 'atlas.italian.v1')"
        )

    name = _require_text(raw, "name", issues)
    description = _require_text(raw, "description", issues)

    version = _require_text(raw, "version", issues)
    if version and not SEMVER_PATTERN.match(version):
        issues.append("'version' must be a SemVer version such as '1.0.0'")

    raw_cuisines = raw.get("cuisines")
    cuisines: tuple[str, ...] = ()
    if not isinstance(raw_cuisines, list) or not raw_cuisines:
        issues.append("'cuisines' must be a non-empty array of cuisine names")
    elif not all(isinstance(item, str) and item.strip() for item in raw_cuisines):
        issues.append("'cuisines' must contain only non-empty strings")
    else:
        cuisines = _normalise_cuisines(raw_cuisines)

    licence_raw = raw.get("license")
    licence = ""
    if not isinstance(licence_raw, str) or not licence_raw.strip():
        issues.append("'license' must be a non-empty SPDX identifier")
    else:
        licence = licence_raw.strip()

    size_estimate = _require_size(raw, "sizeEstimate", issues)

    size_actual: int | None = None
    if "sizeActual" in raw and raw["sizeActual"] is not None:
        size_actual = _require_size(raw, "sizeActual", issues)

    expected_hash = _require_text(raw, "hash", issues)
    if expected_hash and not HASH_PATTERN.match(expected_hash):
        issues.append(
            "'hash' must be a SHA-256 digest formatted as 'sha256:<64 hex digits>'"
        )

    endpoints = _validate_endpoints(raw.get("endpoints"), issues)
    dependencies = _validate_dependencies(raw.get("dependencies"), pack_id, issues)

    release_date = _require_text(raw, "releaseDate", issues)
    if release_date and not _parse_release_date(release_date):
        issues.append("'releaseDate' must be an ISO 8601 date string")

    url: str | None = None
    if raw.get("url") is not None:
        raw_url = raw.get("url")
        if not isinstance(raw_url, str) or not raw_url.strip():
            issues.append("'url' must be a non-empty string when present")
        else:
            url = raw_url.strip()
            scheme = url.split("://", 1)[0].lower() if "://" in url else ""
            if scheme not in ALLOWED_URL_SCHEMES:
                issues.append(
                    "'url' must use one of the following schemes: "
                    + ", ".join(sorted(ALLOWED_URL_SCHEMES))
                )

    if issues:
        raise InvalidManifestError(
            "Invalid content-pack manifest: " + "; ".join(issues)
        )

    # The licence is checked last so that a malformed manifest reports every
    # structural problem before it reports a licensing one.
    assessment = assess_licence(licence)

    return PackManifest(
        id=pack_id,
        name=name,
        version=version,
        description=description,
        cuisines=cuisines,
        license=assessment.identifier,
        size_estimate=size_estimate,
        hash=expected_hash.lower(),
        endpoints=endpoints,
        dependencies=dependencies,
        release_date=release_date,
        url=url,
        size_actual=size_actual,
    )


def _validate_endpoints(raw: Any, issues: list[str]) -> tuple[PackEndpoint, ...]:
    """Validate the ``endpoints`` array of a manifest."""
    if raw is None:
        return ()
    if not isinstance(raw, list):
        issues.append("'endpoints' must be an array")
        return ()

    endpoints: list[PackEndpoint] = []
    for index, item in enumerate(raw):
        if not isinstance(item, Mapping):
            issues.append(f"'endpoints[{index}]' must be an object")
            continue

        method = str(item.get("method", "")).strip().upper()
        path = str(item.get("path", "")).strip()
        auth = str(item.get("auth", "")).strip().lower()

        if method not in ALLOWED_HTTP_METHODS:
            issues.append(
                f"'endpoints[{index}].method' must be one of: "
                + ", ".join(sorted(ALLOWED_HTTP_METHODS))
            )
        if not path.startswith("/"):
            issues.append(f"'endpoints[{index}].path' must start with '/'")
        if auth not in ALLOWED_AUTH_MODES:
            issues.append(
                f"'endpoints[{index}].auth' must be one of: "
                + ", ".join(sorted(ALLOWED_AUTH_MODES))
            )

        endpoints.append(PackEndpoint(method=method, path=path, auth=auth))

    return tuple(endpoints)


def _validate_dependencies(
    raw: Any, pack_id: str, issues: list[str]
) -> tuple[str, ...]:
    """Validate the ``dependencies`` array of a manifest."""
    if raw is None:
        return ()
    if not isinstance(raw, list):
        issues.append("'dependencies' must be an array")
        return ()

    dependencies: list[str] = []
    for index, item in enumerate(raw):
        if not isinstance(item, str) or not item.strip():
            issues.append(f"'dependencies[{index}]' must be a non-empty string")
            continue
        dependency = item.strip()
        if not PACK_ID_PATTERN.match(dependency):
            issues.append(
                f"'dependencies[{index}]' must match the "
                "'atlas.<cuisine>.<label>' format"
            )
            continue
        if dependency == pack_id:
            issues.append("a pack may not depend on itself")
            continue
        if dependency not in dependencies:
            dependencies.append(dependency)

    return tuple(dependencies)


def manifest_to_dict(manifest: PackManifest) -> dict[str, Any]:
    """Render a manifest back into the documented JSON document format."""
    return {
        "id": manifest.id,
        "name": manifest.name,
        "version": manifest.version,
        "description": manifest.description,
        "cuisines": list(manifest.cuisines),
        "license": manifest.license,
        "sizeEstimate": manifest.size_estimate,
        "hash": manifest.hash,
        "sizeActual": manifest.size_actual,
        "endpoints": [
            {"method": endpoint.method, "path": endpoint.path, "auth": endpoint.auth}
            for endpoint in manifest.endpoints
        ],
        "dependencies": list(manifest.dependencies),
        "releaseDate": manifest.release_date,
        "url": manifest.url,
    }


# --- State machine -------------------------------------------------------


class PackState:
    """The lifecycle states a content pack can occupy."""

    DISCOVERED = "discovered"
    DEFERRED = "deferred"
    CONFIRMED = "confirmed"
    DOWNLOADING = "downloading"
    PAUSED = "paused"
    VERIFYING = "verifying"
    INSTALLED = "installed"
    FAILED = "failed"
    CORRUPTED = "corrupted"
    CANCELLED = "cancelled"
    REMOVED = "removed"

    ALL: tuple[str, ...] = (
        DISCOVERED,
        DEFERRED,
        CONFIRMED,
        DOWNLOADING,
        PAUSED,
        VERIFYING,
        INSTALLED,
        FAILED,
        CORRUPTED,
        CANCELLED,
        REMOVED,
    )


#: The legal transitions of the content-pack state machine.
#:
#: The ``state`` column describes the lifecycle of the current *request* for
#: a pack; whether content is physically present on disk is recorded by
#: ``install_path`` and ``installed_version``. A pack may therefore be in the
#: ``installed`` state and still accept a fresh ``confirmed`` transition when
#: a newer version is offered — the update then re-enters the confirmation
#: gate before anything is downloaded.
#:
#: Deferring a confirmed pack is legal: postponing the decision withdraws the
#: confirmation, which is why the transition clears the confirming user.
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    PackState.DISCOVERED: frozenset(
        {
            PackState.CONFIRMED,
            PackState.DEFERRED,
            PackState.CANCELLED,
            PackState.REMOVED,
        }
    ),
    PackState.DEFERRED: frozenset(
        {
            PackState.DEFERRED,
            PackState.CONFIRMED,
            PackState.CANCELLED,
            PackState.REMOVED,
        }
    ),
    PackState.CONFIRMED: frozenset(
        {
            PackState.CONFIRMED,
            PackState.DEFERRED,
            PackState.DOWNLOADING,
            PackState.PAUSED,
            PackState.CANCELLED,
        }
    ),
    PackState.DOWNLOADING: frozenset(
        {
            PackState.VERIFYING,
            PackState.PAUSED,
            PackState.FAILED,
            PackState.CANCELLED,
        }
    ),
    PackState.PAUSED: frozenset({PackState.CONFIRMED, PackState.CANCELLED}),
    PackState.VERIFYING: frozenset(
        {PackState.INSTALLED, PackState.CORRUPTED, PackState.FAILED}
    ),
    PackState.INSTALLED: frozenset(
        {
            PackState.CONFIRMED,
            PackState.DOWNLOADING,
            PackState.CORRUPTED,
            PackState.REMOVED,
        }
    ),
    PackState.FAILED: frozenset(
        {
            PackState.CONFIRMED,
            PackState.PAUSED,
            PackState.CANCELLED,
            PackState.REMOVED,
        }
    ),
    PackState.CORRUPTED: frozenset({PackState.CONFIRMED, PackState.REMOVED}),
    PackState.CANCELLED: frozenset({PackState.CONFIRMED, PackState.REMOVED}),
    PackState.REMOVED: frozenset(),
}


def can_transition(current: str, target: str) -> bool:
    """Whether ``current`` may move to ``target``."""
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


def transition(pack: ContentPack, target: str) -> None:
    """Move ``pack`` to ``target``, rejecting illegal transitions.

    Raises:
        InvalidPackTransitionError: The transition is not permitted.
    """
    current = pack.state
    if not can_transition(current, target):
        raise InvalidPackTransitionError(
            f"Cannot move content pack from '{current}' to '{target}'"
        )
    pack.state = target
    pack.updated_at = utcnow()


# --- Integrity helpers ----------------------------------------------------


def sha256_file(path: Path, *, chunk_size: int = 1024 * 1024) -> str:
    """Return the hexadecimal SHA-256 digest of a file.

    The file is read in chunks so that a large archive never has to be held
    in memory in full.
    """
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def expected_digest(manifest_hash: str) -> str:
    """Return the bare hexadecimal digest carried by a manifest hash."""
    match = HASH_PATTERN.match(manifest_hash.strip())
    if match is None:
        raise InvalidManifestError(
            f"'{manifest_hash}' is not a valid 'sha256:<digest>' manifest hash"
        )
    return match.group(1).lower()


def directory_size(path: Path) -> int:
    """Return the total size in bytes of every file below ``path``."""
    if not path.exists():
        return 0
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


# --- Pack sources ---------------------------------------------------------


class PackSource(Protocol):
    """The transport contract used by the download orchestrator.

    A source materialises the pack archive for ``manifest`` at ``destination``
    and returns the number of bytes written. Implementations may read from the
    network, a local mirror, a content-addressed store or anything else —
    the orchestrator never assumes a transport.
    """

    def fetch(self, manifest: PackManifest, destination: Path) -> int:
        """Materialise the pack archive and return the bytes written."""
        ...


class LocalPackSource:
    """Serve pack archives from a local directory.

    This is the only transport shipped with the engine. It keeps the default
    runtime offline and lets the test suite exercise the whole download,
    verification and installation path without touching the network.
    """

    def __init__(
        self,
        root: Path,
        *,
        filename_template: str = "{pack_id}.zip",
    ) -> None:
        """Bind the source to ``root``.

        Args:
            root: The directory holding the pack archives.
            filename_template: The archive name for a pack. ``{pack_id}`` is
                replaced with the pack identifier.
        """
        self.root = Path(root)
        self.filename_template = filename_template

    def archive_path(self, manifest: PackManifest) -> Path:
        """Return the archive path a manifest maps to in this source."""
        return self.root / self.filename_template.format(pack_id=manifest.id)

    def fetch(self, manifest: PackManifest, destination: Path) -> int:
        """Copy the pack archive to ``destination``.

        Raises:
            PackSourceUnavailableError: The archive is missing or unreadable.
        """
        archive = self.archive_path(manifest)
        if not archive.is_file():
            raise PackSourceUnavailableError(
                f"Content pack '{manifest.id}' is not available from the "
                "configured source"
            )
        try:
            shutil.copyfile(archive, destination)
        except OSError as exc:
            raise PackSourceUnavailableError(
                f"Content pack '{manifest.id}' could not be read from the "
                "configured source"
            ) from exc
        return destination.stat().st_size


# --- Persistence helpers --------------------------------------------------


def _pack_or_404(session: Session, pack_id: str) -> ContentPack:
    """Return the pack with ``pack_id`` or raise a not-found error."""
    statement = select(ContentPack).where(col(ContentPack.pack_id) == pack_id)
    pack = session.exec(statement).first()
    if pack is None:
        raise ContentPackNotFoundError(f"Content pack '{pack_id}' was not found")
    return pack


def get_pack(session: Session, pack_id: str) -> ContentPack:
    """Return a single content pack by its identifier."""
    return _pack_or_404(session, pack_id)


def list_packs(
    session: Session,
    *,
    page: int = 1,
    per_page: int = DEFAULT_PAGE_SIZE,
    sort: str = "pack_id",
    order: str = "asc",
    state: str | None = None,
    cuisine: str | None = None,
) -> Page[ContentPack]:
    """Return a filtered, sorted page of content packs.

    Raises:
        InvalidPackError: The page, page size, sort field or sort order is
            out of range.
    """
    if page < 1:
        raise InvalidPackError("page must be 1 or greater")
    if per_page < 1 or per_page > MAX_PAGE_SIZE:
        raise InvalidPackError(f"per_page must be between 1 and {MAX_PAGE_SIZE}")
    if sort not in SORTABLE_FIELDS:
        raise InvalidPackError(
            f"Cannot sort by '{sort}'. Sortable fields: {', '.join(SORTABLE_FIELDS)}"
        )

    direction = order.strip().lower()
    if direction not in SORT_ORDERS:
        raise InvalidPackError(f"Sort order must be one of: {', '.join(SORT_ORDERS)}")

    conditions: list[Any] = []
    if state is not None:
        conditions.append(col(ContentPack.state) == state)
    if cuisine is not None:
        conditions.append(
            col(ContentPack.cuisines).like(f'%"{cuisine.strip().lower()}"%')
        )

    statement = select(ContentPack)
    count_statement = select(func.count(col(ContentPack.id)))
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)

    column = getattr(ContentPack, sort)
    ordering = column.desc() if direction == "desc" else column.asc()
    statement = (
        statement.order_by(ordering).offset((page - 1) * per_page).limit(per_page)
    )

    items = list(session.exec(statement).all())
    total = int(session.exec(count_statement).one())

    return Page(page=page, per_page=per_page, total=total, items=items)


def manifest_from_record(pack: ContentPack) -> PackManifest:
    """Rebuild the manifest a stored pack was registered with."""
    endpoints = tuple(
        PackEndpoint(
            method=str(item.get("method", "")),
            path=str(item.get("path", "")),
            auth=str(item.get("auth", "")),
        )
        for item in _load_json(pack.endpoints, [])
    )
    return PackManifest(
        id=pack.pack_id,
        name=pack.name,
        version=pack.version,
        description=pack.description,
        cuisines=tuple(_load_json(pack.cuisines, [])),
        license=pack.license,
        size_estimate=pack.size_estimate,
        hash=pack.expected_hash,
        endpoints=endpoints,
        dependencies=tuple(_load_json(pack.dependencies, [])),
        release_date=pack.release_date,
        url=pack.source_url,
        size_actual=pack.size_actual,
    )


def _load_json(raw: str | None, fallback: Any) -> Any:
    """Parse a JSON column, falling back when it is absent or malformed."""
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return fallback


def register_pack(session: Session, manifest: PackManifest) -> ContentPack:
    """Register or refresh the manifest of a content pack.

    Registration never installs anything: it records the offered manifest and
    puts the pack back into the ``discovered`` state so that a fresh user
    confirmation is required before any download. An already-installed pack
    keeps its installed files and installed version, so the previously
    installed version stays usable offline until an update succeeds.

    Raises:
        InvalidLicenceError: The licence needs review and must be recorded as
            such before the pack can be offered.
    """
    assessment = assess_licence(manifest.license)
    now = utcnow()

    statement = select(ContentPack).where(col(ContentPack.pack_id) == manifest.id)
    existing = session.exec(statement).first()

    if existing is None:
        pack = ContentPack(
            pack_id=manifest.id,
            name=manifest.name,
            version=manifest.version,
            description=manifest.description,
            cuisines=json.dumps(list(manifest.cuisines)),
            license=assessment.identifier,
            license_category=assessment.category,
            attribution_required=assessment.attribution_required,
            size_estimate=manifest.size_estimate,
            expected_hash=manifest.hash,
            state=PackState.DISCOVERED,
            source_url=manifest.url,
            endpoints=json.dumps(
                [
                    {
                        "method": endpoint.method,
                        "path": endpoint.path,
                        "auth": endpoint.auth,
                    }
                    for endpoint in manifest.endpoints
                ]
            ),
            dependencies=json.dumps(list(manifest.dependencies)),
            release_date=manifest.release_date,
            created_at=now,
            updated_at=now,
        )
        session.add(pack)
        session.commit()
        session.refresh(pack)
        return pack

    existing.name = manifest.name
    existing.version = manifest.version
    existing.description = manifest.description
    existing.cuisines = json.dumps(list(manifest.cuisines))
    existing.license = assessment.identifier
    existing.license_category = assessment.category
    existing.attribution_required = assessment.attribution_required
    existing.size_estimate = manifest.size_estimate
    existing.expected_hash = manifest.hash
    existing.source_url = manifest.url
    existing.endpoints = json.dumps(
        [
            {
                "method": endpoint.method,
                "path": endpoint.path,
                "auth": endpoint.auth,
            }
            for endpoint in manifest.endpoints
        ]
    )
    existing.dependencies = json.dumps(list(manifest.dependencies))
    existing.release_date = manifest.release_date
    existing.confirmed_by = None
    existing.confirmed_at = None
    existing.last_error = None

    if existing.state not in (PackState.DOWNLOADING, PackState.VERIFYING):
        if existing.install_path is not None and existing.state == PackState.INSTALLED:
            # The installed version stays installed and usable; the newly
            # offered version re-enters the confirmation gate as soon as the
            # user asks for it.
            existing.state = PackState.INSTALLED
        else:
            existing.state = PackState.DISCOVERED
    existing.updated_at = now

    session.add(existing)
    session.commit()
    session.refresh(existing)
    return existing


# --- State transitions ----------------------------------------------------


def confirm_pack(session: Session, pack_id: str, *, user_id: int) -> ContentPack:
    """Confirm a pack download on behalf of ``user_id``.

    This is the explicit user-confirmation gate: no download may begin until
    this call has recorded a confirmed request.

    Raises:
        ContentPackNotFoundError: No pack with that identifier exists.
        InvalidPackTransitionError: The pack cannot be confirmed from its
            current state.
    """
    pack = _pack_or_404(session, pack_id)
    if pack.state == PackState.PAUSED:
        raise InvalidPackTransitionError(
            "A paused content pack must be resumed before it can be confirmed"
        )

    transition(pack, PackState.CONFIRMED)
    pack.confirmed_by = user_id
    pack.confirmed_at = utcnow()
    pack.last_error = None

    session.add(pack)
    session.commit()
    session.refresh(pack)
    return pack


def defer_pack(session: Session, pack_id: str) -> ContentPack:
    """Defer a pack download — the user postpones the decision."""
    pack = _pack_or_404(session, pack_id)
    transition(pack, PackState.DEFERRED)
    pack.confirmed_by = None
    pack.confirmed_at = None

    session.add(pack)
    session.commit()
    session.refresh(pack)
    return pack


def pause_pack(session: Session, pack_id: str) -> ContentPack:
    """Pause a pending or failing download."""
    pack = _pack_or_404(session, pack_id)
    transition(pack, PackState.PAUSED)

    session.add(pack)
    session.commit()
    session.refresh(pack)
    return pack


def resume_pack(session: Session, pack_id: str) -> ContentPack:
    """Resume a paused download by re-arming its confirmed request."""
    pack = _pack_or_404(session, pack_id)
    if pack.state != PackState.PAUSED:
        raise InvalidPackTransitionError(f"Content pack '{pack_id}' is not paused")

    transition(pack, PackState.CONFIRMED)
    session.add(pack)
    session.commit()
    session.refresh(pack)
    return pack


def retry_pack(session: Session, pack_id: str) -> ContentPack:
    """Re-arm a failed or corrupted download for another attempt."""
    pack = _pack_or_404(session, pack_id)
    transition(pack, PackState.CONFIRMED)
    pack.last_error = None

    session.add(pack)
    session.commit()
    session.refresh(pack)
    return pack


def cancel_pack(session: Session, pack_id: str) -> ContentPack:
    """Cancel a pending download."""
    pack = _pack_or_404(session, pack_id)
    transition(pack, PackState.CANCELLED)
    pack.confirmed_by = None
    pack.confirmed_at = None

    session.add(pack)
    session.commit()
    session.refresh(pack)
    return pack


def set_attribution(session: Session, pack_id: str, *, attribution: str) -> ContentPack:
    """Record the attribution text that must be displayed for a pack."""
    pack = _pack_or_404(session, pack_id)
    cleaned = attribution.strip()
    pack.attribution = cleaned or None
    pack.updated_at = utcnow()

    session.add(pack)
    session.commit()
    session.refresh(pack)
    return pack


@dataclass(frozen=True)
class _InstallSnapshot:
    """The installed state captured before a download attempt.

    The snapshot lets a failed download restore the previously installed
    pack exactly — files, version, sizes and digest — so an update that
    fails never takes a working pack away from the user.
    """

    install_path: str | None
    installed_version: str | None
    size_actual: int | None
    download_size: int | None
    actual_hash: str | None
    installed_at: datetime | None


def _snapshot(pack: ContentPack) -> _InstallSnapshot:
    """Capture the currently installed state of ``pack``."""
    return _InstallSnapshot(
        install_path=pack.install_path,
        installed_version=pack.installed_version,
        size_actual=pack.size_actual,
        download_size=pack.download_size,
        actual_hash=pack.actual_hash,
        installed_at=pack.installed_at,
    )


def _restore_snapshot(pack: ContentPack, snapshot: _InstallSnapshot) -> None:
    """Write a previously captured installed state back onto ``pack``."""
    pack.install_path = snapshot.install_path
    pack.installed_version = snapshot.installed_version
    pack.size_actual = snapshot.size_actual
    pack.download_size = snapshot.download_size
    pack.actual_hash = snapshot.actual_hash
    pack.installed_at = snapshot.installed_at


# --- Orchestration --------------------------------------------------------


class ContentPackOrchestrator:
    """Download, verify and install content packs atomically.

    The orchestrator owns the filesystem side of the lifecycle. It never
    touches the installed pack directory until the downloaded payload has
    been verified, so a failed or corrupted download can never leave a
    half-installed pack behind and never disturbs a pack that is already
    installed.
    """

    def __init__(
        self,
        *,
        install_root: Path,
        source: PackSource | None = None,
        licence_root: Path | None = None,
    ) -> None:
        """Bind the orchestrator to an install root and a transport.

        Args:
            install_root: The directory that holds the installed packs.
            source: The transport used to fetch pack archives. ``None`` means
                no transport is configured, so downloads are refused rather
                than reaching out to an unknown location.
            licence_root: The directory that holds the per-pack licence
                metadata files required by ``ARCHITECTURE.md``
                (``content/licenses/``). Defaults to a ``licenses`` directory
                beside the install root.
        """
        self.install_root = Path(install_root)
        self.source = source
        self._licence_root = Path(licence_root) if licence_root is not None else None

    # --- Paths ---

    def pack_directory(self, pack_id: str) -> Path:
        """Return the directory an installed pack lives in."""
        return self.install_root / pack_id

    def staging_root(self) -> Path:
        """Return the directory used to stage a pack before installation."""
        return self.install_root / ".staging"

    def backup_root(self) -> Path:
        """Return the directory used to hold a replaced pack."""
        return self.install_root / ".backup"

    def licence_root(self) -> Path:
        """Return the directory holding the per-pack licence metadata.

        ``ARCHITECTURE.md`` requires the licence metadata of every pack to be
        stored in ``content/licenses/``, one file per pack, so the attribution
        owed to a content author survives independently of the database.
        """
        if self._licence_root is not None:
            return self._licence_root
        return self.install_root.parent / "licenses"

    def licence_path(self, pack_id: str) -> Path:
        """Return the path of a pack's licence metadata file."""
        return self.licence_root() / f"{pack_id}.json"

    # --- Installation ---

    def install(
        self,
        session: Session,
        pack: ContentPack,
        *,
        user_id: int,
    ) -> ContentPack:
        """Download, verify and atomically install a confirmed pack.

        The pack must be in the ``confirmed`` state and the confirmation must
        belong to ``user_id``. On success the pack moves to ``installed`` and
        its actual size and digest are recorded. On any failure the partial
        state is removed, the previously installed version is left untouched
        and the pack moves to ``failed`` or ``corrupted``.

        Raises:
            PackConfirmationRequiredError: The pack was not confirmed, or the
                confirmation belongs to another user.
            PackSourceUnavailableError: No transport is configured, or the
                transport could not serve the pack.
            IntegrityVerificationError: The payload did not match the
                manifest hash.
            PackInstallationError: The verified payload could not be installed.
        """
        if self.source is None:
            raise PackSourceUnavailableError(
                "No content-pack source is configured for this installation"
            )

        if pack.state != PackState.CONFIRMED:
            raise PackConfirmationRequiredError(
                f"Content pack '{pack.pack_id}' must be confirmed before it can "
                "be downloaded"
            )
        if pack.confirmed_by != user_id:
            raise PackConfirmationRequiredError(
                f"Content pack '{pack.pack_id}' was not confirmed by the "
                "requesting user"
            )

        manifest = manifest_from_record(pack)
        expected = expected_digest(manifest.hash)

        # Snapshot the installed state so a failure can restore it exactly.
        previous = _snapshot(pack)

        self.staging_root().mkdir(parents=True, exist_ok=True)
        staging = Path(
            tempfile.mkdtemp(prefix=f"{manifest.id}-", dir=self.staging_root())
        )
        archive = staging / "pack.zip"

        try:
            transition(pack, PackState.DOWNLOADING)
            pack.updated_at = utcnow()
            session.add(pack)
            session.commit()

            download_size = self.source.fetch(manifest, archive)

            transition(pack, PackState.VERIFYING)
            pack.updated_at = utcnow()
            session.add(pack)
            session.commit()

            actual = sha256_file(archive)
            if actual != expected:
                # The payload does not match the manifest. The download is
                # discarded and the failed digest is recorded so the
                # integrity event can be audited; the previously installed
                # version is restored by the rollback handler.
                pack.actual_hash = actual
                pack.last_error = (
                    f"Integrity verification failed for '{manifest.id}': "
                    f"expected {expected}, got {actual}"
                )
                pack.updated_at = utcnow()
                session.add(pack)
                session.commit()
                logger.warning(
                    "Content pack integrity check failed: pack_id=%s "
                    "expected_hash=%s actual_hash=%s timestamp=%s",
                    manifest.id,
                    expected,
                    actual,
                    utcnow().isoformat(),
                )
                raise IntegrityVerificationError(
                    f"Integrity verification failed for '{manifest.id}'. "
                    "The pack may be corrupted."
                )

            staged = staging / "pack"
            data_directory = staged / "data"
            try:
                self._extract(archive, data_directory)
            except zipfile.BadZipFile as exc:
                raise PackInstallationError(
                    f"Content pack '{manifest.id}' is not a readable archive"
                ) from exc

            (staged / "manifest.json").write_text(
                json.dumps(manifest_to_dict(manifest), indent=2, sort_keys=True),
                encoding="utf-8",
            )
            (staged / "hash.txt").write_text(manifest.hash + "\n", encoding="utf-8")
            # The verified archive is kept beside the extracted content so the
            # pack can be re-verified locally on every start-up, exactly as
            # the integrity protocol in ARCHITECTURE.md requires.
            os.replace(archive, staged / "pack.zip")

            size_actual = directory_size(staged)
            final_directory = self.pack_directory(manifest.id)
            backup = self._swap_into_place(staged, final_directory)

            transition(pack, PackState.INSTALLED)
            pack.install_path = str(final_directory)
            pack.installed_version = manifest.version
            pack.size_actual = size_actual
            pack.download_size = download_size
            pack.actual_hash = actual
            pack.installed_at = utcnow()
            pack.last_error = None
            pack.updated_at = utcnow()

            try:
                session.add(pack)
                session.commit()
            except Exception:
                # The database rejected the new installation, so the swap has
                # to be undone as well; the previous pack must stay exactly
                # as it was.
                self._undo_swap(final_directory, backup)
                raise
            session.refresh(pack)
            self._discard_backup(backup)
            self._write_licence_metadata(pack)
            return pack
        except Exception as exc:
            self._restore(
                pack,
                previous=previous,
                session=session,
                corrupted=isinstance(exc, IntegrityVerificationError),
                error=str(exc),
            )
            raise
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def _extract(self, archive: Path, destination: Path) -> None:
        """Extract an archive, refusing unsafe member paths.

        Raises:
            PackInstallationError: The archive contains a path that escapes
                the destination directory, a symbolic link or an oversized
                payload.
        """
        destination.mkdir(parents=True, exist_ok=True)
        root = destination.resolve()

        with zipfile.ZipFile(archive) as bundle:
            members = bundle.infolist()
            total = sum(member.file_size for member in members)
            if total > MAX_UNPACKED_BYTES:
                raise PackInstallationError(
                    "Content pack archive is larger than the supported limit"
                )

            for member in members:
                target = (destination / member.filename).resolve()
                if not target.is_relative_to(root):
                    raise PackInstallationError(
                        "Content pack archive contains an unsafe file path"
                    )
                mode = member.external_attr >> 16
                if mode and (mode & 0o170000) == 0o120000:
                    raise PackInstallationError(
                        "Content pack archive contains a symbolic link"
                    )

            bundle.extractall(destination)

    def _swap_into_place(self, staged: Path, final_directory: Path) -> Path | None:
        """Move a staged pack into place.

        The previously installed directory is moved aside into the backup
        root rather than deleted, so the swap can be undone if the database
        refuses the new installation. The caller owns the returned backup
        path and must either discard it or restore it.

        Returns:
            The backup path of the replaced pack, or ``None`` when there was
            no previous installation.

        Raises:
            PackInstallationError: The swap failed; the previous pack has
                been restored.
        """
        backup: Path | None = None
        if final_directory.exists():
            self.backup_root().mkdir(parents=True, exist_ok=True)
            backup = self.backup_root() / f"{final_directory.name}-{uuid.uuid4().hex}"
            os.replace(final_directory, backup)

        try:
            os.replace(staged, final_directory)
        except OSError as exc:
            if backup is not None and not final_directory.exists():
                os.replace(backup, final_directory)
            raise PackInstallationError(
                "Content pack could not be installed atomically"
            ) from exc
        return backup

    @staticmethod
    def _discard_backup(backup: Path | None) -> None:
        """Delete the directory that held the replaced pack."""
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)

    @staticmethod
    def _undo_swap(final_directory: Path, backup: Path | None) -> None:
        """Put the replaced pack back after a failed installation."""
        if backup is None:
            shutil.rmtree(final_directory, ignore_errors=True)
            return
        shutil.rmtree(final_directory, ignore_errors=True)
        try:
            os.replace(backup, final_directory)
        except OSError:
            # The previous pack could not be restored; it is kept in the
            # backup root so the failure is recoverable by hand.
            logger.error(
                "Content pack rollback failed; previous files kept at %s",
                backup,
            )

    def _restore(
        self,
        pack: ContentPack,
        *,
        previous: _InstallSnapshot,
        session: Session,
        corrupted: bool = False,
        error: str | None = None,
    ) -> None:
        """Restore the recorded install state after a failed attempt.

        The previously installed version keeps its files, its installed
        version and its recorded sizes, so an update that fails never takes
        the working pack away from the user. A pack that was never
        installed simply falls back to the ``failed`` state — or to the
        ``corrupted`` state when the payload failed its integrity check.
        """
        if previous.install_path is not None:
            # A working installation exists — restore its recorded metadata
            # and leave the files exactly as they were.
            _restore_snapshot(pack, previous)
            pack.state = PackState.CORRUPTED if corrupted else PackState.FAILED
        else:
            pack.state = PackState.CORRUPTED if corrupted else PackState.FAILED
            pack.install_path = None
            pack.installed_version = None
            pack.size_actual = None
            pack.download_size = None
            pack.installed_at = None
            if not corrupted:
                pack.actual_hash = None

        if error:
            pack.last_error = error
        pack.updated_at = utcnow()

        session.add(pack)
        session.commit()

    # --- Verification and removal ---

    def verify_installed(self, session: Session, pack: ContentPack) -> ContentPack:
        """Re-verify an installed pack against its manifest hash.

        The check is entirely local, so it works while offline. A mismatch
        rolls the pack back: the files are removed and the pack is marked
        corrupted.

        Raises:
            PackInstallationError: The pack is not installed.
            IntegrityVerificationError: The installed files no longer match
                the manifest hash; the pack has been rolled back.
        """
        if not pack.install_path:
            raise PackInstallationError(
                f"Content pack '{pack.pack_id}' is not installed"
            )

        directory = Path(pack.install_path)
        archive = directory / "pack.zip"

        if not directory.is_dir() or not archive.is_file():
            shutil.rmtree(directory, ignore_errors=True)
            pack.state = PackState.CORRUPTED
            pack.install_path = None
            pack.installed_version = None
            pack.size_actual = None
            pack.actual_hash = None
            pack.last_error = (
                f"Installed content pack '{pack.pack_id}' is missing from disk"
            )
            pack.updated_at = utcnow()
            session.add(pack)
            session.commit()
            raise IntegrityVerificationError(
                f"Content pack '{pack.pack_id}' is missing from disk and has "
                "been rolled back"
            )

        expected = expected_digest(pack.expected_hash)
        actual = sha256_file(archive)
        if actual != expected:
            shutil.rmtree(directory, ignore_errors=True)
            pack.state = PackState.CORRUPTED
            pack.actual_hash = actual
            pack.install_path = None
            pack.installed_version = None
            pack.size_actual = None
            pack.last_error = (
                f"Integrity verification failed for '{pack.pack_id}': "
                f"expected {expected}, got {actual}"
            )
            pack.updated_at = utcnow()
            session.add(pack)
            session.commit()
            raise IntegrityVerificationError(
                f"Integrity verification failed for '{pack.pack_id}'. The pack "
                "has been removed."
            )

        pack.actual_hash = actual
        pack.updated_at = utcnow()
        session.add(pack)
        session.commit()
        session.refresh(pack)
        return pack

    def _write_licence_metadata(self, pack: ContentPack) -> None:
        """Write the pack's licence metadata to ``content/licenses/``.

        The file is the on-disk record of the attribution ATLAS owes to the
        content author. It is written only once the installation has been
        committed, so it never describes a pack that is not actually
        installed.
        """
        root = self.licence_root()
        root.mkdir(parents=True, exist_ok=True)
        metadata = {
            "packId": pack.pack_id,
            "name": pack.name,
            "version": pack.installed_version or pack.version,
            "license": pack.license,
            "licenseCategory": pack.license_category,
            "attributionRequired": pack.attribution_required,
            "attribution": pack.attribution,
            "installedAt": pack.installed_at.isoformat() if pack.installed_at else None,
        }
        path = self.licence_path(pack.pack_id)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(metadata, indent=2, sort_keys=True), encoding="utf-8"
        )
        os.replace(temporary, path)

    def remove(self, session: Session, pack: ContentPack) -> ContentPack:
        """Remove an installed pack and mark the record as removed.

        Raises:
            InvalidPackTransitionError: The pack cannot be removed from its
                current state.
        """
        transition(pack, PackState.REMOVED)

        if pack.install_path:
            shutil.rmtree(Path(pack.install_path), ignore_errors=True)

        self.licence_path(pack.pack_id).unlink(missing_ok=True)

        pack.install_path = None
        pack.installed_version = None
        pack.size_actual = None
        pack.download_size = None
        pack.actual_hash = None
        pack.installed_at = None
        pack.confirmed_by = None
        pack.confirmed_at = None
        pack.updated_at = utcnow()

        session.add(pack)
        session.commit()
        session.refresh(pack)
        return pack


__all__ = [
    "ALLOWED_AUTH_MODES",
    "ALLOWED_HTTP_METHODS",
    "ALLOWED_TRANSITIONS",
    "DEFAULT_PAGE_SIZE",
    "LICENCE_ALLOWED",
    "LICENCE_REVIEW_COPYLEFT",
    "LICENCE_REVIEW_NONCOMMERCIAL",
    "MAX_PAGE_SIZE",
    "SORTABLE_FIELDS",
    "SORT_ORDERS",
    "SPDX_ALLOWED",
    "SPDX_KNOWN",
    "SPDX_REVIEW_COPYLEFT",
    "SPDX_REVIEW_NONCOMMERCIAL",
    "ContentPackNotFoundError",
    "ContentPackOrchestrator",
    "ContentPackServiceError",
    "IntegrityVerificationError",
    "InvalidLicenceError",
    "InvalidManifestError",
    "InvalidPackError",
    "InvalidPackTransitionError",
    "LicenceAssessment",
    "LocalPackSource",
    "PackConfirmationRequiredError",
    "PackEndpoint",
    "PackInstallationError",
    "PackManifest",
    "PackSource",
    "PackSourceUnavailableError",
    "PackState",
    "Page",
    "assess_licence",
    "can_transition",
    "cancel_pack",
    "confirm_pack",
    "defer_pack",
    "directory_size",
    "expected_digest",
    "get_pack",
    "list_packs",
    "manifest_from_record",
    "manifest_to_dict",
    "normalise_licence",
    "pause_pack",
    "register_pack",
    "resume_pack",
    "retry_pack",
    "set_attribution",
    "sha256_file",
    "transition",
    "validate_manifest",
]
