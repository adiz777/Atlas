# Project ATLAS - Next Action

## Current Task: T106 - Content Service Layer and Content CRUD API

### Objective
Extract the service layer from the API layer and deliver the first non-health CRUD
surface for ATLAS: content records backed by the SQLite FTS5 index. This is ROADMAP
Phase 1 milestone **M4** ("Basic content-pack CRUD API endpoints operational").

### Files to Inspect First
1. `.agent-memory/CURRENT_STATE.md` — confirm current project state
2. `TASK_QUEUE.md` — confirm T106 status and acceptance criteria
3. `atlas/core/app.py` — router registration pattern (`/api/v1`, `/api/v2` prefixes)
4. `atlas/core/api/versioning.py` — contract standards (pagination, filtering, sorting, error format)
5. `atlas/core/api/v1/health.py` and `atlas/core/api/v2/health.py` — existing router style
6. `atlas/core/db/base.py` — `get_session` dependency and FTS5 setup
7. `atlas/core/db/models.py` — `Content` model
8. `atlas/core/security/dependencies.py` — `get_current_user`, `with_scopes` for protected writes
9. `tests/conftest.py` — fixtures available to new tests
10. `tests/test_fts5.py` — existing FTS5 coverage to avoid duplicating it

### Planned Files to Create/Modify
| File | Change |
|------|--------|
| `atlas/core/services/content.py` | **Create** — content persistence + FTS5 search, no FastAPI imports |
| `atlas/core/services/__init__.py` | **Modify** — export the service interface |
| `atlas/core/api/v1/content.py` | **Create** — v1 CRUD router |
| `atlas/core/api/v2/content.py` | **Create** — v2 CRUD router |
| `atlas/core/api/v1/__init__.py`, `atlas/core/api/v2/__init__.py` | **Modify** — export the new routers |
| `atlas/core/app.py` | **Modify** — register the content routers |
| `tests/test_content.py` | **Create** — service + API tests |
| `migrations/versions/<rev>_*.py` | **Create only if the schema actually changes** — otherwise do not touch migrations |

### Acceptance Criteria (from TASK_QUEUE.md)
- Service layer owns content persistence and FTS5 search; API layer stays thin
- Versioned CRUD endpoints under `/api/v1/content` and `/api/v2/content`
- Pagination, filtering and sorting follow `atlas/core/api/versioning.py`
- Write operations require authentication; reads follow the documented policy
- FTS5 search endpoint backed by the `content_fts` virtual table and its sync triggers
- Alembic migration covers any schema change; migration history stays clean
- Service and API tests added; full suite, lint, type and security gates green

### Exact Next Commands
```powershell
cd D:\Atlas
git pull --ff-only origin master        # confirm the T105 commit landed
git status                              # expect a clean tree
python -m pytest -q                     # expect 105 passed
ruff check . ; ruff format --check . ; python -m mypy atlas tests
python -m bandit -c pyproject.toml -r atlas -q
```

### Verification Commands (at the end of the task)
```powershell
python -m pytest -q --cov=atlas --cov-report=term-missing
ruff check .
ruff format --check .
python -m mypy atlas tests
python -m bandit -c pyproject.toml -r atlas -q
$env:ATLAS_DATABASE_URL="sqlite:///$env:TEMP\atlas-migration-check.db"
python -m alembic upgrade head
python -m alembic downgrade base
python -m alembic upgrade head
Remove-Item -Force -ErrorAction SilentlyContinue "$env:TEMP\atlas-migration-check.db"
```

### Expected Outcome
- `/api/v1/content` and `/api/v2/content` serve list, get, create, update, delete and search
- Service logic is independently testable without an HTTP client
- Every quality gate green; test count strictly greater than 105
- `TASK_QUEUE.md`, `PROJECT_STATUS.md`, `.agent-memory/*`, `CHECKPOINTS/` and
  `HANDOFFS/opencode/` updated; commit pushed to `master` and the remote commit verified

### Anticipated Blockers
- **API contract drift**: the contract standards in `atlas/core/api/versioning.py` specify an
  error envelope (`{"error": {"code", "message"}}`) that FastAPI does not emit by default.
  Either add an exception handler in `atlas/core/app.py` or record the deviation in
  `DECISIONS.md` — do not silently diverge.
- **Write policy**: the roadmap does not state whether content reads are public. Default to
  requiring authentication for writes and allowing reads without auth, and record that in
  `PROJECT_STATUS.md` when the task closes.
- **FTS5 trigger ownership**: `content_fts` is created by both `db/base.py` (runtime) and the
  Alembic migration. T106 must not create a third owner.

### Author
Lead Architect / OpenCode Agent Session

### Date
2026-12-11
