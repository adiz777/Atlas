"""Tests for the ATLAS content-pack manifest and download orchestration (T107).

The suite is split in three parts:

* **Manifest and licence tests** prove that a manifest is only accepted when
  it satisfies the format documented in ``ARCHITECTURE.md`` and that its
  licence identifier resolves against the curated SPDX set (DECISIONS.md
  D012).
* **State-machine and orchestration tests** prove the user-confirmation gate,
  the SHA-256 integrity check, the atomic install and the rollback that leaves
  a previously installed pack untouched when an update fails.
* **API tests** prove the versioned HTTP surface: the error envelope, the
  pagination envelope, the role checks and the explicit confirmation
  endpoints.

Every download in this suite is served by the local mirror transport — no
test ever reaches the network.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from atlas.core.api.content_packs import get_content_pack_orchestrator
from atlas.core.db.models import User
from atlas.core.services import content_packs as pack_service
from atlas.core.services.content_packs import (
    ContentPackNotFoundError,
    IntegrityVerificationError,
    InvalidLicenceError,
    InvalidManifestError,
    InvalidPackTransitionError,
    PackConfirmationRequiredError,
    PackInstallationError,
    PackSourceUnavailableError,
)

# --- Helpers -------------------------------------------------------------

#: Identifier of the pack used throughout the suite.
PACK_ID = "atlas.italian.v1"

#: Files placed inside the fixture archive.
ARCHIVE_FILES = {
    "recipes/carbonara.json": json.dumps({"name": "Carbonara", "steps": 4}),
    "recipes/risotto.json": json.dumps({"name": "Risotto", "steps": 6}),
}


def _make_archive(path: Path, files: dict[str, str] | None = None) -> Path:
    """Write a zip archive and return its path."""
    payload = ARCHIVE_FILES if files is None else files
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, content in payload.items():
            bundle.writestr(name, content)
    return path


def _manifest(
    archive: Path | None = None,
    *,
    pack_id: str = PACK_ID,
    **overrides: Any,
) -> dict[str, Any]:
    """Build a valid manifest, optionally bound to ``archive``'s digest."""
    digest = "sha256:" + "0" * 64
    if archive is not None:
        digest = "sha256:" + hashlib.sha256(archive.read_bytes()).hexdigest()

    manifest: dict[str, Any] = {
        "id": pack_id,
        "name": "Italian Kitchen",
        "version": "1.0.0",
        "description": "Italian recipes and ingredient reference data",
        "cuisines": ["Italian"],
        "license": "CC-BY-4.0",
        "sizeEstimate": 4096,
        "hash": digest,
        "sizeActual": None,
        "endpoints": [
            {"method": "GET", "path": "/recipes", "auth": "none"},
            {"method": "GET", "path": "/ingredients", "auth": "bearer"},
        ],
        "dependencies": [],
        "releaseDate": "2026-01-15",
        "url": None,
    }
    manifest.update(overrides)
    return manifest


def _register(
    session: Session,
    manifest: dict[str, Any] | None = None,
) -> pack_service.ContentPack:
    """Validate and register a manifest, returning the stored pack."""
    payload = manifest if manifest is not None else _manifest()
    return pack_service.register_pack(session, pack_service.validate_manifest(payload))


