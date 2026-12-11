# Project ATLAS - Current State

## Phase Status
- **Phase 0**: COMPLETE — All tasks T001-T006 finished
  - T001: Research Project NOMAD — COMPLETED
  - T002: Audit content sources, licences, attribution and offline redistribution permissions — COMPLETED
  - T003: Design modular Content-Pack and Download-Management System — COMPLETED
  - T004: Prepare full Implementation Roadmap — COMPLETED
  - T005: Persistent agent memory, checkpoints, handoffs — COMPLETED
  - T006: CI/CD baseline — COMPLETED (superseded by T105; see T105 below)

- **Phase 1 (Core Engine)**: IN_PROGRESS — T101-T106 complete, T107 next
  - T101: Python FastAPI Core Engine Scaffold — COMPLETE
  - T102: SQLite with FTS5 Database Schema — COMPLETE
  - T103: API Versioning and Contract Design — COMPLETE
  - T104: Authentication and Authorization Model — COMPLETE
  - T105: Production-Grade JWT Authentication and Repository Hardening — COMPLETE
  - T106: Content Service Layer and Content CRUD API — COMPLETE
  - T107: Content-Pack Manifest and Download Orchestration with Integrity Verification — PLANNED

- **Phase 2–5**: PENDING
  - Phase 2 (Desktop Tauri 2) starts once Phase 1 milestones M1-M4 pass
  - Phase 3 (Android) ready to start after Phase 2 milestones
  - Phase 4 (Content Library) ready to start after Phase 3 milestones
  - Phase 5 (Home-Server optional) ready to start after Phase 4

## Git State
- **Branch**: master
- **Remote**: origin (https://github.com/adiz777/Atlas.git)
- **Last commit**: `3475ea9` — "feat(T106): content service layer and content CRUD API"
- **Up to date**: yes — `git rev-parse origin/master` == `git rev-parse HEAD` == `3475ea9`
  (verified after push)
- **Working tree**: clean — no uncommitted changes

## What Exists Now (Phase 1 code)

```
atlas/
  __init__.py
  core/
    __init__.py
    app.py                 # application factory, CORS opt-in, /api-versions
    config.py              # Settings, get_settings(), fail-safe production startup
    api/
      __init__.py
      errors.py            # contract error envelope + exception handlers
      content.py           # shared content router (v1/v2) + wire schemas
      versioning.py        # contract standards + compatibility policy
      v1/
        __init__.py
        health.py
        content.py          # router = build_content_router("v1")
      v2/
        __init__.py
        health.py
        content.py          # router = build_content_router("v2", include_extras=True)
    db/
      base.py              # engine, session dependency, FTS5 setup
      models.py            # Content, User, RoleAssignment, ApiKey, RevokedToken
    security/
      __init__.py
      schemas.py           # request/response wire contracts
      dependencies.py      # JWT issue/verify, revocation, API keys, with_scopes
      auth_routes.py       # /auth/* endpoints
    services/
      __init__.py          # exports the content service interface
      content.py           # persistence, validation, tags, pagination, FTS5 search
migrations/
  env.py                   # env-aware Alembic environment
  versions/47f279b1d2cb_initial_schema.py
tests/
  conftest.py, test_health.py, test_auth.py, test_api_keys.py,
  test_fts5.py, test_migrations.py, test_config.py, test_content.py
```

## Authentication: Current Reality (T104 → T105)

The T104 implementation was a **skeleton**. An audit found 12 defects, including a
hard-coded "system" identity returned by `get_current_user`, so protected routes were
never actually authenticated, and a `|| true` in CI that hid the fact that no test
existed at all. T105 replaced it with a real implementation:

- JWT HS256 via PyJWT — claims `sub`, `username`, `roles`, `exp`, `iat`, `jti`, `ver`
- bcrypt password hashing with a SHA-256 pre-hash (no 72-byte truncation)
- Users, roles, API keys and token revocations all live in the database
- Logout writes a `revoked_tokens` row; password change bumps `users.token_version`
- API keys: `atlas_<prefix>_<secret>`, SHA-256 hash + non-secret prefix stored
- Roles resolved from the database per request — role changes apply immediately
- Production refuses to start without an explicit ≥32-character `ATLAS_SECRET_KEY`

## Content Surface: Current Reality (T106)

- The service layer (`atlas/core/services/content.py`) owns persistence and search and
  imports **no FastAPI**; it raises typed domain errors carrying `status_code` + `code`
- One router implementation serves both versions, so v1 and v2 can only differ by
  additions — v2 adds `/content/stats` and `/content/tags` (D023)
- Versioned routes answer failures with `{"error": {"code", "message"}}`; the `/auth`
  surface keeps FastAPI's `{"detail": ...}` body (D020)
- Reads are public; writes require an authenticated user (D021)
- Search uses the FTS5 `content_fts` virtual table with each term quoted as a phrase,
  and falls back to an escaped `LIKE` scan when FTS5 is unavailable
- Tags are stored comma-separated, lower-cased, de-duplicated and sorted; the tag
  filter is token-exact
- `content_fts` has exactly two idempotent owners: the runtime bootstrap in
  `db/base.py` and the Alembic baseline migration (D022)

## Verification Snapshot (T106)
| Gate | Command | Result |
|------|---------|--------|
| Tests + coverage | `pytest --cov=atlas` | **177 passed**, 92.04% coverage (threshold 70%) |
| Lint | `ruff check .` | All checks passed |
| Format | `ruff format --check .` | 50 files already formatted |
| Types | `mypy atlas tests` | Success: no issues found in 32 source files |
| Security | `bandit -c pyproject.toml -r atlas -q` | Exit 0, no issues |
| Migrations | `alembic upgrade head` → `downgrade base` → `upgrade head` | Clean round trip, head `47f279b1d2cb` |

## Agent Memory Files
- `.agent-memory/CURRENT_STATE.md` — this file ✓
- `.agent-memory/NEXT_ACTION.md` — ✅ Updated for T107
- `.agent-memory/KNOWN_ISSUES.md` — ✅ I01, I02 and I03 resolved by T106
- `CHECKPOINTS/` — ✅ checkpoint-T106-2026-12-11.md created
- `HANDOFFS/opencode/` — ✅ handoff report for T106

## Next Autonomous Task
- **T107**: Content-Pack Manifest and Download Orchestration with Integrity Verification
  - Pack manifest model validated against the `ARCHITECTURE.md` format, with SPDX
    licence identifiers checked
  - User-gated download orchestration: confirm, defer, pause/resume, retry, cancel,
    remove — no download begins without a confirmed request
  - SHA-256 verification against the manifest `hash`, with a tampered payload proven
    to fail
  - Atomic install with rollback: a failed pack is never half-installed
  - Transport-agnostic and testable against a local source — no real pack downloads
  - ROADMAP Phase 1 milestone M4 completion

## Author
Lead Architect / OpenCode Agent Session

## Date
2026-12-11
