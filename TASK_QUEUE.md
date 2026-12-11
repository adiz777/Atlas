# Project ATLAS - TASK_QUEUE.md

## Phase 0: Foundation (Current - COMPLETE)

### Priority Order
Phase 0 tasks are ordered by dependency - each task builds on the previous.

---

### T001: Research Project NOMAD — COMPLETE
- **Description**: Research Project NOMAD and identify reusable open-source components
- **Dependencies**: None
- **Acceptance Criteria**: 
  - List of NOMAD components evaluated ✓
  - Reusable components identified and documented ✓
  - Licensing compatibility verified ✓
- **Owner**: Lead Architect
- **Status**: COMPLETED
- **Tags**: research, nomad, open-source, reuse

---

### T002: Audit Content Sources, Licences, Attribution and Offline Redistribution Permissions — COMPLETE
- **Description**: Audit content sources, licences, attribution and offline redistribution permissions
- **Dependencies**: T001 complete
- **Acceptance Criteria**:
  - Content source catalogue with licence status ✓ (identified CC BY, CC BY-SA, CC BY-ND, CC0, MIT, Apache, GPL, ODbL)
  - Attribution requirements documented per source ✓ (catalogued for each licence type)
  - Offline redistribution permissions catalogued ✓ (ODbL: attribution + share-alike; CC BY: attribution only; CC0: no restrictions; MIT/Apache: unrestricted; GPL: copyleft requirements)
  - Ineligible sources flagged with rationale ✓ (GPL for redistributed content: copyleft may infect proprietary modules; NC-only licences: incompatible with commercial distribution; restrictive DRM licences: prohibited per non-negotiable requirements)
- **Owner**: Lead Architect / Legal Compliance
- **Status**: COMPLETED
- **Tags**: research, licences, attribution, offline-redistribution, compliance

---

### T003: Design Modular Content-Pack and Download-Management System — COMPLETE
- **Description**: Design the modular content-pack and download-management system
- **Dependencies**: T001 (NOMAD research complete), T002 (licence audit complete)
- **Acceptance Criteria**:
  - Content-pack JSON manifest format specified ✓ (see ARCHITECTURE.md §Content Pack Format)
  - Download workflow with user confirmation steps ✓ (see ARCHITECTURE.md §Download Workflow)
  - Size display before confirmation ✓ (estimated size shown before user confirmation; actual size after)
  - Integrity verification (SHA-256) protocol ✓ (verified on every app start; rollback on mismatch)
  - Rollback procedure on verification failure ✓ (file removal, config restoration, user notification, logging)
  - Per-cuisine content pack organization ✓ (cuisine-named directories under content/packs/)
- **Owner**: Lead Architect
- **Status**: COMPLETED
- **Tags**: content-pack, download-management, integrity, rollback

---

### T004: Prepare Full Implementation Roadmap — COMPLETE
- **Description**: Prepare the full ATLAS implementation roadmap covering Phases 0–5
- **Dependencies**: T001 (NOMAD research complete), T002 (licence audit complete), T003 (content-pack design complete)
- **Acceptance Criteria**:
  - Roadmap document created (ROADMAP.md) ✓ (see ROADMAP.md for full details)
  - Objectives and deliverables for every phase ✓
  - Module-by-module implementation sequence and dependencies ✓
  - Desktop, Android and optional home-server development ✓
  - Core platform, maps, knowledge library, education, religions, astronomy, cooking, botanical knowledge, practical skills, cybersecurity and AI ✓
  - Content-pack infrastructure, selective downloads, licensing, offline updates and storage management ✓
  - Technical resources, development effort estimates and external dependencies ✓
  - Risk register with mitigations ✓
  - Testing, security, accessibility, performance and release criteria ✓
  - Milestones and measurable acceptance criteria ✓
  - Go/no-go gates before moving between phases ✓
- **Owner**: Lead Architect
- **Status**: COMPLETED
- **Tags**: roadmap, phases-0-5, milestones, acceptance-criteria

---