def _make_user(session: Session, username: str = "packer") -> User:
    """Create a user that can confirm a download."""
    user = User(
        username=username,
        email=f"{username}@example.com",
        hashed_password=User.hash_password("correct-horse-battery-staple"),
        is_active=True,
        is_verified=True,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@pytest.fixture
def source_dir(tmp_path: Path) -> Path:
    """Return the directory holding the local pack mirror."""
    root = tmp_path / "mirror"
    root.mkdir()
    return root


@pytest.fixture
def install_root(tmp_path: Path) -> Path:
    """Return the directory the packs are installed into."""
    root = tmp_path / "content" / "packs"
    root.mkdir(parents=True)
    return root


@pytest.fixture
def orchestrator(
    install_root: Path, source_dir: Path
) -> pack_service.ContentPackOrchestrator:
    """Return an orchestrator backed by the local mirror."""
    return pack_service.ContentPackOrchestrator(
        install_root=install_root,
        source=pack_service.LocalPackSource(source_dir),
    )


@pytest.fixture
def api_orchestrator(
    app, install_root: Path, source_dir: Path
) -> Iterator[pack_service.ContentPackOrchestrator]:
    """Point the HTTP surface at a temporary install root and mirror."""
    orchestrator = pack_service.ContentPackOrchestrator(
        install_root=install_root,
        source=pack_service.LocalPackSource(source_dir),
    )
    app.dependency_overrides[get_content_pack_orchestrator] = lambda: orchestrator
    try:
        yield orchestrator
    finally:
        app.dependency_overrides.pop(get_content_pack_orchestrator, None)


def _assert_error_envelope(response, status_code: int, code: str) -> dict[str, Any]:
    """Assert the response carries the ATLAS error envelope."""
    assert response.status_code == status_code, response.text
    body: dict[str, Any] = response.json()
    assert set(body) == {"error"}, body
    assert set(body["error"]) == {"code", "message"}, body
    assert body["error"]["code"] == code, body
    assert isinstance(body["error"]["message"], str), body
    return body


# --- Manifest validation -------------------------------------------------


class TestManifestValidation:
    """The documented manifest format is enforced strictly."""

    def test_valid_manifest_is_accepted(self) -> None:
        manifest = pack_service.validate_manifest(_manifest())
        assert manifest.id == PACK_ID
        assert manifest.version == "1.0.0"
        assert manifest.cuisines == ("italian",)
        assert manifest.license == "CC-BY-4.0"
        assert manifest.size_estimate == 4096
        assert len(manifest.endpoints) == 2
        assert manifest.endpoints[0].method == "GET"
        assert manifest.endpoints[1].auth == "bearer"

    def test_cuisines_are_normalised_and_deduplicated(self) -> None:
        manifest = pack_service.validate_manifest(
            _manifest(cuisines=["Italian", "italian", " Italian "])
        )
        assert manifest.cuisines == ("italian",)

    def test_missing_fields_are_reported_together(self) -> None:
        with pytest.raises(InvalidManifestError) as excinfo:
            pack_service.validate_manifest({"id": PACK_ID})
        message = str(excinfo.value)
        assert "'name'" in message
        assert "'version'" in message
        assert "'hash'" in message

    def test_manifest_must_be_an_object(self) -> None:
        with pytest.raises(InvalidManifestError):
            pack_service.validate_manifest(["not", "an", "object"])  # type: ignore[arg-type]

    def test_pack_id_must_follow_the_documented_format(self) -> None:
        with pytest.raises(InvalidManifestError, match=r"atlas\.<cuisine>\.<label>"):
            pack_service.validate_manifest(_manifest(pack_id="italian-v1"))

    def test_version_must_be_semver(self) -> None:
        with pytest.raises(InvalidManifestError, match="SemVer"):
            pack_service.validate_manifest(_manifest(version="1.0"))

    def test_hash_must_be_a_sha256_digest(self) -> None:
        with pytest.raises(InvalidManifestError, match="sha256:"):
            pack_service.validate_manifest(_manifest(hash="deadbeef"))

    def test_hash_accepts_upper_case_hex(self) -> None:
        digest = "A" * 64
        manifest = pack_service.validate_manifest(_manifest(hash=f"sha256:{digest}"))
        assert manifest.hash == f"sha256:{digest.lower()}"

    def test_size_estimate_must_be_a_non_negative_integer(self) -> None:
        with pytest.raises(InvalidManifestError, match="sizeEstimate"):
            pack_service.validate_manifest(_manifest(sizeEstimate=-1))

    def test_release_date_must_be_iso8601(self) -> None:
        with pytest.raises(InvalidManifestError, match="ISO 8601"):
            pack_service.validate_manifest(_manifest(releaseDate="15/01/2026"))

    def test_endpoints_must_declare_a_known_method_and_auth_mode(self) -> None:
        with pytest.raises(InvalidManifestError) as excinfo:
            pack_service.validate_manifest(
                _manifest(
                    endpoints=[{"method": "TRACE", "path": "no-slash", "auth": "oauth"}]
                )
            )
        message = str(excinfo.value)
        assert "endpoints[0].method" in message
        assert "endpoints[0].path" in message
        assert "endpoints[0].auth" in message

    def test_pack_may_not_depend_on_itself(self) -> None:
        with pytest.raises(InvalidManifestError, match="depend on itself"):
            pack_service.validate_manifest(_manifest(dependencies=[PACK_ID]))

    def test_dependencies_must_follow_the_pack_id_format(self) -> None:
        with pytest.raises(InvalidManifestError, match="dependencies"):
            pack_service.validate_manifest(_manifest(dependencies=["not-a-pack"]))

    def test_url_scheme_must_be_allowed(self) -> None:
        with pytest.raises(InvalidManifestError, match="schemes"):
            pack_service.validate_manifest(_manifest(url="ftp://example.com/pack.zip"))

    def test_manifest_round_trips_through_the_documented_format(self) -> None:
        manifest = pack_service.validate_manifest(_manifest())
        rendered = pack_service.manifest_to_dict(manifest)
        assert rendered["id"] == PACK_ID
        assert rendered["sizeEstimate"] == 4096
        assert rendered["releaseDate"] == "2026-01-15"
        assert rendered["endpoints"][0] == {
            "method": "GET",
            "path": "/recipes",
            "auth": "none",
        }


class TestLicenceAssessment:
    """Licence identifiers are resolved against the curated SPDX set."""

    def test_allowed_licence_needs_no_review(self) -> None:
        assessment = pack_service.assess_licence("CC-BY-4.0")
        assert assessment.identifier == "CC-BY-4.0"
        assert assessment.category == pack_service.LICENCE_ALLOWED
        assert assessment.requires_review is False
        assert assessment.attribution_required is True

    def test_cc0_does_not_require_attribution(self) -> None:
        assessment = pack_service.assess_licence("CC0-1.0")
        assert assessment.attribution_required is False

    def test_underscore_spelling_is_tolerated(self) -> None:
        assert pack_service.assess_licence("CC_BY_4.0").identifier == "CC-BY-4.0"

    def test_copyleft_licence_is_flagged_for_review(self) -> None:
        assessment = pack_service.assess_licence("GPL-3.0")
        assert assessment.identifier == "GPL-3.0-only"
        assert assessment.category == pack_service.LICENCE_REVIEW_COPYLEFT
        assert assessment.requires_review is True

    def test_non_commercial_licence_is_flagged_for_review(self) -> None:
        assessment = pack_service.assess_licence("CC-BY-NC-4.0")
        assert assessment.category == pack_service.LICENCE_REVIEW_NONCOMMERCIAL
        assert assessment.requires_review is True

    def test_unknown_licence_is_rejected(self) -> None:
        with pytest.raises(InvalidLicenceError, match="Unknown SPDX"):
            pack_service.assess_licence("WTFPL-2.0")

    def test_empty_licence_is_rejected(self) -> None:
        with pytest.raises(InvalidLicenceError, match="must not be empty"):
            pack_service.assess_licence("   ")

    def test_manifest_with_unknown_licence_is_rejected(self) -> None:
        with pytest.raises(InvalidLicenceError):
            pack_service.validate_manifest(_manifest(license="proprietary"))

    def test_review_licence_is_stored_with_its_category(
        self, db_session: Session
    ) -> None:
        pack = _register(db_session, _manifest(license="CC-BY-NC-4.0"))
        assert pack.license == "CC-BY-NC-4.0"
        assert pack.license_category == pack_service.LICENCE_REVIEW_NONCOMMERCIAL
        assert pack.attribution_required is True


# --- State machine -------------------------------------------------------


class TestPackStateMachine:
    """Every lifecycle transition is explicit and validated."""

    def test_illegal_transitions_are_rejected(self) -> None:
        assert pack_service.can_transition(
            pack_service.PackState.DISCOVERED, pack_service.PackState.CONFIRMED
        )
        assert not pack_service.can_transition(
            pack_service.PackState.DISCOVERED, pack_service.PackState.INSTALLED
        )
        assert not pack_service.can_transition(
            pack_service.PackState.REMOVED, pack_service.PackState.CONFIRMED
        )

    def test_every_state_is_reachable_and_known(self) -> None:
        for state in pack_service.PackState.ALL:
            assert state in pack_service.ALLOWED_TRANSITIONS

    def test_registration_starts_in_the_discovered_state(
        self, db_session: Session
    ) -> None:
        pack = _register(db_session)
        assert pack.state == pack_service.PackState.DISCOVERED

    def test_confirm_records_the_confirming_user(self, db_session: Session) -> None:
        user = _make_user(db_session)
        _register(db_session)
        confirmed = pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        assert confirmed.state == pack_service.PackState.CONFIRMED
        assert confirmed.confirmed_by == user.id
        assert confirmed.confirmed_at is not None

    def test_confirm_of_an_unknown_pack_raises(self, db_session: Session) -> None:
        user = _make_user(db_session)
        with pytest.raises(ContentPackNotFoundError):
            pack_service.confirm_pack(
                db_session, "atlas.missing.v1", user_id=user.id or 0
            )

    def test_defer_clears_the_confirmation(self, db_session: Session) -> None:
        user = _make_user(db_session)
        _register(db_session)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        deferred = pack_service.defer_pack(db_session, PACK_ID)
        assert deferred.state == pack_service.PackState.DEFERRED
        assert deferred.confirmed_by is None

    def test_pause_and_resume_round_trip(self, db_session: Session) -> None:
        user = _make_user(db_session)
        _register(db_session)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        paused = pack_service.pause_pack(db_session, PACK_ID)
        assert paused.state == pack_service.PackState.PAUSED
        resumed = pack_service.resume_pack(db_session, PACK_ID)
        assert resumed.state == pack_service.PackState.CONFIRMED

    def test_resume_requires_a_paused_pack(self, db_session: Session) -> None:
        _register(db_session)
        with pytest.raises(InvalidPackTransitionError):
            pack_service.resume_pack(db_session, PACK_ID)

    def test_retry_rearms_a_failed_pack(self, db_session: Session) -> None:
        pack = _register(db_session)
        pack.state = pack_service.PackState.FAILED
        db_session.add(pack)
        db_session.commit()
        retried = pack_service.retry_pack(db_session, PACK_ID)
        assert retried.state == pack_service.PackState.CONFIRMED
        assert retried.last_error is None

    def test_cancel_clears_the_confirmation(self, db_session: Session) -> None:
        user = _make_user(db_session)
        _register(db_session)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        cancelled = pack_service.cancel_pack(db_session, PACK_ID)
        assert cancelled.state == pack_service.PackState.CANCELLED
        assert cancelled.confirmed_by is None

    def test_a_paused_pack_cannot_be_confirmed_again(self, db_session: Session) -> None:
        user = _make_user(db_session)
        _register(db_session)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack_service.pause_pack(db_session, PACK_ID)
        with pytest.raises(InvalidPackTransitionError, match="resumed"):
            pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)


