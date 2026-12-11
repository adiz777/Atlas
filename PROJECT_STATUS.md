# Project ATLAS - PROJECT_STATUS.md

## Current Phase: DESKTOP (Phase 2)

### Overall Status: IN_PROGRESS
- Workspace initialized ✓
- Git repository initialized ✓
- Core documentation created ✓
- Phase 0 research complete ✓
- Phase 1 core engine: T101-T108 complete ✓
- Phase 2 desktop: T201-T202 complete, T203 next ✓

### Completed Work
- [x] Workspace directory inspection and initialization
- [x] Git repository initialized
- [x] Git remote configured (origin: adiz777/Atlas)
- [x] AGENTS.md created with permanent development instructions
- [x] PROJECT_STATUS.md created with phase tracking
- [x] ARCHITECTURE.md created with modular monolith design
- [x] DECISIONS.md created with key architectural decisions recorded (D001-D040)
- [x] TASK_QUEUE.md created with prioritized task queue for all phases
- [x] Initial commit pushed to GitHub origin master
- [x] T001: Research Project NOMAD — evaluation complete
- [x] T002: Audit content sources, licences, attribution and offline redistribution permissions — evaluation complete
- [x] T003: Design modular Content-Pack and Download-Management System — COMPLETED
- [x] T004: Prepare full implementation roadmap — COMPLETED
- [x] T005: Establish persistent agent memory, checkpoints and handoff documentation — COMPLETED
  - .agent-memory/CURRENT_STATE.md ✅ created
  - .agent-memory/NEXT_ACTION.md ✅ created
  - .agent-memory/KNOWN_ISSUES.md ✅ created
  - CHECKPOINTS/ ✅ initial checkpoint (checkpoint-001-2026-12-11.md)
  - HANDOFFS/opencode/ ✅ handoff template (handoff-template.md)
  - HANDOFFS/antigravity/ ✅ handoff template (handoff-template.md)
- [x] T006: Set up CI/CD baseline with GitHub Actions — COMPLETED
  - *Superseded by T105*: the original workflow never ran (invalid filename) and masked failures. See T105 below.

### Current Phase 1 Work
- [x] T101: Python FastAPI Core Engine Scaffold — COMPLETE
  - atlas/core/ package structure ✓
  - FastAPI application factory ✓
  - SQLModel/Pydantic v2 and SQLite ✓
  - SQLite FTS5 enabled ✓
  - Alembic migrations configured ✓
  - Versioned API routers ✓
  - /health endpoint ✓
  - Environment variable configuration ✓
  - Tests written and passing ✓
- [x] T102: SQLite with FTS5 Database Schema — COMPLETE
  - Refine schema and migration scripts ✓
  - Verify FTS5 trigger functionality ✓
  - Test FTS5 search queries ✓
- [x] T103: API Versioning and Contract Design — COMPLETE
  - URL-path versioning (`/api/v1`, `/api/v2`) ✓
  - Contract standards and compatibility policy ✓
  - `/api-versions` discovery endpoint ✓
  - v1 and v2 health endpoints ✓
- [x] T104: Authentication and Authorization Model — COMPLETE
  - Auth strategies defined (Bearer JWT, API key) ✓
  - RBAC model defined (admin, editor, viewer, authenticated) ✓
  - API key management surface ✓
  - FastAPI security dependency integration ✓
- [x] T105: Production-Grade JWT Authentication and Repository Hardening — COMPLETE
  - Real JWT issuance/validation with PyJWT HS256 (`exp`, `iat`, `sub`, `jti`, `ver`) ✓
  - bcrypt password hashing with SHA-256 pre-hash (no 72-byte truncation) ✓
  - Database-backed users, roles, API keys and token revocations ✓
  - Login/logout/password-change/roles/permission-check endpoints ✓
  - API key create/list/revoke/whoami endpoints ✓
  - Admin user listing and role granting ✓
  - Fail-safe configuration: production refuses to start without a ≥32-char secret ✓
  - Real Alembic initial migration (5 tables, indexes, uniques, FTS5 virtual table + triggers) ✓
  - Repository hygiene: `.gitignore`, pinned `requirements*.txt`, `pyproject.toml` ✓
  - Repository repairs: malformed module filenames, broken package `__init__.py` files, tracked `__pycache__` ✓
  - CI repaired and hardened: ruff format/lint, mypy, bandit, pytest+coverage, migration job ✓
  - 105 tests passing; 91% statement coverage on `atlas` ✓
