# Project ATLAS - Next Action

## Current Task: T107 - Content-Pack Manifest and Download Orchestration with Integrity Verification

### Objective
Deliver the content-pack lifecycle in the core engine: the pack manifest model, a
user-gated download orchestrator, SHA-256 integrity verification and an atomic
install-with-rollback. This completes ROADMAP Phase 1 milestone **M4** by turning the
content CRUD surface (T106) into the pack surface that Phase 2 (desktop) and Phase 3
(Android) consume.

### Files to Inspect First
1. `.agent-memory/CURRENT_STATE.md` — confirm current project state
2. `TASK_QUEUE.md` — confirm T107 status and acceptance criteria
3. `atlas/core/services/content.py` — the service-layer pattern to follow (no FastAPI
   imports, typed domain errors carrying `status_code` + `code`)
4. `atlas/core/api/content.py` — the shared-router pattern (`build_content_router`) and
   the wire-schema style
5. `atlas/core/api/errors.py` — the contract error envelope and `ApiError`
6. `atlas/core/api/versioning.py` — contract standards (pagination, error format)
7. `atlas/core/db/base.py` — `get_session` dependency, engine and FTS5 bootstrap
8. `atlas/core/db/models.py` — `Content` model and the table conventions
9. `atlas/core/security/dependencies.py` — `with_scopes` for protected write routes
10. `ARCHITECTURE.md` — the pack manifest format, the 7-step download workflow, the
    integrity verification protocol and the rollback procedure
11. `ROADMAP.md` — the Content-Pack Manifest (JSON) appendix and the download workflow
12. `tests/conftest.py` — fixtures available to new tests
13. `tests/test_content.py` — the service/API test split to mirror

### Planned Files to Create/Modify
| File | Change |
|------|--------|
| `atlas/core/db/models.py` | **Modify** — add the `ContentPack` table (manifest metadata, state, hash, sizes) |
| `atlas/core/services/content_packs.py` | **Create** — manifest validation, download orchestration, SHA-256 verification, atomic install and rollback; no FastAPI imports |
| `atlas/core/services/__init__.py` | **Modify** — export the new service interface |
| `atlas/core/api/content_packs.py` | **Create** — shared router (list/get/confirm/download/status/remove) built once and mounted at v1 and v2 |
| `atlas/core/api/v1/content_packs.py`, `atlas/core/api/v2/content_packs.py` | **Create** — thin version bindings |
| `atlas/core/api/v1/__init__.py`, `atlas/core/api/v2/__init__.py` | **Modify** — export the new routers |
| `atlas/core/app.py` | **Modify** — register the content-pack routers |
| `migrations/versions/<rev>_content_packs.py` | **Create** — the `content_packs` table and its indexes |
| `tests/test_content_packs.py` | **Create** — manifest validation, integrity, install/rollback and API tests |

### Acceptance Criteria (from TASK_QUEUE.md)
- Pack manifest model validated against the `ARCHITECTURE.md` format, with licence
  identifiers checked against the SPDX list
- Download orchestration is transport-agnostic and testable against a local source — no
  network fetch of real packs in the test suite or by default at runtime
- Explicit user confirmation gate before any download: confirm, defer, pause/resume,
  retry, cancel and remove are representable states, and no download begins without a
  confirmed request
- SHA-256 verification of the downloaded archive against the manifest `hash`, with a
  tampered payload proven to fail verification by test
- Installation is atomic: a failed or corrupted pack is never half-installed, and
  rollback removes the partial state and restores the previous pack
- Downloaded and installed size are reported (`sizeEstimate` before, `sizeActual`
  after)
- Offline-first: a missing network source leaves already-installed packs fully usable
- Storage and licence metadata recorded per pack, with attribution surfaced for display
- Full suite, lint, type and security gates green; no large binary assets committed

### Exact Next Commands
```powershell
cd D:\Atlas
git pull --ff-only origin master        # confirm the T106 commit landed
git status                              # expect a clean tree
python -m pytest -q                     # expect 177 passed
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
python -m alembic current
Remove-Item -Force -ErrorAction SilentlyContinue "$env:TEMP\atlas-migration-check.db"
```

### Expected Outcome
- `/api/v1/content-packs` and `/api/v2/content-packs` expose the pack lifecycle:
  discover, inspect, confirm, download, status and remove
- A tampered archive fails SHA-256 verification and leaves no half-installed pack
- Download orchestration is exercised end-to-end against a local fixture source
- Every quality gate green; test count strictly greater than 177
- `TASK_QUEUE.md`, `PROJECT_STATUS.md`, `DECISIONS.md`, `ARCHITECTURE.md`,
  `ROADMAP.md`, `.agent-memory/*`, `CHECKPOINTS/` and `HANDOFFS/opencode/` updated;
  commit pushed to `master` and the remote commit verified

### Anticipated Blockers
- **Schema change**: T107 adds a `content_packs` table, so it *does* need an Alembic
  migration. Keep it additive and give the downgrade a working path.
- **Network boundary**: the approval rules forbid downloading large datasets and
  unapproved assets. The orchestrator must be transport-agnostic and the tests must
  run against a local fixture — do not fetch a real pack.
- **SPDX validation**: a full SPDX list is a large dependency. Either validate against
  a small curated set of licences ATLAS actually supports, or vendor a minimal list —
  do not add a heavyweight dependency without recording the decision.
- **State machine**: confirm / defer / pause / resume / retry / cancel / remove are
  seven states. Define the legal transitions once, in the service layer, and reject
  illegal transitions rather than letting them produce a corrupt pack directory.

### Author
Lead Architect / OpenCode Agent Session

### Date
2026-12-11