# --- Download orchestration ----------------------------------------------


class TestDownloadOrchestration:
    """The download, verification and installation path."""

    def test_install_requires_a_confirmed_pack(
        self, db_session: Session, orchestrator: pack_service.ContentPackOrchestrator
    ) -> None:
        user = _make_user(db_session)
        pack = _register(db_session)
        with pytest.raises(PackConfirmationRequiredError):
            orchestrator.install(db_session, pack, user_id=user.id or 0)

    def test_install_requires_the_confirmation_of_the_requesting_user(
        self, db_session: Session, orchestrator: pack_service.ContentPackOrchestrator
    ) -> None:
        owner = _make_user(db_session, "owner")
        other = _make_user(db_session, "other")
        pack = _register(db_session)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=owner.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)
        with pytest.raises(PackConfirmationRequiredError, match="requesting user"):
            orchestrator.install(db_session, pack, user_id=other.id or 0)

    def test_install_without_a_source_is_refused(
        self, db_session: Session, install_root: Path
    ) -> None:
        user = _make_user(db_session)
        pack = _register(db_session)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)
        offline = pack_service.ContentPackOrchestrator(install_root=install_root)
        with pytest.raises(PackSourceUnavailableError, match="No content-pack source"):
            offline.install(db_session, pack, user_id=user.id or 0)

    def test_install_from_the_local_source_succeeds(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        pack = _register(db_session, _manifest(archive))
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)

        installed = orchestrator.install(db_session, pack, user_id=user.id or 0)

        assert installed.state == pack_service.PackState.INSTALLED
        assert installed.installed_version == "1.0.0"
        assert installed.size_actual is not None and installed.size_actual > 0
        assert installed.download_size == archive.stat().st_size
        assert installed.actual_hash == pack_service.expected_digest(
            installed.expected_hash
        )
        assert installed.install_path == str(install_root / PACK_ID)
        assert installed.last_error is None

        directory = install_root / PACK_ID
        assert (directory / "manifest.json").is_file()
        assert (directory / "hash.txt").is_file()
        assert (directory / "pack.zip").is_file()
        assert (directory / "data" / "recipes" / "carbonara.json").is_file()

    def test_a_tampered_payload_fails_the_integrity_check(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        manifest = _manifest(archive)
        pack = _register(db_session, manifest)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)

        # The mirror serves a payload that no longer matches the manifest.
        _make_archive(
            source_dir / f"{PACK_ID}.zip",
            {"recipes/carbonara.json": json.dumps({"name": "Tampered"})},
        )

        with caplog.at_level("WARNING"), pytest.raises(IntegrityVerificationError):
            orchestrator.install(db_session, pack, user_id=user.id or 0)

        failed = pack_service.get_pack(db_session, PACK_ID)
        assert failed.state == pack_service.PackState.CORRUPTED
        assert failed.install_path is None
        assert failed.installed_version is None
        assert failed.last_error is not None
        # Nothing is left half-installed.
        assert not (install_root / PACK_ID).exists()

        record = next(
            entry
            for entry in caplog.records
            if "integrity check failed" in entry.getMessage()
        )
        assert PACK_ID in record.getMessage()
        assert "expected_hash=" in record.getMessage()
        assert "actual_hash=" in record.getMessage()

    def test_a_missing_source_fails_without_installing_anything(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        install_root: Path,
    ) -> None:
        user = _make_user(db_session)
        pack = _register(db_session)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)

        with pytest.raises(PackSourceUnavailableError):
            orchestrator.install(db_session, pack, user_id=user.id or 0)

        failed = pack_service.get_pack(db_session, PACK_ID)
        assert failed.state == pack_service.PackState.FAILED
        assert failed.install_path is None
        assert not (install_root / PACK_ID).exists()

    def test_an_unsafe_archive_path_is_refused(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        user = _make_user(db_session)
        archive = source_dir / f"{PACK_ID}.zip"
        archive.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("../escaped.json", "{}")
        digest = "sha256:" + hashlib.sha256(archive.read_bytes()).hexdigest()

        pack = _register(db_session, _manifest(hash=digest))
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)

        with pytest.raises(PackInstallationError, match="unsafe file path"):
            orchestrator.install(db_session, pack, user_id=user.id or 0)

        assert not (install_root / PACK_ID).exists()
        assert not (install_root.parent / "escaped.json").exists()

    def test_a_failed_update_restores_the_previous_installation(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        pack = _register(db_session, _manifest(archive))
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)
        installed = orchestrator.install(db_session, pack, user_id=user.id or 0)
        previous_path = installed.install_path
        previous_version = installed.installed_version
        previous_size = installed.size_actual

        # A newer version is offered and confirmed.
        newer_manifest = _manifest(
            archive,
            version="2.0.0",
            name="Italian Kitchen Deluxe",
        )
        pack_service.register_pack(
            db_session, pack_service.validate_manifest(newer_manifest)
        )
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)

        # The mirror now serves a corrupted payload for the new version.
        _make_archive(
            source_dir / f"{PACK_ID}.zip",
            {"recipes/carbonara.json": json.dumps({"name": "Broken"})},
        )

        with pytest.raises(IntegrityVerificationError):
            orchestrator.install(db_session, pack, user_id=user.id or 0)

        rolled_back = pack_service.get_pack(db_session, PACK_ID)
        assert rolled_back.state == pack_service.PackState.CORRUPTED
        assert rolled_back.install_path == previous_path
        assert rolled_back.installed_version == previous_version
        assert rolled_back.size_actual == previous_size
        # The previous installation is still on disk and still complete.
        directory = install_root / PACK_ID
        assert (directory / "data" / "recipes" / "carbonara.json").is_file()
        assert (directory / "pack.zip").is_file()

    def test_an_installed_pack_stays_usable_when_the_source_disappears(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        pack = _register(db_session, _manifest(archive))
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)
        orchestrator.install(db_session, pack, user_id=user.id or 0)

        # The mirror is gone — the installed pack is untouched.
        archive.unlink()
        verified = orchestrator.verify_installed(
            db_session, pack_service.get_pack(db_session, PACK_ID)
        )
        assert verified.state == pack_service.PackState.INSTALLED
        assert verified.actual_hash == pack_service.expected_digest(
            verified.expected_hash
        )

    def test_local_verification_detects_tampering_on_disk(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        pack = _register(db_session, _manifest(archive))
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)
        installed = orchestrator.install(db_session, pack, user_id=user.id or 0)
        install_path = Path(installed.install_path or "")

        (install_path / "pack.zip").write_bytes(b"tampered")

        with pytest.raises(IntegrityVerificationError):
            orchestrator.verify_installed(
                db_session, pack_service.get_pack(db_session, PACK_ID)
            )

        rolled_back = pack_service.get_pack(db_session, PACK_ID)
        assert rolled_back.state == pack_service.PackState.CORRUPTED
        assert rolled_back.install_path is None
        assert not install_path.exists()

    def test_removing_an_installed_pack_clears_the_files(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        pack = _register(db_session, _manifest(archive))
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)
        orchestrator.install(db_session, pack, user_id=user.id or 0)

        removed = orchestrator.remove(
            db_session, pack_service.get_pack(db_session, PACK_ID)
        )
        assert removed.state == pack_service.PackState.REMOVED
        assert removed.install_path is None
        assert removed.installed_version is None
        assert not (install_root / PACK_ID).exists()

    def test_the_licence_metadata_is_stored_beside_the_packs(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        """ARCHITECTURE.md requires the licence metadata in ``content/licenses/``."""
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(archive))
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack_service.set_attribution(
            db_session, PACK_ID, attribution="© The Atlas Contributors"
        )
        orchestrator.install(
            db_session, pack_service.get_pack(db_session, PACK_ID), user_id=user.id or 0
        )

        licence_file = install_root.parent / "licenses" / f"{PACK_ID}.json"
        assert licence_file.is_file()
        metadata = json.loads(licence_file.read_text(encoding="utf-8"))
        assert metadata["packId"] == PACK_ID
        assert metadata["license"] == "CC-BY-4.0"
        assert metadata["licenseCategory"] == pack_service.LICENCE_ALLOWED
        assert metadata["attributionRequired"] is True
        assert metadata["attribution"] == "© The Atlas Contributors"
        assert metadata["version"] == "1.0.0"

    def test_removing_a_pack_removes_its_licence_metadata(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(archive))
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        orchestrator.install(
            db_session, pack_service.get_pack(db_session, PACK_ID), user_id=user.id or 0
        )
        licence_file = install_root.parent / "licenses" / f"{PACK_ID}.json"
        assert licence_file.is_file()

        orchestrator.remove(db_session, pack_service.get_pack(db_session, PACK_ID))
        assert not licence_file.exists()

    def test_a_failed_install_leaves_no_licence_metadata(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        user = _make_user(db_session)
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        manifest = _manifest(archive)
        pack = _register(db_session, manifest)
        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        pack = pack_service.get_pack(db_session, PACK_ID)

        _make_archive(
            source_dir / f"{PACK_ID}.zip",
            {"recipes/carbonara.json": json.dumps({"name": "Tampered"})},
        )
        with pytest.raises(IntegrityVerificationError):
            orchestrator.install(db_session, pack, user_id=user.id or 0)

        assert not (install_root.parent / "licenses" / f"{PACK_ID}.json").exists()

    def test_verifying_a_pack_that_was_never_installed_is_refused(
        self, db_session: Session, orchestrator: pack_service.ContentPackOrchestrator
    ) -> None:
        pack = _register(db_session)
        with pytest.raises(PackInstallationError, match="not installed"):
            orchestrator.verify_installed(db_session, pack)


class TestPackQueries:
    """Listing and pagination of the pack catalogue."""

    def test_listing_returns_a_page(self, db_session: Session) -> None:
        _register(db_session)
        _register(db_session, _manifest(pack_id="atlas.french.v1"))
        page = pack_service.list_packs(db_session)
        assert page.page == 1
        assert page.per_page == pack_service.DEFAULT_PAGE_SIZE
        assert page.total == 2
        assert {item.pack_id for item in page.items} == {PACK_ID, "atlas.french.v1"}

    def test_listing_can_be_filtered_by_state(self, db_session: Session) -> None:
        _register(db_session)
        _register(db_session, _manifest(pack_id="atlas.french.v1"))
        pack_service.defer_pack(db_session, "atlas.french.v1")
        page = pack_service.list_packs(
            db_session, state=pack_service.PackState.DEFERRED
        )
        assert page.total == 1
        assert page.items[0].pack_id == "atlas.french.v1"

    def test_listing_can_be_filtered_by_cuisine(self, db_session: Session) -> None:
        _register(db_session)
        _register(db_session, _manifest(pack_id="atlas.french.v1", cuisines=["French"]))
        page = pack_service.list_packs(db_session, cuisine="french")
        assert page.total == 1
        assert page.items[0].pack_id == "atlas.french.v1"

    def test_invalid_query_parameters_are_rejected(self, db_session: Session) -> None:
        with pytest.raises(pack_service.InvalidPackError):
            pack_service.list_packs(db_session, page=0)
        with pytest.raises(pack_service.InvalidPackError):
            pack_service.list_packs(db_session, per_page=0)
        with pytest.raises(pack_service.InvalidPackError):
            pack_service.list_packs(db_session, sort="nope")
        with pytest.raises(pack_service.InvalidPackError):
            pack_service.list_packs(db_session, order="sideways")

    def test_registering_the_same_pack_refreshes_the_manifest(
        self, db_session: Session
    ) -> None:
        _register(db_session)
        refreshed = _register(db_session, _manifest(name="Italian Kitchen v2"))
        assert refreshed.name == "Italian Kitchen v2"
        assert pack_service.list_packs(db_session).total == 1

    def test_attribution_can_be_recorded(self, db_session: Session) -> None:
        _register(db_session)
        pack = pack_service.set_attribution(
            db_session, PACK_ID, attribution="© The Atlas Contributors"
        )
        assert pack.attribution == "© The Atlas Contributors"


# --- API -----------------------------------------------------------------


class TestContentPackApi:
    """The versioned HTTP surface for content packs."""

    def test_registration_requires_authentication(self, client: TestClient) -> None:
        response = client.post("/api/v1/content-packs", json=_manifest())
        assert response.status_code == 401

    def test_registration_requires_the_admin_role(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/content-packs", json=_manifest(), headers=auth_headers
        )
        assert response.status_code == 403

    def test_an_admin_can_register_a_manifest(
        self, client: TestClient, admin_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/content-packs", json=_manifest(), headers=admin_headers
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["pack_id"] == PACK_ID
        assert body["state"] == pack_service.PackState.DISCOVERED
        assert body["license"] == "CC-BY-4.0"
        assert body["license_category"] == pack_service.LICENCE_ALLOWED

    def test_an_invalid_manifest_is_rejected_with_the_error_envelope(
        self, client: TestClient, admin_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/content-packs",
            json=_manifest(version="not-semver"),
            headers=admin_headers,
        )
        _assert_error_envelope(response, 400, "ERR_INVALID_MANIFEST")

    def test_an_unknown_licence_is_rejected(
        self, client: TestClient, admin_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/content-packs",
            json=_manifest(license="proprietary"),
            headers=admin_headers,
        )
        _assert_error_envelope(response, 400, "ERR_INVALID_LICENSE")

    def test_listing_requires_authentication(self, client: TestClient) -> None:
        response = client.get("/api/v1/content-packs")
        assert response.status_code == 401

    def test_listing_returns_the_pagination_envelope(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        response = client.get("/api/v1/content-packs", headers=auth_headers)
        assert response.status_code == 200, response.text
        body = response.json()
        assert set(body) == {"page", "per_page", "total", "items"}
        assert body["total"] == 1
        assert body["items"][0]["pack_id"] == PACK_ID

    def test_field_selection_limits_the_response(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        response = client.get(
            "/api/v1/content-packs",
            params={"fields": "pack_id,state"},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        item = response.json()["items"][0]
        assert set(item) == {"pack_id", "state"}

    def test_an_unknown_field_is_rejected(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.get(
            "/api/v1/content-packs",
            params={"fields": "pack_id,nope"},
            headers=auth_headers,
        )
        _assert_error_envelope(response, 400, "ERR_INVALID_FIELD_SELECTION")

    def test_an_unknown_pack_returns_not_found(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.get(
            "/api/v1/content-packs/atlas.missing.v1", headers=auth_headers
        )
        _assert_error_envelope(response, 404, "ERR_CONTENT_PACK_NOT_FOUND")

    def test_install_without_confirmation_is_refused(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
        api_orchestrator: pack_service.ContentPackOrchestrator,
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        response = client.post(
            "/api/v1/content-packs/atlas.italian.v1/install", headers=auth_headers
        )
        _assert_error_envelope(response, 409, "ERR_PACK_CONFIRMATION_REQUIRED")

    def test_the_confirmation_gate_must_be_passed_before_installing(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
        api_orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        client.post(
            "/api/v1/content-packs", json=_manifest(archive), headers=admin_headers
        )

        confirmed = client.post(
            "/api/v1/content-packs/atlas.italian.v1/confirm", headers=auth_headers
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["state"] == pack_service.PackState.CONFIRMED

        installed = client.post(
            "/api/v1/content-packs/atlas.italian.v1/install", headers=auth_headers
        )
        assert installed.status_code == 200, installed.text
        body = installed.json()
        assert body["state"] == pack_service.PackState.INSTALLED
        assert body["installed_version"] == "1.0.0"
        assert body["size_actual"] > 0
        assert (install_root / PACK_ID / "pack.zip").is_file()

    def test_a_tampered_download_is_reported_as_an_integrity_failure(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
        api_orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        client.post(
            "/api/v1/content-packs", json=_manifest(archive), headers=admin_headers
        )
        client.post(
            "/api/v1/content-packs/atlas.italian.v1/confirm", headers=auth_headers
        )
        _make_archive(
            source_dir / f"{PACK_ID}.zip",
            {"recipes/carbonara.json": json.dumps({"name": "Tampered"})},
        )

        response = client.post(
            "/api/v1/content-packs/atlas.italian.v1/install", headers=auth_headers
        )
        _assert_error_envelope(response, 409, "ERR_PACK_INTEGRITY")
        assert not (install_root / PACK_ID).exists()

    def test_the_lifecycle_endpoints_are_reachable(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        base = "/api/v1/content-packs/atlas.italian.v1"

        assert client.post(f"{base}/defer", headers=auth_headers).json()["state"] == (
            pack_service.PackState.DEFERRED
        )
        assert client.post(f"{base}/confirm", headers=auth_headers).json()["state"] == (
            pack_service.PackState.CONFIRMED
        )
        assert client.post(f"{base}/pause", headers=auth_headers).json()["state"] == (
            pack_service.PackState.PAUSED
        )
        assert client.post(f"{base}/resume", headers=auth_headers).json()["state"] == (
            pack_service.PackState.CONFIRMED
        )
        assert client.post(f"{base}/cancel", headers=auth_headers).json()["state"] == (
            pack_service.PackState.CANCELLED
        )
        assert client.post(f"{base}/retry", headers=auth_headers).json()["state"] == (
            pack_service.PackState.CONFIRMED
        )

    def test_attribution_requires_the_admin_role(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        base = "/api/v1/content-packs/atlas.italian.v1"

        refused = client.put(
            f"{base}/attribution",
            json={"attribution": "© Atlas"},
            headers=auth_headers,
        )
        assert refused.status_code == 403

        accepted = client.put(
            f"{base}/attribution",
            json={"attribution": "© Atlas"},
            headers=admin_headers,
        )
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["attribution"] == "© Atlas"

    def test_the_licence_policy_endpoint_is_v2_only(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        v2 = client.get("/api/v2/content-packs/license-policy", headers=auth_headers)
        assert v2.status_code == 200, v2.text
        body = v2.json()
        assert body["total"] == len(pack_service.SPDX_KNOWN)
        identifiers = {entry["identifier"] for entry in body["licenses"]}
        assert "CC-BY-4.0" in identifiers
        assert "GPL-3.0-only" in identifiers

        v1 = client.get("/api/v1/content-packs/license-policy", headers=auth_headers)
        assert v1.status_code == 404

    def test_both_versions_expose_the_same_core_surface(
        self, client: TestClient
    ) -> None:
        paths = client.get("/openapi.json").json()["paths"]
        for path in (
            "/api/v1/content-packs",
            "/api/v1/content-packs/{pack_id}",
            "/api/v1/content-packs/{pack_id}/confirm",
            "/api/v1/content-packs/{pack_id}/install",
            "/api/v2/content-packs",
            "/api/v2/content-packs/{pack_id}/confirm",
            "/api/v2/content-packs/{pack_id}/install",
        ):
            assert path in paths, path