- [x] T106: Content Service Layer and Content CRUD API — COMPLETE
  - `atlas/core/services/content.py` owns persistence, validation, tag handling, pagination, sorting and FTS5 search ✓
  - Service layer imports no FastAPI and raises typed domain errors carrying `status_code` + `code` (D023) ✓
  - One shared router implementation (`build_content_router`) mounted at `/api/v1` and `/api/v2` so the versions cannot drift ✓
  - Endpoints: list, get, create, update, delete, search — plus v2-only `stats` and `tags` (additive only) ✓
  - Pagination envelope `{page, per_page, total, items}`, `sort=field&order=asc|desc`, tag filter and creation-window filter ✓
  - `?fields=id,title` selection omits unselected fields rather than nulling them ✓
  - Writes require authentication via `with_scopes(UserRole.AUTHENTICATED)`; reads are public (D021) ✓
  - Contract error envelope `{"error": {"code", "message"}}` implemented for `/api/v1` and `/api/v2` (D020) ✓
  - FTS5 `MATCH` built from quoted phrases so user input cannot alter the query structure; portable `LIKE` fallback with escaped wildcards ✓
  - Tags normalised to lower-case, de-duplicated, sorted; tag filter is token-exact ✓
  - No schema change was required, so the Alembic history was left untouched ✓
  - 177 tests passing; 92.04% statement coverage on `atlas` ✓
- [x] T107: Content-Pack Manifest and Download Orchestration with Integrity Verification — COMPLETE
  - `atlas/core/services/content_packs.py` owns manifest validation, licence assessment, the lifecycle state machine and the download/verify/install path; it imports no FastAPI (D023) ✓
  - Manifest validated against the `ARCHITECTURE.md` format — id pattern, SemVer version, ISO 8601 release date, `sha256:` digest, non-negative sizes, endpoint method/path/auth triples, dependency ids and self-dependency rejection ✓
  - Licence identifiers resolved against a curated SPDX set with the underscore and hyphen spellings both accepted and deprecated identifiers canonicalised (D025) ✓
  - One state machine defines the legal transitions; confirm, defer, pause/resume, retry, cancel and remove are representable and illegal transitions are rejected ✓
  - The confirmation gate is enforced in the service layer, not just the route: the pack must be `confirmed` **and** confirmed by the requesting user ✓
  - SHA-256 verification of the downloaded archive against the manifest `hash`, with a tampered payload proven to fail by test and a structured audit log carrying pack id, expected hash, actual hash and timestamp ✓
  - Atomic install: download → verify → extract → stage → swap, with the previous installation moved aside and restored on any failure — a failed pack is never half-installed ✓
  - Zip-slip, symlink and oversized-member guards refuse an unsafe archive before anything is written ✓
  - `sizeEstimate` before and `sizeActual`/`download_size` after, so the UI can show the real cost ✓
  - Offline-first: re-verification of an installed pack is entirely local, and a missing source leaves installed packs usable ✓
  - Licence and attribution metadata recorded per pack, surfaced by the API and written to `content/licenses/<pack_id>.json` ✓
  - Transport-agnostic via the `PackSource` protocol; only a local-mirror transport ships and no source is configured by default, so no download reaches the network (D026) ✓
  - Additive Alembic migration `c4a8f2e1b7d3` adds the `content_packs` table and its indexes, with a working downgrade ✓
  - Pack installation layout resolved to `content/packs/[id]/` with the cuisine kept as metadata (D024) ✓
  - 251 tests passing; 90.71% statement coverage on `atlas` ✓
- [x] T108: Content-Pack Update Detection and Startup Integrity Verification — COMPLETE
  - Version comparison follows SemVer 2.0.0 precedence, so `1.10.0` outranks `1.9.0`; a prerelease ranks below its release and build metadata is ignored (D028) ✓
  - `detect_update_candidates` reports an installed pack whose offered version is newer — entirely read-only, it never mutates the catalogue and never downloads anything ✓
  - `build_update_plan` returns the packs to handle and the order to handle them in, dependencies first; a dependency that is absent or uninstalled is surfaced in `missing_dependencies` and blocks the plan — it is never downloaded implicitly, and a dependency cycle is reported rather than recursed ✓
  - The start-up integrity sweep is `ContentPackOrchestrator.verify_installed_packs(session)` — an explicit service call, never an import-time side effect, so the service layer stays FastAPI-free (D031) ✓
  - The sweep re-hashes the installed `pack.zip` through the existing `verify_installed` rollback path; a corrupted pack is removed, marked `corrupted` and logged with pack id, expected hash, actual hash and timestamp ✓
  - The sweep is entirely local — it touches no `PackSource` — so it works while offline, and it is idempotent: an already rolled-back pack is not rolled back again, and one broken pack does not hide the others ✓
  - The digest compared against is `installed_hash` (the digest of what is actually on disk), not `expected_hash` (the version on offer), so registering a newer manifest does not make a good installation look corrupted (D029) ✓
  - An update re-enters the same confirmation gate as a first-time download: `installed → confirmed`, and the install refuses to fetch until the confirmation exists and belongs to the requesting user; the working version stays usable meanwhile ✓
  - Per-cuisine enable/disable persisted in a `cuisine_preferences` table (absent row = enabled); `content_packs.enabled` is recomputed from the preferences and `?enabled_only=true` filters the listing (D030) ✓
  - Read-only status surface added: `GET /content-packs/status`, `GET /content-packs/{pack_id}/update-plan`, `GET /content-packs/cuisines`, `PUT /content-packs/cuisines/{cuisine}` and `POST /content-packs/startup-verification`; the static routes are registered before `/{pack_id}` so they cannot be shadowed ✓
  - Additive Alembic migration `d5b9c3e2f8a4` adds `content_packs.installed_hash`, `content_packs.enabled` (+ index) and the `cuisine_preferences` table, with a working downgrade ✓
  - 313 tests passing; 92.12% statement coverage on `atlas` ✓