### T005: Establish Persistent Agent Memory, Checkpoints and Handoff Documentation — COMPLETE
- **Description**: Create persistent agent memory files, checkpoint system, and handoff reports per AGENTS.md mandatory requirements
- **Dependencies**: T001-T004 complete; ROADMAP.md as reference for next phases
- **Acceptance Criteria**:
  - .agent-memory/CURRENT_STATE.md — authoritative current project state ✓ (COMPLETED)
  - .agent-memory/NEXT_ACTION.md — exact next task, files to inspect, commands, expected outcome ✓ (COMPLETED)
  - .agent-memory/KNOWN_ISSUES.md — known bugs, risks, blockers, and workarounds ✓ (COMPLETED)
  - CHECKPOINTS/ — dated or sequenced progress checkpoints ✓ (COMPLETED — checkpoint-001-2026-12-11.md)
  - HANDOFFS/opencode/ and HANDOFFS/antigravity/ — session and agent handoff reports ✓ (COMPLETED — templates created)
- **Owner**: Lead Architect / Current Agent
- **Status**: COMPLETED
- **Tags**: agent-memory, checkpoints, handoff, continuity

---

### T006: Set Up CI/CD Baseline with GitHub Actions — COMPLETE
- **Description**: Set up CI/CD baseline with GitHub Actions for build, test, lint
- **Dependencies**: Repository initialized (complete); T005 checkpoint infrastructure complete
- **Acceptance Criteria**:
  - CI workflow: Ubuntu + Windows + macOS build matrix ✓ ('.github/workflows ci.yml' created, matrix strategy configured)
  - Test pipeline: pytest, Vitest execution ✓ (pytest for Python backend, Vitest for React frontend)
  - Linting: black, isort, eslint integration ✓ (black + isort for Python, npm run lint for React/TypeScript)
  - Artifact publishing on release ✓ (release-artifacts job with upload-artifact for pytest reports, Vitest coverage, and combined artifacts)
  - PR comment with build status ✓ (workflow triggers on pull_request; status visible in PR interface)
- **Owner**: Lead Architect / DevOps
- **Status**: COMPLETED
- **Tags**: ci-cd, github-actions, automation

---

## Phase 1: Core Engine (Active)

### Priority Order
Phase 1 tasks are ordered by dependency — each task builds on the previous.

| Task | Title | Status |
|------|-------|--------|
| T101 | Python FastAPI Core Engine Scaffold | COMPLETE |
| T102 | SQLite with FTS5 Database Schema | COMPLETE |
| T103 | API Versioning and Contract Design | COMPLETE |
| T104 | Authentication and Authorization Model | COMPLETE |
| T105 | Production-Grade JWT Authentication and Repository Hardening | COMPLETE |
| T106 | Content Service Layer and Content CRUD API | COMPLETE |

---

### T101: Python FastAPI Core Engine Scaffold — COMPLETE
- **Description**: Create the atlas/core/ package and agreed directory structure. Implement a maintainable FastAPI application factory. Add versioned API routers. Implement /health and a database readiness check. Configure SQLModel/Pydantic v2 and SQLite. Enable and verify SQLite FTS5. Set up Alembic migrations. Separate API, database, models and service layers. Add configuration through environment variables with safe defaults. Keep services local-only by default. Add tests for API health, database creation, FTS5 and migrations. Update dependency files and developer documentation.
- **Dependencies**: All Phase 0 tasks complete (T001-T006); ROADMAP.md as reference; CI/CD baseline operational (.github/workflows/ci.yml)
- **Acceptance Criteria**:
  - atlas/core/app.py runs with uvicorn atlas.core.app:app --reload ✓
  - OpenAPI spec generated at /docs ✓
  - SQLite with FTS5 creates functional schema ✓
  - Basic health check endpoint operational ✓
- **Owner**: Lead Architect / Backend Engineer
- **Status**: COMPLETE
- **Tags**: fastapi, python, core-engine, sqlmodel, pydantic, alembic, ft s5

### T102: SQLite with FTS5 Database Schema — COMPLETE
- **Description**: Refine schema, verify FTS5 trigger behaviour, test search queries, ensure migration consistency, and update project documentation.
- **Dependencies**: T101 complete; ROADMAP.md as reference
- **Acceptance Criteria**:
  - FTS5 virtual table `content_fts` with `content='content'` configuration working ✓
  - Raw SQL triggers in `_setup_fts5()` being created successfully ✓
  - Test insert/update/delete trigger behaviour ✓
  - Test FTS5 full-text search queries and relevance ✓
  - Alembic migrations capture Content model + FTS5 schema ✓
  - Test database initialization from clean state ✓
  - Update task queue, project status, and agent memory ✓
