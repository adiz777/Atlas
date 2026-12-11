# Project ATLAS - PROJECT_STATUS.md

## Current Phase: CORE ENGINE (Phase 1)

### Overall Status: IN_PROGRESS
- Workspace initialized ✓
- Git repository initialized ✓
- Core documentation created ✓
- Phase 0 research complete ✓
- Phase 1 core engine: T101-T105 complete, T106 next ✓

### Completed Work
- [x] Workspace directory inspection and initialization
- [x] Git repository initialized
- [x] Git remote configured (origin: adiz777/Atlas)
- [x] AGENTS.md created with permanent development instructions
- [x] PROJECT_STATUS.md created with phase tracking
- [x] ARCHITECTURE.md created with modular monolith design
- [x] DECISIONS.md created with key architectural decisions recorded (D001-D019)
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

### Verification Snapshot (T105)
| Gate | Command | Result |
|------|---------|--------|
| Tests + coverage | `pytest --cov=atlas` | 105 passed, 91.03% coverage (threshold 70%) |
| Lint | `ruff check .` | All checks passed |
| Format | `ruff format --check .` | 42 files already formatted |
| Types | `mypy atlas tests` | Success: no issues found in 25 source files |
| Security | `bandit -c pyproject.toml -r atlas -q` | Exit 0, no issues |
| Migrations | `alembic upgrade head` → `downgrade base` → `upgrade head` | Clean round trip, head `47f279b1d2cb` |

### Blockers / Decisions Needing Review
- None. No approval-required actions are outstanding for T101-T105.

### Next Steps (Phase 1)
1. **T106**: Content Service Layer and Content CRUD API — PLANNED — extract the service layer and deliver the first non-health CRUD surface (ROADMAP Phase 1 milestone M4)
2. **T107**: Content-Pack Download Orchestration and Integrity Verification — PLANNED — Phase 1 milestone M4 completion
3. Phase 2 (Desktop Tauri 2) starts once Phase 1 milestones M1-M4 pass
