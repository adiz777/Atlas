# Project ATLAS - Next Action

## Current Task: T108 - Content-Pack Update Detection and Startup Integrity Verification

### Objective
Close the remaining Phase 1 gaps in the content-pack lifecycle. T107 delivered the
download, verification and atomic-install machinery; `ARCHITECTURE.md` also specifies
two things that are not implemented yet:

1. **Content Pack Update Workflow, steps 1-2** — "On app start, scan for newer pack
   versions (compare `version` field)" and "Prompt: Show user: *Update available for
   [Pack Name]: [current] → [new]. Download? [X] MB*".
2. **Integrity Verification Protocol, frequency** — "On every app start-up, each
   installed pack's hash is re-verified".

T108 adds both, plus the dependency-aware update ordering and the per-cuisine
enable/disable the "Per-Cuisine Content Pack Organization" section describes.

### Files to Inspect First
1. `.agent-memory/CURRENT_STATE.md` — confirm current project state
2. `TASK_QUEUE.md` — confirm T108 status and acceptance criteria
3. `atlas/core/services/content_packs.py` — the service layer to extend; note
   `register_pack` (refreshes the offered manifest while keeping the installed
   version), `ALLOWED_TRANSITIONS`, `verify_installed`, `_restore` and the
   `_InstallSnapshot` rollback machinery
4. `atlas/core/db/models.py` — the `ContentPack` table, especially `version`,
   `installed_version`, `state` and `install_path`
5. `atlas/core/api/content_packs.py` — the shared router and the wire schemas
6. `atlas/core/api/versioning.py` — contract standards (pagination, error format)
7. `atlas/core/api/errors.py` — the contract error envelope and `ApiError`
8. `atlas/core/app.py` — the application factory and the router registration
9. `ARCHITECTURE.md` — the "Content Pack Update Workflow" and the "Integrity
   Verification Protocol" sections
10. `tests/test_content_packs.py` — the service/API test split to mirror

### Planned Files to Create/Modify
| File | Change |
|------|--------|
| `atlas/core/services/content_packs.py` | **Modify** — version comparison, update-candidate detection, dependency-aware update plan, the startup verification sweep and the per-cuisine enable/disable |
| `atlas/core/db/models.py` | **Modify** — add the `enabled` flag (and its migration) if the enable/disable state is persisted on the pack row |
| `atlas/core/api/content_packs.py` | **Modify** — the update-candidate and status endpoints, and the enable/disable endpoint |
| `atlas/core/services/__init__.py` | **Modify** — export the new service functions |
| `migrations/versions/<rev>_content_pack_updates.py` | **Create** — additive migration for the new column(s), with a working downgrade |
| `tests/test_content_packs.py` | **Modify** — extend with the update-detection, dependency-plan, startup-verification and enable/disable tests |

### Acceptance Criteria (from TASK_QUEUE.md)
- Version comparison against the installed version, so an offered manifest newer than
  `installed_version` is reported as an update candidate rather than silently
  overwriting the installed record
- A dependency-aware update plan: the packs a candidate depends on are listed and
  ordered, and a dependency that is not installed is surfaced rather than downloaded
  implicitly
- Startup verification of every installed pack, executed through the existing
  rollback path so a corrupted pack is removed and the failure logged with pack ID,
  expected hash, actual hash and timestamp
- Startup verification is idempotent and offline — it never reaches out to a network
  source
- The update candidate is offered through the same confirmation gate as a first-time
  download: no update begins without a confirmed request
- Per-cuisine enable/disable persisted and honoured by the listing endpoint
- A read-only "what is out of date / what is installed" surface for the desktop and
  Android clients
- Full suite, lint, type and security gates green

### Exact Next Commands
```powershell
cd D:\Atlas
git pull --ff-only origin master        # confirm the T107 commit landed
git status                              # expect a clean tree
python -m pytest -q                     # expect 251 passed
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
python -m alembic downgrade -1
python -m alembic upgrade head
python -m alembic current
Remove-Item -Force -ErrorAction SilentlyContinue "$env:TEMP\atlas-migration-check.db"
```

### Expected Outcome
- An update candidate is detectable and reportable without downloading anything
- A dependency-aware plan lists what has to happen and in which order
- The startup sweep re-verifies every installed pack offline and rolls back the
  corrupted ones through the existing path
- An update still needs an explicit confirmation before a single byte is fetched
- The listing endpoint honours the persisted enable/disable state
- Every quality gate green; test count strictly greater than 251
- `TASK_QUEUE.md`, `PROJECT_STATUS.md`, `DECISIONS.md`, `ARCHITECTURE.md`,
  `ROADMAP.md`, `.agent-memory/*`, `CHECKPOINTS/` and `HANDOFFS/opencode/` updated;
  commit pushed to `master` and the remote commit verified

### Anticipated Blockers
- **Version comparison**: the offered `version` and the installed `installed_version`
  are SemVer, so the comparison needs a real SemVer ordering — a lexicographic
  comparison would treat `1.10.0` as older than `1.9.0`. Decide whether to parse
  SemVer in the service layer or to compare the numeric components directly, and
  record the choice.
- **Schema change**: persisting the enable/disable state needs an additive Alembic
  migration. Keep it additive and give the downgrade a working path, as T107 did.
- **Startup hook**: the engine has no start-up lifecycle hook today. Decide whether
  the sweep is an explicit service call the desktop app invokes, or an application
  startup event — and record the choice, because an automatic sweep at import time
  would make the service layer depend on FastAPI and break D023.
- **Network boundary**: the approval rules forbid downloading large datasets and
  unapproved assets. The sweep must be entirely local — it re-hashes the installed
  archive and never touches a source.
- **Idempotence**: the sweep must be safe to run on every start-up and must not
  re-rollback an already rolled-back pack.

### Author
Lead Architect / OpenCode Agent Session

### Date
2026-12-11
