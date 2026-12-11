"""Tests for content-pack update detection and start-up verification (T108).

The suite is split in five parts:

* **Version comparison tests** prove that versions are ordered by SemVer
  precedence rather than lexicographically, so ``1.10.0`` is correctly newer
  than ``1.9.0``.
* **Update-detection tests** prove which installed packs are out of date.
* **Update-plan tests** prove that the plan is dependency-aware and that a
  missing dependency is surfaced instead of being downloaded implicitly.
* **Start-up verification tests** prove that the local integrity sweep is
  offline, idempotent and routes a tampered pack through the existing
  rollback path.
* **Cuisine-preference and API tests** prove that a cuisine can be enabled or
  disabled persistently and that the read-only status surface works.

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
    InvalidVersionError,
)

# --- Helpers -------------------------------------------------------------

#: Identifier of the pack used throughout the suite.
PACK_ID = "atlas.italian.v1"

#: Identifier of the pack used as a dependency.
DEPENDENCY_ID = "atlas.mediterranean.v1"

#: Identifier of a dependency that is never registered.
MISSING_DEPENDENCY_ID = "atlas.spanish.v1"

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


def _make_user(session: Session, username: str = "updater") -> User:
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


def _install(
    session: Session,
    orchestrator: pack_service.ContentPackOrchestrator,
    source_dir: Path,
    *,
    pack_id: str = PACK_ID,
    version: str = "1.0.0",
    manifest_overrides: dict[str, Any] | None = None,
    user: User | None = None,
) -> pack_service.ContentPack:
    """Register, confirm and install a pack; return the installed record."""
    account = user if user is not None else _make_user(session)
    archive = _make_archive(source_dir / f"{pack_id}.zip")
    overrides: dict[str, Any] = {"version": version}
    overrides.update(manifest_overrides or {})
    pack = _register(session, _manifest(archive, pack_id=pack_id, **overrides))
    pack_service.confirm_pack(session, pack_id, user_id=account.id or 0)
    pack = pack_service.get_pack(session, pack_id)
    return orchestrator.install(session, pack, user_id=account.id or 0)


# --- Version comparison ---------------------------------------------------


class TestVersionComparison:
    """Versions are ordered by SemVer precedence, not lexicographically."""

    @pytest.mark.parametrize(
        ("newer", "older"),
        [
            ("1.10.0", "1.9.0"),
            ("2.0.0", "1.99.99"),
            ("1.0.10", "1.0.9"),
            ("1.0.0", "1.0.0-rc.1"),
            ("1.0.0-rc.2", "1.0.0-rc.1"),
            ("1.0.0-beta", "1.0.0-alpha"),
            ("1.0.0-alpha.beta", "1.0.0-alpha.1"),
            ("1.0.0-beta.2", "1.0.0-beta"),
            ("1.0.0-beta.11", "1.0.0-beta.2"),
        ],
    )
    def test_precedence_follows_the_semver_rules(self, newer: str, older: str) -> None:
        assert pack_service.compare_versions(newer, older) == 1
        assert pack_service.compare_versions(older, newer) == -1

    def test_equal_versions_compare_equal(self) -> None:
        assert pack_service.compare_versions("1.2.3", "1.2.3") == 0

    def test_build_metadata_is_ignored(self) -> None:
        assert pack_service.compare_versions("1.2.3+build.1", "1.2.3+build.2") == 0
        assert pack_service.compare_versions("1.2.3+a", "1.2.3") == 0

    def test_numeric_prerelease_identifiers_compare_numerically(self) -> None:
        assert pack_service.compare_versions("1.0.0-2", "1.0.0-10") == -1

    def test_an_invalid_version_is_rejected(self) -> None:
        with pytest.raises(InvalidVersionError):
            pack_service.compare_versions("1.0", "1.0.0")
        with pytest.raises(InvalidVersionError):
            pack_service.parse_version("not-a-version")

    def test_a_malformed_candidate_is_never_newer(self) -> None:
        assert pack_service.is_newer_version("nonsense", "1.0.0") is False
        assert pack_service.is_newer_version("1.0.0", "nonsense") is False

    def test_the_parsed_version_exposes_its_parts(self) -> None:
        parsed = pack_service.parse_version("1.2.3-rc.1+build.7")
        assert (parsed.major, parsed.minor, parsed.patch) == (1, 2, 3)
        assert parsed.prerelease == ("rc", "1")
        assert parsed.build == ("build", "7")


# --- Update detection -----------------------------------------------------


class TestUpdateDetection:
    """Only installed packs with a newer version on offer are candidates."""

    def test_a_newer_version_is_detected(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.9.0")

        newer = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(newer, version="1.10.0"))

        candidates = pack_service.detect_update_candidates(db_session)
        assert len(candidates) == 1
        candidate = candidates[0]
        assert candidate.pack_id == PACK_ID
        assert candidate.current_version == "1.9.0"
        assert candidate.target_version == "1.10.0"

    def test_a_pack_that_is_not_installed_is_not_an_update_candidate(
        self, db_session: Session
    ) -> None:
        _register(db_session, _manifest(version="2.0.0"))
        assert pack_service.detect_update_candidates(db_session) == ()

    def test_the_same_version_is_not_an_update_candidate(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.0.0")
        assert pack_service.detect_update_candidates(db_session) == ()

    def test_an_older_offered_version_is_not_an_update_candidate(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="2.0.0")
        older = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(older, version="1.0.0"))
        assert pack_service.detect_update_candidates(db_session) == ()

    def test_detection_is_read_only(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.0.0")
        before = pack_service.get_pack(db_session, PACK_ID)
        newer = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(newer, version="2.0.0"))
        after_registration = pack_service.get_pack(db_session, PACK_ID)

        pack_service.detect_update_candidates(db_session)

        unchanged = pack_service.get_pack(db_session, PACK_ID)
        assert unchanged.state == after_registration.state
        assert unchanged.installed_version == before.installed_version
        assert unchanged.confirmed_at == after_registration.confirmed_at

    def test_the_candidates_can_be_restricted_to_selected_packs(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        user = _make_user(db_session)
        _install(
            db_session,
            orchestrator,
            source_dir,
            pack_id=PACK_ID,
            version="1.0.0",
            user=user,
        )
        _install(
            db_session,
            orchestrator,
            source_dir,
            pack_id=DEPENDENCY_ID,
            version="1.0.0",
            user=user,
        )
        _register(db_session, _manifest(version="2.0.0", pack_id=PACK_ID))
        _register(db_session, _manifest(version="2.0.0", pack_id=DEPENDENCY_ID))

        selected = pack_service.detect_update_candidates(db_session, pack_ids=[PACK_ID])
        assert [item.pack_id for item in selected] == [PACK_ID]

    def test_the_status_surface_reports_installed_and_out_of_date(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.0.0")
        newer = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(newer, version="1.10.0"))

        status = pack_service.pack_status(db_session)
        assert status.total == 1
        assert status.installed == 1
        assert status.out_of_date == 1
        assert status.installed_packs[0].installed_version == "1.0.0"
        assert status.installed_packs[0].offered_version == "1.10.0"
        assert status.update_candidates[0].target_version == "1.10.0"

    def test_an_update_re_enters_the_confirmation_gate(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        user = _make_user(db_session)
        _install(db_session, orchestrator, source_dir, version="1.0.0", user=user)
        newer = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(newer, version="2.0.0"))

        # The installed pack stays installed and usable until the user
        # confirms the update.
        pack = pack_service.get_pack(db_session, PACK_ID)
        assert pack.state == pack_service.PackState.INSTALLED
        assert pack.installed_version == "1.0.0"

        pack_service.confirm_pack(db_session, PACK_ID, user_id=user.id or 0)
        confirmed = pack_service.get_pack(db_session, PACK_ID)
        assert confirmed.state == pack_service.PackState.CONFIRMED

        updated = orchestrator.install(db_session, confirmed, user_id=user.id or 0)
        assert updated.state == pack_service.PackState.INSTALLED
        assert updated.installed_version == "2.0.0"

    def test_an_update_without_a_confirmation_is_refused(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        user = _make_user(db_session)
        _install(db_session, orchestrator, source_dir, version="1.0.0", user=user)
        newer = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(newer, version="2.0.0"))

        pack = pack_service.get_pack(db_session, PACK_ID)
        assert pack.state == pack_service.PackState.INSTALLED

        with pytest.raises(pack_service.PackConfirmationRequiredError):
            orchestrator.install(db_session, pack, user_id=user.id or 0)


# --- Update plan ----------------------------------------------------------


class TestUpdatePlan:
    """The plan lists the dependencies first and never downloads them."""

    def test_a_pack_without_dependencies_has_a_single_step(
        self, db_session: Session
    ) -> None:
        _register(db_session, _manifest(version="2.0.0"))
        plan = pack_service.build_update_plan(db_session, PACK_ID)
        assert plan.pack_id == PACK_ID
        assert plan.current_version is None
        assert plan.target_version == "2.0.0"
        assert len(plan.steps) == 1
        assert plan.steps[0].action == pack_service.ACTION_INSTALL
        assert plan.missing_dependencies == ()
        assert plan.blocked is False

    def test_an_installed_pack_that_is_up_to_date_is_current(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.0.0")
        plan = pack_service.build_update_plan(db_session, PACK_ID)
        assert plan.steps[-1].action == pack_service.ACTION_CURRENT
        assert plan.steps[-1].satisfied is True
        assert plan.blocked is False

    def test_the_plan_reports_the_available_update(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.0.0")
        newer = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(newer, version="2.0.0"))

        plan = pack_service.build_update_plan(db_session, PACK_ID)
        assert plan.current_version == "1.0.0"
        assert plan.target_version == "2.0.0"
        assert plan.steps[-1].action == pack_service.ACTION_UPDATE
        assert plan.steps[-1].satisfied is False
        assert plan.blocked is False

    def test_a_missing_dependency_is_surfaced_and_blocks_the_plan(
        self, db_session: Session
    ) -> None:
        _register(
            db_session,
            _manifest(version="2.0.0", dependencies=[MISSING_DEPENDENCY_ID]),
        )
        plan = pack_service.build_update_plan(db_session, PACK_ID)
        assert plan.missing_dependencies == (MISSING_DEPENDENCY_ID,)
        assert plan.blocked is True
        assert plan.blocking_reason is not None
        assert MISSING_DEPENDENCY_ID in plan.blocking_reason
        assert plan.steps[0].pack_id == MISSING_DEPENDENCY_ID
        assert plan.steps[0].action == pack_service.ACTION_UNAVAILABLE

    def test_an_uninstalled_dependency_is_surfaced_and_blocks_the_plan(
        self, db_session: Session
    ) -> None:
        _register(db_session, _manifest(version="2.0.0", pack_id=DEPENDENCY_ID))
        _register(
            db_session,
            _manifest(version="2.0.0", dependencies=[DEPENDENCY_ID]),
        )
        plan = pack_service.build_update_plan(db_session, PACK_ID)
        assert plan.missing_dependencies == (DEPENDENCY_ID,)
        assert plan.blocked is True
        assert plan.steps[0].action == pack_service.ACTION_INSTALL

    def test_the_plan_is_dependency_ordered(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        user = _make_user(db_session)
        _install(
            db_session,
            orchestrator,
            source_dir,
            pack_id=DEPENDENCY_ID,
            version="1.0.0",
            user=user,
        )
        _register(db_session, _manifest(version="2.0.0", pack_id=DEPENDENCY_ID))
        _register(
            db_session,
            _manifest(version="2.0.0", dependencies=[DEPENDENCY_ID]),
        )

        plan = pack_service.build_update_plan(db_session, PACK_ID)
        assert [step.pack_id for step in plan.steps] == [DEPENDENCY_ID, PACK_ID]
        assert plan.steps[0].action == pack_service.ACTION_UPDATE
        assert plan.steps[1].action == pack_service.ACTION_INSTALL

    def test_a_satisfied_dependency_does_not_block_the_plan(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        user = _make_user(db_session)
        _install(
            db_session,
            orchestrator,
            source_dir,
            pack_id=DEPENDENCY_ID,
            version="1.0.0",
            user=user,
        )
        _register(
            db_session,
            _manifest(version="2.0.0", dependencies=[DEPENDENCY_ID]),
        )

        plan = pack_service.build_update_plan(db_session, PACK_ID)
        assert plan.steps[0].action == pack_service.ACTION_CURRENT
        assert plan.steps[0].satisfied is True
        assert plan.missing_dependencies == ()
        assert plan.blocked is False

    def test_a_dependency_cycle_is_reported(self, db_session: Session) -> None:
        _register(
            db_session,
            _manifest(version="2.0.0", pack_id=PACK_ID, dependencies=[DEPENDENCY_ID]),
        )
        _register(
            db_session,
            _manifest(version="2.0.0", pack_id=DEPENDENCY_ID, dependencies=[PACK_ID]),
        )
        plan = pack_service.build_update_plan(db_session, PACK_ID)
        assert plan.blocked is True
        assert plan.blocking_reason is not None
        assert "cycle" in plan.blocking_reason

    def test_an_unknown_pack_has_no_plan(self, db_session: Session) -> None:
        with pytest.raises(ContentPackNotFoundError):
            pack_service.build_update_plan(db_session, "atlas.missing.v1")


# --- Start-up verification ------------------------------------------------


class TestStartupVerification:
    """The local integrity sweep is offline, idempotent and non-fatal."""

    def test_a_sound_pack_passes_the_sweep(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.0.0")

        report = orchestrator.verify_installed_packs(db_session)
        assert report.verified == 1
        assert report.failed == 0
        assert len(report.results) == 1
        result = report.results[0]
        assert result.pack_id == PACK_ID
        assert result.status == pack_service.VERIFICATION_VERIFIED
        assert result.expected_hash == result.actual_hash
        assert result.error is None

    def test_the_sweep_does_not_need_a_source(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        install_root: Path,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.0.0")
        offline = pack_service.ContentPackOrchestrator(install_root=install_root)
        assert offline.source is None

        report = offline.verify_installed_packs(db_session)
        assert report.verified == 1
        assert report.failed == 0

    def test_a_tampered_pack_is_rolled_back(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        installed = _install(db_session, orchestrator, source_dir, version="1.0.0")
        archive = Path(installed.install_path or "") / "pack.zip"
        archive.write_bytes(b"tampered")

        report = orchestrator.verify_installed_packs(db_session)
        assert report.verified == 0
        assert report.failed == 1
        result = report.results[0]
        assert result.pack_id == PACK_ID
        assert result.status == pack_service.VERIFICATION_FAILED
        assert result.expected_hash != result.actual_hash
        assert result.error is not None

        rolled_back = pack_service.get_pack(db_session, PACK_ID)
        assert rolled_back.state == pack_service.PackState.CORRUPTED
        assert rolled_back.install_path is None
        assert rolled_back.installed_version is None
        assert not (install_root / PACK_ID).exists()

    def test_a_missing_pack_is_rolled_back(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        install_root: Path,
    ) -> None:
        installed = _install(db_session, orchestrator, source_dir, version="1.0.0")
        (Path(installed.install_path or "") / "pack.zip").unlink()

        report = orchestrator.verify_installed_packs(db_session)
        assert report.failed == 1
        assert report.results[0].status == pack_service.VERIFICATION_FAILED
        assert not (install_root / PACK_ID).exists()

    def test_the_sweep_is_idempotent(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        installed = _install(db_session, orchestrator, source_dir, version="1.0.0")
        archive = Path(installed.install_path or "") / "pack.zip"
        archive.write_bytes(b"tampered")

        first = orchestrator.verify_installed_packs(db_session)
        second = orchestrator.verify_installed_packs(db_session)

        assert first.failed == 1
        # The pack was rolled back, so the second sweep no longer sees it.
        assert second.failed == 0
        assert second.verified == 0
        assert second.results == ()

    def test_the_sweep_logs_the_audit_details(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        installed = _install(db_session, orchestrator, source_dir, version="1.0.0")
        archive = Path(installed.install_path or "") / "pack.zip"
        archive.write_bytes(b"tampered")

        with caplog.at_level("WARNING"):
            orchestrator.verify_installed_packs(db_session)

        record = next(
            entry
            for entry in caplog.records
            if "startup verification failed" in entry.getMessage()
        )
        message = record.getMessage()
        assert PACK_ID in message
        assert "expected_hash=" in message
        assert "actual_hash=" in message
        assert "timestamp=" in message

    def test_a_registered_newer_manifest_does_not_break_the_installed_pack(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        _install(db_session, orchestrator, source_dir, version="1.0.0")
        newer = _make_archive(source_dir / f"{PACK_ID}.zip")
        _register(db_session, _manifest(newer, version="2.0.0"))

        # The offered digest changed, but the installed archive is unchanged:
        # the sweep must still accept it.
        report = orchestrator.verify_installed_packs(db_session)
        assert report.verified == 1
        assert report.failed == 0

    def test_one_broken_pack_does_not_hide_the_others(
        self,
        db_session: Session,
        orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        user = _make_user(db_session)
        broken = _install(
            db_session,
            orchestrator,
            source_dir,
            pack_id=PACK_ID,
            version="1.0.0",
            user=user,
        )
        _install(
            db_session,
            orchestrator,
            source_dir,
            pack_id=DEPENDENCY_ID,
            version="1.0.0",
            user=user,
        )
        (Path(broken.install_path or "") / "pack.zip").write_bytes(b"tampered")

        report = orchestrator.verify_installed_packs(db_session)
        assert report.verified == 1
        assert report.failed == 1
        assert {item.pack_id for item in report.results} == {
            PACK_ID,
            DEPENDENCY_ID,
        }


# --- Cuisine preferences --------------------------------------------------


class TestCuisinePreferences:
    """A cuisine can be enabled or disabled and the choice is persisted."""

    def test_a_cuisine_is_enabled_until_the_user_disables_it(
        self, db_session: Session
    ) -> None:
        assert pack_service.is_cuisine_enabled(db_session, "italian") is True

    def test_disabling_a_cuisine_persists(self, db_session: Session) -> None:
        state = pack_service.set_cuisine_enabled(db_session, "Italian", enabled=False)
        assert state.cuisine == "italian"
        assert state.enabled is False
        assert pack_service.is_cuisine_enabled(db_session, "italian") is False

    def test_the_cuisine_name_is_normalised(self, db_session: Session) -> None:
        pack_service.set_cuisine_enabled(db_session, "  Italian  ", enabled=False)
        assert pack_service.is_cuisine_enabled(db_session, "ITALIAN") is False
        assert pack_service.is_cuisine_enabled(db_session, "italian") is False

    def test_an_empty_cuisine_is_rejected(self, db_session: Session) -> None:
        with pytest.raises(pack_service.InvalidPackError):
            pack_service.set_cuisine_enabled(db_session, "   ", enabled=False)

    def test_the_cuisine_listing_reports_the_pack_count(
        self, db_session: Session
    ) -> None:
        _register(db_session)
        _register(db_session, _manifest(pack_id=DEPENDENCY_ID))
        states = pack_service.list_cuisines(db_session)
        assert len(states) == 1
        assert states[0].cuisine == "italian"
        assert states[0].pack_count == 2
        assert states[0].enabled is True

    def test_a_disabled_cuisine_disables_its_packs(self, db_session: Session) -> None:
        _register(db_session)
        assert pack_service.get_pack(db_session, PACK_ID).enabled is True

        pack_service.set_cuisine_enabled(db_session, "italian", enabled=False)
        assert pack_service.get_pack(db_session, PACK_ID).enabled is False

    def test_a_pack_with_one_enabled_cuisine_stays_enabled(
        self, db_session: Session
    ) -> None:
        _register(db_session, _manifest(cuisines=["Italian", "French"]))
        pack_service.set_cuisine_enabled(db_session, "italian", enabled=False)
        assert pack_service.get_pack(db_session, PACK_ID).enabled is True

    def test_a_pack_registered_after_the_choice_honours_it(
        self, db_session: Session
    ) -> None:
        pack_service.set_cuisine_enabled(db_session, "italian", enabled=False)
        _register(db_session)
        assert pack_service.get_pack(db_session, PACK_ID).enabled is False

    def test_the_listing_honours_the_preference(self, db_session: Session) -> None:
        _register(db_session)
        pack_service.set_cuisine_enabled(db_session, "italian", enabled=False)

        page = pack_service.list_packs(db_session)
        assert page.total == 1

        enabled_page = pack_service.list_packs(db_session, enabled_only=True)
        assert enabled_page.total == 0


# --- API surface ----------------------------------------------------------


class TestUpdateApi:
    """The HTTP surface exposes the read-only status and the new endpoints."""

    def test_the_status_endpoint_requires_authentication(
        self, client: TestClient
    ) -> None:
        assert client.get("/api/v1/content-packs/status").status_code == 401

    def test_the_status_endpoint_reports_the_catalogue(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        response = client.get("/api/v1/content-packs/status", headers=auth_headers)
        assert response.status_code == 200, response.text
        body = response.json()
        assert set(body) == {
            "total",
            "installed",
            "out_of_date",
            "installed_packs",
            "update_candidates",
        }
        assert body["total"] == 1
        assert body["installed"] == 0
        assert body["out_of_date"] == 0

    def test_the_status_endpoint_is_not_shadowed_by_the_pack_route(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.get("/api/v1/content-packs/status", headers=auth_headers)
        assert response.status_code == 200, response.text
        assert "installed_packs" in response.json()

    def test_the_update_plan_endpoint_returns_the_plan(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post(
            "/api/v1/content-packs",
            json=_manifest(version="2.0.0", dependencies=[MISSING_DEPENDENCY_ID]),
            headers=admin_headers,
        )
        response = client.get(
            f"/api/v1/content-packs/{PACK_ID}/update-plan", headers=auth_headers
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["pack_id"] == PACK_ID
        assert body["target_version"] == "2.0.0"
        assert body["missing_dependencies"] == [MISSING_DEPENDENCY_ID]
        assert body["blocked"] is True
        assert body["steps"][0]["action"] == pack_service.ACTION_UNAVAILABLE

    def test_the_update_plan_of_an_unknown_pack_is_not_found(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.get(
            "/api/v1/content-packs/atlas.missing.v1/update-plan", headers=auth_headers
        )
        assert response.status_code == 404, response.text
        body = response.json()
        assert body["error"]["code"] == "ERR_CONTENT_PACK_NOT_FOUND"

    def test_the_cuisine_listing_is_exposed(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        response = client.get("/api/v1/content-packs/cuisines", headers=auth_headers)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["total"] == 1
        assert body["cuisines"][0]["cuisine"] == "italian"
        assert body["cuisines"][0]["enabled"] is True
        assert body["cuisines"][0]["pack_count"] == 1

    def test_a_cuisine_can_be_disabled_over_http(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        response = client.put(
            "/api/v1/content-packs/cuisines/Italian",
            json={"enabled": False},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["cuisine"] == "italian"
        assert body["enabled"] is False

        listing = client.get("/api/v1/content-packs/cuisines", headers=auth_headers)
        assert listing.json()["cuisines"][0]["enabled"] is False

    def test_the_listing_honours_the_disabled_cuisine(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
    ) -> None:
        client.post("/api/v1/content-packs", json=_manifest(), headers=admin_headers)
        client.put(
            "/api/v1/content-packs/cuisines/italian",
            json={"enabled": False},
            headers=auth_headers,
        )
        response = client.get(
            "/api/v1/content-packs",
            params={"enabled_only": "true"},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json()["total"] == 0

    def test_the_startup_verification_endpoint_reports_the_sweep(
        self,
        client: TestClient,
        admin_headers: dict[str, str],
        auth_headers: dict[str, str],
        api_orchestrator: pack_service.ContentPackOrchestrator,
        source_dir: Path,
    ) -> None:
        archive = _make_archive(source_dir / f"{PACK_ID}.zip")
        client.post(
            "/api/v1/content-packs",
            json=_manifest(archive),
            headers=admin_headers,
        )
        client.post(f"/api/v1/content-packs/{PACK_ID}/confirm", headers=auth_headers)
        installed = client.post(
            f"/api/v1/content-packs/{PACK_ID}/install", headers=auth_headers
        )
        assert installed.status_code == 200, installed.text

        response = client.post(
            "/api/v1/content-packs/startup-verification", headers=auth_headers
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["verified"] == 1
        assert body["failed"] == 0
        assert body["results"][0]["pack_id"] == PACK_ID
        assert body["results"][0]["status"] == pack_service.VERIFICATION_VERIFIED

    def test_both_versions_expose_the_new_surface(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        for version in ("v1", "v2"):
            response = client.get(
                f"/api/{version}/content-packs/status", headers=auth_headers
            )
            assert response.status_code == 200, response.text
            response = client.get(
                f"/api/{version}/content-packs/cuisines", headers=auth_headers
            )
            assert response.status_code == 200, response.text