- **Owner**: Lead Architect / Backend Engineer
- **Status**: COMPLETE
- **Tags**: fastapi, python, core-engine, sqlmodel, pydantic, alembic, ft s5

### T103: API Versioning and Contract Design — COMPLETE
- **Description**: Design versioned API contracts for the ATLAS core engine
- **Dependencies**: T102 complete
- **Acceptance Criteria**: 
  - API versioning strategy defined (URL versioning with /api/{version} prefix) ✓
  - API contract standards established with backward compatibility policies ✓
  - Versioned API endpoints documented (v1 and v2 routers) ✓
  - /api-versions discovery endpoint ✓
  - v1 and v2 health check endpoints operational ✓
- **Owner**: Lead Architect / Backend Engineer
- **Status**: COMPLETE
- **Tags**: api, versioning, contracts, design

### T104: Authentication and Authorization Model — COMPLETE
- **Description**: Implement the auth system for the ATLAS core engine
- **Dependencies**: T103 complete
- **Acceptance Criteria**: 
  - Auth model designed (strategies, flows, providers) ✓ (Bearer JWT + API key; session strategy deferred to Phase 2 desktop client)
  - Authorization model defined (roles, permissions, RBAC) ✓ (roles: admin, editor, viewer, authenticated; enforced via `with_scopes` factory)
  - Authentication strategies defined (Bearer token, API key) ✓
  - API key management implemented ✓ (DB-backed: create/list/revoke/whoami)
  - Token validation middleware for FastAPI ✓ (FastAPI security dependencies + `HTTPBearer`/`APIKeyHeader`)
  - Integration with FastAPI dependencies ✓
- **Owner**: Lead Architect / Backend Engineer
- **Status**: COMPLETE
- **Tags**: auth, authorization, security, rbac

### T105: Production-Grade JWT Authentication and Repository Hardening — COMPLETE
- **Description**: Replace the T104 auth skeleton with a real, verifiable implementation and repair the repository infrastructure that prevented any of it from being verified. Covers the 12 audit defects found in the T104 review (hardcoded "system" user, no-op logout, non-database API keys, broken token decode, malformed modules, no-op Alembic migration, CI never running, undeclared dependencies).
- **Dependencies**: T104 complete
- **Acceptance Criteria**:
  - JWT access tokens issued with PyJWT HS256; `exp`, `iat`, `sub`, `jti` and `ver` claims ✓
  - Signing key supplied via `ATLAS_SECRET_KEY`; production refuses to start without a ≥32-character key ✓
  - Passwords hashed with bcrypt (SHA-256 pre-hash → base64 → bcrypt) to avoid 72-byte silent truncation ✓
  - Login verifies against the database; unknown user and wrong password return an indistinguishable 401 ✓
  - Logout writes a `RevokedToken` row; revoked tokens are rejected before natural expiry ✓
  - Password change bumps the account token version and invalidates every outstanding token ✓
  - API keys stored as SHA-256 hash + non-secret prefix; plaintext shown once; constant-time comparison ✓
  - Role checks resolve against the database, not token claims, so role changes apply immediately ✓
  - Database-backed users, roles, API keys and revocations with a real Alembic migration ✓
  - Failing CI removed (`|| true`); workflow filename fixed; ruff/mypy/bandit/pytest/coverage gates live ✓
  - Dependencies declared and pinned in `requirements.txt` / `requirements-dev.txt` ✓
  - Full test suite covering unauthorized and invalid requests passes ✓
- **Owner**: Lead Architect / Backend Engineer
- **Status**: COMPLETE
- **Tags**: auth, jwt, bcrypt, security, api-keys, ci-cd, dependencies, quality-gates

