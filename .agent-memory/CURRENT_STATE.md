# Project ATLAS - Current State

## Phase Status
- **Phase 0**: COMPLETE — All tasks T001-T006 finished
  - T001: Research Project NOMAD — COMPLETED
  - T002: Audit content sources, licences, attribution and offline redistribution permissions — COMPLETED
  - T003: Design modular Content-Pack and Download-Management System — COMPLETED
  - T004: Prepare full Implementation Roadmap — COMPLETED
  - T005: Persistent agent memory, checkpoints, handoffs — COMPLETED
  - T006: CI/CD baseline — COMPLETED (superseded by T105; see T105 below)

- **Phase 1 (Core Engine)**: IN_PROGRESS — T101-T107 complete, T108 next
  - T101: Python FastAPI Core Engine Scaffold — COMPLETE
  - T102: SQLite with FTS5 Database Schema — COMPLETE
  - T103: API Versioning and Contract Design — COMPLETE
  - T104: Authentication and Authorization Model — COMPLETE
  - T105: Production-Grade JWT Authentication and Repository Hardening — COMPLETE
  - T106: Content Service Layer and Content CRUD API — COMPLETE
  - T107: Content-Pack Manifest and Download Orchestration with Integrity Verification — COMPLETE
  - T108: Content-Pack Update Detection and Startup Integrity Verification — PLANNED

- **Phase 2–5**: PENDING
  - ROADMAP Phase 1 milestone M4 ("Basic content-pack CRUD API endpoints operational")
    now passes; Phase 2 (Desktop Tauri 2) is unblocked and follows T108
  - Phase 3 (Android) ready to start after Phase 2 milestones
  - Phase 4 (Content Library) ready to start after Phase 3 milestones
  - Phase 5 (Home-Server optional) ready to start after Phase 4

## Git State
- **Branch**: master
- **Remote**: origin (https://github.com/adiz777/Atlas.git)
- **Last commit**: `4c116d9` — "docs: record T106 commit and verified push state"
  (the T107 feature commit follows; see `CHECKPOINTS/checkpoint-T107-2026-12-11.md`)
- **Up to date**: the T107 work is committed and pushed in the same session as
  this document — see the checkpoint and handoff for the verified commit SHA
- **Working tree**: clean at the time of writing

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
      content_packs.py     # shared content-pack router (v1/v2) + wire schemas
      versioning.py        # contract standards + compatibility policy
      v1/
        __init__.py
        health.py
        content.py          # router = build_content_router("v1")
        content_packs.py    # router = build_content_packs_router("v1")
      v2/
        __init__.py
        health.py
        content.py          # router = build_content_router("v2", include_extras=True)
        content_packs.py    # router = build_content_packs_router("v2", include_extras=True)
    db/
      base.py              # engine, session dependency, FTS5 setup
      models.py            # Content, User, RoleAssignment, ApiKey, RevokedToken, ContentPack
    security/
      __init__.py
      schemas.py           # request/response wire contracts
      dependencies.py      # JWT issue/verify, revocation, API keys, with_scopes
      auth_routes.py       # /auth/* endpoints
    services/
      __init__.py          # exports the content and content-pack service interfaces
      content.py           # persistence, validation, tags, pagination, FTS5 search
      content_packs.py     # manifest validation, licences, state machine, orchestrator
      pagination.py        # shared Page[T] dataclass
migrations/
  env.py                   # env-aware Alembic environment
  versions/47f279b1d2cb_initial_schema.py
  versions/c4a8f2e1b7d3_content_packs.py
tests/
  conftest.py, test_health.py, test_auth.py, test_api_keys.py,
  test_fts5.py, test_migrations.py, test_config.py, test_content.py,
  test_content_packs.py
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

## Content-Pack Surface: Current Reality (T107)

- `atlas/core/services/content_packs.py` owns the whole pack lifecycle and imports
  **no FastAPI** (D023): manifest validation, licence assessment, the state machine,
  the transport boundary and the atomic install
- Manifests are validated against the `ARCHITECTURE.md` format; unknown or malformed
  fields are collected and reported together rather than one at a time
- Licence identifiers resolve against a curated SPDX set (D025); the underscore
  spelling (`CC_BY_4.0`, from `ROADMAP.md`) and the hyphen spelling (`CC-BY-4.0`, from
  `ARCHITECTURE.md`) both work, and deprecated identifiers are canonicalised
- The lifecycle states are `discovered`, `deferred`, `confirmed`, `downloading`,
  `paused`, `verifying`, `installed`, `failed`, `corrupted`, `cancelled`, `removed`.
  The legal transitions are declared once in `ALLOWED_TRANSITIONS`
- `state` describes the lifecycle of the current **request**; the physical presence is
  `install_path` / `installed_version` (D027). An update re-enters the confirmation
  gate: `installed → confirmed`
- The confirmation gate lives in the service layer — the pack must be `confirmed` **and**
  confirmed by the requesting user, so a second client cannot install on someone
  else's confirmation
- The install is atomic: download → SHA-256 verify → extract → stage → swap. The
  previous installation is moved aside and restored on any failure, so a corrupted
  pack is never half-installed and a good installation survives a failed update
- Zip-slip, symlink and oversized-member guards refuse an unsafe archive before
  anything is written to the install root
- The transport is opt-in and local-only: `ATLAS_CONTENT_PACK_SOURCE` points at a
  mirror directory; with it unset every download is refused with
  `ERR_PACK_SOURCE_UNAVAILABLE` (D026). The core engine ships no network transport
- Packs are installed under `content/packs/<pack_id>/` with the cuisine kept as
  metadata (D024); the licence metadata is written to
  `content/licenses/<pack_id>.json`
- The verified archive is kept as `pack.zip` beside the extracted data so the pack
  can be re-verified locally on every start-up, exactly as the integrity protocol
  requires
- One shared router serves v1 and v2; v2 adds `/content-packs/license-policy` only

## Verification Snapshot (T107)
| Gate | Command | Result |
|------|---------|--------|
| Tests + coverage | `pytest --cov=atlas` | **251 passed**, 90.71% coverage (threshold 70%) |
| Lint | `ruff check .` | All checks passed |
| Format | `ruff format --check .` | 60 files already formatted |
| Types | `mypy atlas tests` | Success: no issues found in 38 source files |
| Security | `bandit -c pyproject.toml -r atlas -q` | Exit 0, no issues |
| Migrations | `alembic upgrade head` → `downgrade -1` → `upgrade head` | Clean round trip, head `c4a8f2e1b7d3` |

## Agent Memory Files
- `.agent-memory/CURRENT_STATE.md` — this file ✓
- `.agent-memory/NEXT_ACTION.md` — ✅ Updated for T108
- `.agent-memory/KNOWN_ISSUES.md` — ✅ I01, I02 and I03 resolved by T106
- `CHECKPOINTS/` — ✅ checkpoint-T107-2026-12-11.md created
- `HANDOFFS/opencode/` — ✅ handoff report for T107

## Next Autonomous Task
- **T108**: Content-Pack Update Detection and Startup Integrity Verification
  - Version comparison against `installed_version` so a newer manifest is reported as
    an update candidate rather than silently overwriting the installed record
  - A dependency-aware update plan — missing dependencies are surfaced, never
    downloaded implicitly
  - Startup verification of every installed pack, through the existing rollback path,
    offline and idempotent
  - The update candidate is offered through the same confirmation gate as a
    first-time download
  - Per-cuisine enable/disable persisted and honoured by the listing endpoint
  - A read-only "what is out of date / what is installed" surface for the clients

## Author
Lead Architect / OpenCode Agent Session

## Date
2026-12-11