### Current Phase 2 Work
- [x] T201: Tauri 2 Project Scaffold — COMPLETE
  - The desktop application lives in `desktop/` at the repository root — the React front end in `desktop/src/`, the Rust crate in `desktop/src-tauri/` (D032) ✓
  - `desktop/src-tauri/` is a library-plus-binary crate: `atlas_desktop_lib` so the integration tests link it without the Windows subsystem entry point ✓
  - The Tauri window configuration sets a strict CSP, disables the asset protocol and points `frontendDist` at `../dist` ✓
  - The capabilities file grants `core:default` **only** — the webview has no permission to run a process, and the crate carries no `tauri-plugin-shell` dependency at all ✓
  - Secure IPC: exactly seven Tauri commands (`core_health`, `pack_status`, `pack_cuisines`, `startup_verification`, `core_base_url`, `core_engine_start`, `core_engine_stop`); no command accepts a URL, path, route or shell fragment, and the Rust side holds the route allow-list ✓ (the T201 records said "eight" but listed seven — the count was a miscount; T202 took the total to fourteen)
  - The core engine is spawned from Rust with `std::process::Command`: a fixed argument template (`-m uvicorn atlas.core.app:app --host 127.0.0.1 --port <port>`) assembled one argument per call, and an environment cleared with `env_clear()` and repopulated from two explicit allow-lists (D035) ✓
  - The base URL is loopback-only `http://` — `127.0.0.1`, `::1` or `localhost`; any other scheme, host, credential, query or fragment is refused before a connection is made, and `reqwest` is built with no TLS feature (D036) ✓
  - The API key is resolved in Rust from `ATLAS_DESKTOP_API_KEY` first and from the OS-native credential store second, wrapped in a `SecretString` whose `Debug`/`Display` are opaque, attached as `X-API-Key`, and never returned to the webview or logged (D034) ✓
  - The versioned API accepts either a Bearer JWT or an `X-API-Key` header through a new composite dependency `get_authenticated_user`; a presented-but-invalid Bearer token is rejected rather than falling back to a valid key, and the `/auth` lifecycle surface stays Bearer-only (D037) ✓
  - The shared contract lives in `packages/api-contracts/`: the committed `openapi.json`, the TypeScript types generated from it, and a hand-written surface with the error envelope and the route constants; `check_drift.py` fails when the committed document no longer matches the server (D033) ✓
  - The repository root is an npm workspace (`packages/*` and `desktop`); `package-lock.json` is committed and `npm ci` is reproducible ✓
  - The front end drives one ordered launch sequence — `coreEngineStart` → `coreHealth` → `startupVerification` → `packStatus` → `packCuisines` — and each step reports independently ✓
  - The start-up integrity sweep is invoked by the desktop client on launch, through `POST /api/v1/content-packs/startup-verification`; this closes R14 ✓
  - The release binary builds (`atlas-desktop.exe`, 4,685,824 bytes) and the front end builds (`dist/index.html` 0.44 kB, CSS 5.45 kB, JS 230.47 kB / 71.02 kB gzip) ✓
  - The live contract against a running core engine is proven, not assumed: the authenticated read and the unauthenticated rejection both pass against a real engine ✓
  - CI gained a contract-drift job and a desktop job (lint, typecheck, Vitest, build, cargo fmt, cargo clippy, cargo test) on `windows-latest` and `macos-latest` ✓
  - 322 Python tests; 17 Vitest tests; 13 Rust tests — all green ✓