### T106: Content Service Layer and Content CRUD API — COMPLETE
- **Description**: Extract the service layer from the API layer and deliver the first non-health CRUD surface: content records backed by the SQLite FTS5 index. Covers ROADMAP Phase 1 milestone M4 ("Basic content-pack CRUD API endpoints operational").
- **Dependencies**: T105 complete (auth dependencies now available for protected routes)
- **Acceptance Criteria**: 
  - `atlas/core/services/content.py` owns content persistence and FTS5 search, keeping business logic out of the API layer ✓
  - Versioned CRUD endpoints under `/api/v1/content` (list, get, create, update, delete) and `/api/v2/content` ✓
  - Pagination, filtering and sorting follow the contract standards in `atlas/core/api/versioning.py` ✓
  - Write operations require authentication; reads follow the documented policy ✓ (public reads, authenticated writes — D021)
  - FTS5 search endpoint backed by the `content_fts` virtual table and its sync triggers ✓
  - Alembic migration covers any schema change; migration history stays clean ✓ (no schema change was needed, so no migration was added)
  - Service and API tests added; full suite, lint, type and security gates green ✓ (177 tests, 92.04% coverage)
- **Owner**: Lead Architect / Backend Engineer
- **Status**: COMPLETE
- **Tags**: services, content, crud, fts5, api-v1, api-v2

### T107: Content-Pack Manifest and Download Orchestration with Integrity Verification — COMPLETE
- **Description**: Deliver the content-pack lifecycle in the core engine: the pack manifest model, a user-gated download orchestrator, SHA-256 integrity verification and an atomic install-with-rollback. Completes ROADMAP Phase 1 milestone M4 by turning the content CRUD surface into the pack surface that Phase 2 (desktop) and Phase 3 (Android) consume.
- **Dependencies**: T106 complete (content service, FTS5 index, error envelope and auth policy are in place)
- **Acceptance Criteria**: 
  - Pack manifest model validated against the format in `ARCHITECTURE.md` (id, name, version, description, cuisines, license, `sizeEstimate`, `hash`, `endpoints`), with licence identifiers checked against the SPDX list ✓
  - Download orchestration is transport-agnostic and testable against a local source — no network fetch of real packs is performed by the test suite or by default at runtime ✓ (`PackSource` protocol; only a local-mirror transport ships; no source configured means every download is refused — D026)
  - Explicit user confirmation gate before any download: confirm, defer, pause/resume, retry, cancel and remove are representable states, and no download begins without a confirmed request ✓ (one state machine in the service layer; illegal transitions rejected)
  - SHA-256 verification of the downloaded archive against the manifest `hash`, with a tampered payload proven to fail verification by test ✓
  - Installation is atomic: a failed or corrupted pack is never half-installed, and rollback removes the partial state and restores the previous pack ✓ (staging → verify → extract → swap; the previous installation is restored on any failure)
  - Downloaded and installed size are reported (`sizeEstimate` before, `sizeActual` after) so the UI can show the real cost ✓
  - Offline-first: a missing network source leaves already-installed packs fully usable ✓ (the local re-verification path works with no source configured)
  - Storage and license metadata recorded per pack, with attribution surfaced for display ✓ (per-pack columns plus the on-disk `content/licenses/<pack_id>.json` file required by `ARCHITECTURE.md`)
  - Full suite, lint, type and security gates green; no large binary assets committed ✓ (251 tests, 90.71% coverage)
- **Owner**: Lead Architect / Backend Engineer
- **Status**: COMPLETE
- **Tags**: content-packs, download, integrity, sha256, rollback, offline-first, spdx, atomic-install

