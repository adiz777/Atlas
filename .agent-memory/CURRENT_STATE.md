# Project ATLAS - Current State

## Phase Status
- **Phase 0**: COMPLETE — All tasks T001-T006 finished
  - T001: Research Project NOMAD — COMPLETED
  - T002: Audit content sources, licences, attribution and offline redistribution permissions — COMPLETED
  - T003: Design modular Content-Pack and Download-Management System — COMPLETED
  - T004: Prepare full Implementation Roadmap — COMPLETED
  - T005: Persistent agent memory, checkpoints, handoffs — COMPLETED
  - T006: CI/CD baseline — COMPLETED (superseded by T105; see T105 below)

- **Phase 1 (Core Engine)**: IN_PROGRESS — T101-T105 complete, T106 next
  - T101: Python FastAPI Core Engine Scaffold — COMPLETE
  - T102: SQLite with FTS5 Database Schema — COMPLETE
  - T103: API Versioning and Contract Design — COMPLETE
  - T104: Authentication and Authorization Model — COMPLETE
  - T105: Production-Grade JWT Authentication and Repository Hardening — COMPLETE
  - T106: Content Service Layer and Content CRUD API — PLANNED

- **Phase 2–5**: PENDING
  - Phase 2 (Desktop Tauri 2) starts once Phase 1 milestones M1-M4 pass
  - Phase 3 (Android) ready to start after Phase 2 milestones
  - Phase 4 (Content Library) ready to start after Phase 3 milestones
  - Phase 5 (Home-Server optional) ready to start after Phase 4

## Git State
- **Branch**: master
- **Remote**: origin (https://github.com/adiz777/Atlas.git)
- **Last commit before this session**: 7bffce8 — "T103: API Versioning and Contract Design"
- **Working tree**: see `git status` — T104/T105 work is staged for commit in this session
- **Up to date**: the T104/T105 work is **not yet pushed** until the commit in this session lands

## What Exists Now (Phase 1 code)

```
atlas/
  __init__.py
  core/
    __init__.py
    app.py                 # application factory, CORS opt-in, /api-versions
    config.py              # Settings, get_settings(), fail-safe production startup
    api/
      versioning.py        # contract standards + compatibility policy
      v1/health.py
      v2/health.py
    db/
      base.py              # engine, session dependency, FTS5 setup
      models.py            # Content, User, RoleAssignment, ApiKey, RevokedToken
    security/
      __init__.py
      schemas.py           # request/response wire contracts
      dependencies.py      # JWT issue/verify, revocation, API keys, with_scopes
      auth_routes.py       # /auth/* endpoints
    services/
      __init__.py          # empty — service layer is T106
migrations/
  env.py                   # env-aware Alembic environment
  versions/47f279b1d2cb_initial_schema.py
tests/
  conftest.py, test_health.py, test_auth.py, test_api_keys.py,
  test_fts5.py, test_migrations.py, test_config.py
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

## Verification Snapshot (T105)
| Gate | Command | Result |
|------|---------|--------|
| Tests + coverage | `pytest --cov=atlas` | **105 passed**, 91.03% coverage (threshold 70%) |
| Lint | `ruff check .` | All checks passed |
| Format | `ruff format --check .` | 42 files already formatted |
| Types | `mypy atlas tests` | Success: no issues found in 25 source files |
| Security | `bandit -c pyproject.toml -r atlas -q` | Exit 0, no issues |
| Migrations | `alembic upgrade head` → `downgrade base` → `upgrade head` | Clean round trip, head `47f279b1d2cb` |

## Agent Memory Files
- `.agent-memory/CURRENT_STATE.md` — this file ✓
- `.agent-memory/NEXT_ACTION.md` — ✅ Updated for T106
- `.agent-memory/KNOWN_ISSUES.md` — ✅ Updated with the T105 audit findings and resolutions
- `CHECKPOINTS/` — ✅ checkpoint-T105-2026-12-11.md created
- `HANDOFFS/opencode/` — ✅ handoff report for T105

## Next Autonomous Task
- **T106**: Content Service Layer and Content CRUD API
  - Extract `atlas/core/services/content.py` so business logic leaves the API layer
  - Deliver versioned CRUD endpoints under `/api/v1/content` and `/api/v2/content`
  - Pagination, filtering and sorting per `atlas/core/api/versioning.py`
  - FTS5-backed search endpoint
  - ROADMAP Phase 1 milestone M4

## Author
Lead Architect / OpenCode Agent Session

## Date
2026-12-11