- [x] T202: React + TypeScript UI Component Library — COMPLETE
  - A reusable component library of twelve primitives under `desktop/src/components/` — `Button`, `Badge`, `Card`, `Spinner`, `EmptyState`, `ErrorState`, `SizeLabel`, `LicenceBadge`, `PackCard`, `PackGrid`, `ConfirmationDialog` and `CuisineToggle` — composed by every screen rather than repeated per screen ✓
  - The style layer is built in-project: CSS custom properties for colour, spacing, radius, typography and elevation, declared once in `desktop/src/styles.css`; the roadmap's `@styleseed/tsconfig` is not published on npm, so no style dependency was adopted and no new dependency was added at all (D038) ✓
  - Four screens behind a three-view shell — Overview, Discover packs and Settings — in `desktop/src/screens/` ✓
  - `DiscoveryScreen` reads the real catalogue from `GET /api/v1/content-packs` with paging, sorting, state, cuisine and enabled-only filters, and `PackDetailScreen` reads one pack with its licence, attribution and sizes ✓
  - `ConfirmationDialog` is the only path to a download: it shows the estimated size and the actual size, traps the focus, closes on Escape and carries an accessible name ✓
  - The explicit user gate survives the UI: the confirm action chains `packConfirm(packId)` then `packInstall(packId)`, and the engine refuses the install unless the *requesting user* confirmed first — so driving the webview directly cannot skip the gate ✓
  - `SettingsScreen` toggles the per-cuisine preference through `PUT /api/v1/content-packs/cuisines/{cuisine}`; the write is optimistic and rolls back when the engine refuses it ✓
  - Seven new narrow Tauri commands (`pack_catalogue`, `pack_detail`, `pack_confirm`, `pack_defer`, `pack_install`, `pack_remove`, `pack_set_cuisine`) — fourteen in total; none accepts a URL, path, route or shell fragment, and the Rust route allow-list grew from four to eleven method-and-template pairs ✓
  - Every catalogue query parameter — the sortable fields, the sort orders, the pack states and the page size — is checked against an allow-list in Rust before a request is built, and an invalid one is refused with `DESKTOP_INVALID_ARGUMENT` without echoing the value (D039) ✓
  - A missing credential and an unavailable pack source are rendered as explicit states, not as silent failures: the key never crosses the IPC boundary (D034) and `ERR_PACK_SOURCE_UNAVAILABLE` gets its own actionable message (D026) ✓
  - The screen state is derived from a request key rather than mirrored through an effect, so a stale response cannot overwrite a newer one; this is the seam T203 replaces with TanStack Query (D040) ✓
  - The live contract against a running core engine is proven, not assumed: the catalogue read and the cuisine write both pass against a real engine ✓
  - 322 Python tests; 49 Vitest tests; 21 Rust unit tests plus 4 live contract tests — all green ✓

### Verification Snapshot (T202)
| Gate | Command | Result |
|------|---------|--------|
| Tests + coverage | `pytest --cov=atlas` | **322 passed**, 92.37% coverage (threshold 70%) |
| Lint | `ruff check .` | All checks passed |
| Format | `ruff format --check .` | All files already formatted |
| Types | `mypy atlas tests` | Success: no issues found in 40 source files |
| Security | `bandit -c pyproject.toml -r atlas -q` | Exit 0, no issues |
| Contract drift | `python packages/api-contracts/scripts/check_drift.py` | OpenAPI schema is up to date |
| TS lint | `npm run lint` | All checks passed |
| TS types | `npm run typecheck` | Success |
| TS tests | `npm test` | 9 files, 49 tests passed |
| Front-end build | `npm run build` | Succeeded — CSS 13.65 kB (3.06 kB gzip), JS 250.42 kB (75.56 kB gzip) |
| Rust format | `cargo fmt --check` | Clean |
| Rust lint | `cargo clippy --all-targets -- -D warnings` | Clean |
| Rust tests | `cargo test` | 21 unit tests passed, 4 live tests ignored |
| Live contract | `cargo test --test core_client -- --ignored --nocapture` | 4 passed against a live engine |

### Blockers / Decisions Needing Review
- None. No approval-required actions are outstanding for T101-T202.

### Next Steps (Phase 2)
1. **T203 — Offline-First State Management**: TanStack Query for the server state, a local cache that survives a restart, and the cache strategies the offline-first principle requires. The T202 loaders are the seam — the components already take their data through props (D040)
2. The Phase 2 milestones M3-M5 (the confirmation modal, the SHA-256 rollback surfaced in the UI and the rollback removing the corrupted pack) follow T202 and T203