### T108: Content-Pack Update Detection and Startup Integrity Verification — COMPLETE
- **Description**: Close the remaining Phase 1 gaps in the content-pack lifecycle: the update workflow (`ARCHITECTURE.md` "Content Pack Update Workflow" steps 1-2) and the startup re-verification rule ("On every app start-up, each installed pack's hash is re-verified"). T107 delivered the download, verification and installation machinery; T108 delivers the automatic discovery of *newer* versions and the periodic sweep that keeps installed packs trustworthy.
- **Dependencies**: T107 complete (orchestrator, state machine, manifest validation and the atomic install are in place)
- **Acceptance Criteria**:
  - Version comparison against the installed version, so an offered manifest newer than `installed_version` is reported as an update candidate rather than silently overwriting the installed record ✓ (SemVer 2.0.0 precedence in the service layer — `1.10.0` outranks `1.9.0`; a malformed version is never treated as newer — D028)
  - A dependency-aware update plan: the packs a candidate depends on are listed and ordered, and a dependency that is not installed is surfaced rather than downloaded implicitly ✓ (dependencies first; a missing dependency is reported in `missing_dependencies` and blocks the plan; a cycle is reported rather than recursed)
  - Startup verification of every installed pack, executed through the existing rollback path so a corrupted pack is removed and the failure logged with pack ID, expected hash, actual hash and timestamp ✓ (`verify_installed_packs` re-hashes the installed archive through the existing `verify_installed` rollback path; the audit record carries the pack id, expected hash, actual hash and timestamp)
  - Startup verification is idempotent and offline — it never reaches out to a network source ✓ (the sweep touches no `PackSource`; an already rolled-back pack is not rolled back again; one broken pack does not hide the others)
  - The update candidate is offered through the same confirmation gate as a first-time download: no update begins without a confirmed request ✓ (`installed → confirmed` re-enters the gate; the install refuses to fetch until the confirmation exists and belongs to the requesting user; the working version stays usable meanwhile)
  - Per-cuisine enable/disable persisted and honoured by the listing endpoint ✓ (a `cuisine_preferences` table holds the choice; `content_packs.enabled` is recomputed from it; `?enabled_only=true` filters the listing — D030)
  - A read-only "what is out of date / what is installed" surface for the desktop and Android clients ✓ (`GET /content-packs/status`, `GET /content-packs/{pack_id}/update-plan`, `GET /content-packs/cuisines`; all local and download-free)
  - Full suite, lint, type and security gates green ✓ (313 tests, 92.12% coverage; additive migration `d5b9c3e2f8a4` with a working downgrade)
- **Owner**: Lead Architect / Backend Engineer
- **Status**: COMPLETE
- **Tags**: content-packs, updates, startup, integrity, dependencies, offline-first, semver, cuisine-preferences

---

## Phase 2: Desktop (Tauri 2) (Active)

### Priority Order
Phase 2 tasks are ordered by dependency — each task builds on the previous.

| Task | Title | Status |
|------|-------|--------|
| T201 | Tauri 2 Project Scaffold | COMPLETE |
| T202 | React + TypeScript UI Component Library | COMPLETE |
| T203 | Offline-First State Management | PLANNED |

---

### T201: Tauri 2 Project Scaffold — COMPLETE
- **Description**: Deliver the scaffold of the desktop application: a Tauri 2 shell with the Rust and TypeScript configuration the agreed technical baseline specifies, a development workflow that runs against the local core engine, and the shared API contract types that the desktop and Android clients both consume. The scaffold is a shell, not a feature build: it must build, it must start, and it must talk to the core engine. Opens ROADMAP Phase 2 (Desktop).
- **Dependencies**: T108 complete (the start-up sweep, the pack status surface and the cuisine preferences are all available to the client); ROADMAP.md Phase 2 section; AGENTS.md technical baseline
- **Acceptance Criteria**:
  - The Tauri 2 application builds and runs on the developer machine ✓ (`cargo build --release` produced `desktop/src-tauri/target/release/atlas-desktop.exe`, 4,685,824 bytes; the Vite build produced `desktop/dist`)
  - The front end is React 19 + TypeScript with strict typing and the project formatting/lint rules ✓ (`npm run typecheck` and `npm run lint` clean; `npm test` → 4 files, 17 tests passed)
  - Secure IPC: no command accepts a URL, path, route or shell fragment; the Rust side holds the route allow-list and there is no `tauri-plugin-shell` dependency at all ✓ (D035; the capabilities grant only `core:default`)
  - The core engine is spawned with a fixed argument template and an explicitly cleared-and-repopulated environment allow-list ✓ (D035; `env_clear()` + 12 inherited + 8 `ATLAS_*` variables)
  - The desktop app talks to the local core engine over the versioned API on localhost, with authentication handled ✓ (D036 — loopback-only `http://` base URL; D037 — the API key is resolved in Rust and attached as `X-API-Key`, never returned to the webview)
  - The start-up integrity sweep is invoked by the desktop client on launch, via `POST /api/v1/content-packs/startup-verification` ✓ (the launch sequence in `useDesktopBackend.ts` calls `startupVerification` as step 3; this closes R14)
  - The shared API contract types are published in a way the Android client can consume ✓ (D033 — `packages/api-contracts/openapi.json` is the committed artefact; the TypeScript types are generated from it and Kotlin types are generated from the same document)
  - No new paid service, no large binary asset and no credential committed ✓ (the icon set is ~376 KB; the release binary and `node_modules/` are gitignored; the API key is only ever held in the OS credential store or an environment variable)
  - Every quality gate green on both sides of the IPC boundary ✓ (Python: 322 tests, ruff, ruff format, mypy, bandit and the Alembic round trip; TypeScript: eslint, tsc, Vitest, Vite build; Rust: cargo fmt, cargo clippy `-D warnings`, cargo test → 13 passed)
  - The live contract against a running core engine is proven, not assumed ✓ (`cargo test --test core_client -- --ignored --nocapture` → the authenticated read and the unauthenticated rejection both pass against a real engine)
