# Project ATLAS - PROJECT_STATUS.md

## Current Phase: CORE ENGINE (Phase 1)

### Overall Status: IN_PROGRESS
- Workspace initialized ✓
- Git repository initialized ✓
- Core documentation created ✓
- Phase 0 research complete ✓
- Phase 1 core engine: T101-T107 complete, T108 next ✓

### Completed Work
- [x] Workspace directory inspection and initialization
- [x] Git repository initialized
- [x] Git remote configured (origin: adiz777/Atlas)
- [x] AGENTS.md created with permanent development instructions
- [x] PROJECT_STATUS.md created with phase tracking
- [x] ARCHITECTURE.md created with modular monolith design
- [x] DECISIONS.md created with key architectural decisions recorded (D001-D027)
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

### Verification Snapshot (T107)
| Gate | Command | Result |
|------|---------|--------|
| Tests + coverage | `pytest --cov=atlas` | **251 passed**, 90.71% coverage (threshold 70%) |
| Lint | `ruff check .` | All checks passed |
| Format | `ruff format --check .` | 60 files already formatted |
| Types | `mypy atlas tests` | Success: no issues found in 38 source files |
| Security | `bandit -c pyproject.toml -r atlas -q` | Exit 0, no issues |
| Migrations | `alembic upgrade head` → `downgrade -1` → `upgrade head` | Clean round trip, head `c4a8f2e1b7d3` |

### Blockers / Decisions Needing Review
- None. No approval-required actions are outstanding for T101-T107.

### Next Steps (Phase 1)
1. **T108**: Content-Pack Update Detection and Startup Integrity Verification — PLANNED — the update workflow and the startup re-verification rule from `ARCHITECTURE.md`
2. Phase 2 (Desktop Tauri 2) starts once Phase 1 milestones M1-M4 pass — M4 now passes, so T201 follows T108