- **Owner**: Lead Architect / Frontend Engineer
- **Status**: COMPLETE
- **Tags**: tauri, react, typescript, rust, ipc-security, credentials, openapi, contracts, offline-first

---

### T202: React + TypeScript UI Component Library — COMPLETE
- **Description**: Deliver the desktop front end: a reusable component library, the content-pack discovery and browse screen, the download confirmation modal with the size display, the pack list with licence and attribution, and the settings page for the per-cuisine preferences. The screen is a thin view over the core engine — the business logic stays in Python, and the client reaches it through the narrow IPC boundary T201 established. Opens ROADMAP Phase 2 milestone M2.
- **Dependencies**: T201 complete (the shell, the IPC boundary, the shared contract types); T107 and T108 complete (the catalogue, the confirmation gate, the lifecycle and the cuisine preferences are all available to the client)
- **Acceptance Criteria**:
  - The front end is React 19 + TypeScript with strict typing and the project formatting/lint rules ✓ (`npm run typecheck` and `npm run lint` clean; `npm test` → 9 files, 49 tests passed; `exactOptionalPropertyTypes` is on)
  - A reusable component library exists and is used by the screens — not one-off markup duplicated per screen ✓ (12 primitives under `desktop/src/components/`: `Button`, `Badge`, `Card`, `Spinner`, `EmptyState`, `ErrorState`, `SizeLabel`, `LicenceBadge`, `PackCard`, `PackGrid`, `ConfirmationDialog`, `CuisineToggle`; every screen composes them and none repeats the markup)
  - The content-pack discovery UI renders the real catalogue from the core engine ✓ (ROADMAP Phase 2 milestone M2 — `DiscoveryScreen` reads `GET /api/v1/content-packs` with paging, sorting, state, cuisine and enabled-only filters; the catalogue is proven against a live engine by `cargo test --test core_client -- --ignored --nocapture`)
  - The download confirmation modal appears before any download and shows both the estimated size and the actual size once installed ✓ (ROADMAP Phase 2 milestone M3 — `ConfirmationDialog` shows `size_estimate` and `size_actual`; `SizeLabel` distinguishes the two)
  - The explicit user gate is preserved: no download begins without a confirmed request, and the confirmation belongs to the requesting user ✓ (the dialog's confirm action chains `packConfirm(packId)` then `packInstall(packId)`; the engine refuses the install unless the requesting user confirmed first, so the UI gate cannot be skipped even if the webview is driven directly)
  - The pack list shows the licence identifier and the attribution text ✓ (`LicenceBadge` renders the canonical identifier and the licence category; `PackCard` and `PackDetailScreen` render the attribution text where the pack requires it)
  - The settings page toggles the per-cuisine preference through `PUT /content-packs/cuisines/{cuisine}` ✓ (`SettingsScreen` with `CuisineToggle`; the write is optimistic and rolls back when the engine refuses it)
  - The IPC boundary stays narrow: the new commands accept no URL, path, route or shell fragment, and the route allow-list in Rust remains the only way to reach the engine ✓ (seven new named commands — `pack_catalogue`, `pack_detail`, `pack_confirm`, `pack_defer`, `pack_install`, `pack_remove`, `pack_set_cuisine` — and the route allow-list grew from four to eleven method-and-template pairs; every catalogue query parameter is checked against an allow-list in Rust before a request is built (D039), and an invalid one is refused with `DESKTOP_INVALID_ARGUMENT` without echoing the value)
  - Accessibility: the modal traps focus, closes on Escape, the controls are keyboard reachable and the interactive elements have accessible names ✓ (the trap filters hidden ancestors rather than reading `offsetParent`, so it behaves identically in jsdom and a real browser; the dialog carries an accessible name and a description, and the tests assert the trap, the Escape handling and the accessible name)
  - Every quality gate green: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`, `cargo fmt --check`, `cargo clippy -- -D warnings`, `cargo test`; the Python gates stay green and the test count does not drop below 322 ✓ (322 Python tests at 92.37% coverage, 49 Vitest tests, 21 Rust unit tests plus 4 live contract tests, all green)
  - No new paid service, no large binary asset and no credential committed ✓ (no new dependency at all — the style token layer is built in-project because `@styleseed/tsconfig` is not published on npm (D038); the API key still never crosses the IPC boundary)
- **Owner**: Lead Architect / Frontend Engineer
- **Status**: COMPLETE
- **Tags**: react, typescript, component-library, content-packs, discovery, confirmation-gate, accessibility, settings, ipc-security

---

### T203: Offline-First State Management — PLANNED

## Phase 3: Android (Kotlin + Jetpack Compose) (Planned)

### T301: Android Project Scaffold — PLANNED
### T302: Jetpack Compose UI Component Library — PLANNED
### T303: Offline Data Sync — PLANNED

## Phase 4: Content Packs (Planned)

### T401: Content-Pack Manifest Format — PLANNED
### T402: Download Workflow with User Confirmation — PLANNED
### T403: Integrity Verification and Rollback — PLANNED

## Phase 5: AI Integration (Planned)

### T501: Ollama Integration — PLANNED
### T502: llama.cpp Fallback — PLANNED

---

## Legend
- **RESEARCH PENDING**: Investigation and evaluation needed
- **DESIGN PENDING**: Architecture/format design needed
- **SETUP PENDING**: Tooling/infrastructure setup needed
- **PLANNED**: Scheduled for future execution
- **IN_PROGRESS**: Currently being implemented
- **COMPLETE**: Task finished and verified

---

## Notes

- **T006 acceptance criteria were restated in T105.** The original T006 workflow file
  (`.github/workflows ci.yml`, with a space in the filename) was never picked up by GitHub
  Actions, it did not install the project's dependencies, and its pytest step ended in
  `|| true`, which masked every failure. T105 replaced it with `.github/workflows/ci.yml`
  and real gates. The T006 entry above is kept for history; the authoritative CI definition
  is `.github/workflows/ci.yml`.
- **Session cookies are deferred.** T104 listed a session-based strategy. It is deliberately
  not implemented in the core engine: the desktop and Android clients authenticate against
  the local core service, and a browser-style cookie session would add CSRF surface without a
  consumer. Revisit in Phase 2 if a browser-hosted surface appears.
- **The desktop layout is `desktop/`, not `atlas/tauri/`.** The roadmap mentioned
  `atlas/tauri/` for the Tauri backend and `atlas/desktop/src/` for the front end — two
  different paths for the same application. T201 settled on `desktop/` at the repository
  root, beside `packages/`, and recorded the reason in D032. The `atlas/` directory stays a
  pure Python package.
- **The roadmap's `@tauri-apps/plugin-shell` dependency was not adopted.** T201 spawns the
  core engine from Rust with `std::process::Command` and a fixed argument template, so the
  crate carries no shell plugin at all and the webview has no permission to run a process
  (D035). The roadmap's Phase 2 dependency list is therefore aspirational on this point.

---
*Task queue is authoritative. Phase 0 complete — Phase 1 T101-T108 complete, Phase 2 T201-T202 complete, T203 next.*
