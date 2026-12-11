# Project ATLAS - Next Action

## Current Task: T201 - Tauri 2 Project Scaffold (Phase 2 - Desktop)

### Objective

Phase 2 begins. The core engine is complete (T101-T108), so every Phase 1
milestone M1-M4 passes and the go/no-go gate to Phase 2 is open.

T201 delivers the scaffold of the desktop application: a Tauri 2 shell with the
Rust and TypeScript configuration the agreed technical baseline specifies, a
development workflow that runs against the local core engine, and the shared
API contract types that the desktop and Android clients both consume.

The scaffold is a shell, not a feature build: it must build, it must start, and
it must talk to the core engine. The pack discovery UI, the download
confirmation modal and the settings page are T202 and later.

### Files to Inspect First
1. `.agent-memory/CURRENT_STATE.md` — confirm current project state
2. `TASK_QUEUE.md` — confirm the Phase 2 task list and T201's acceptance criteria
3. `ROADMAP.md` — the "PHASE 2: Desktop Application (Tauri 2 + React)" section,
   its objectives, milestones M1-M5 and its exit criteria
4. `ARCHITECTURE.md` — the "Map Integration", "AI Integration" and "Testing
   Strategy" sections, plus the implemented content-pack API surface the
   desktop client consumes
5. `AGENTS.md` — the agreed technical baseline (Tauri 2, React, TypeScript) and
   the approval boundaries
6. `atlas/core/app.py` — the application factory the desktop client talks to
7. `atlas/core/api/content_packs.py` — the status, update-plan, cuisine and
   startup-verification endpoints the desktop client needs
8. `atlas/core/api/versioning.py` — the contract standards the client types
   must mirror

### Planned Files to Create/Modify
| File | Change |
|------|--------|
| `desktop/` (or the path T201 settles on) | **Create** — the Tauri 2 application: Rust crate, Vite + React + TypeScript front end, Tauri configuration |
| `packages/` | **Create** — the shared API contract types (generated from, or mirroring, the core engine's OpenAPI schema) so the desktop and Android clients use one contract |
| `.github/workflows/ci.yml` | **Modify** — add the desktop build/lint job, which the roadmap defers until a `package.json` exists |
| `AGENTS.md` | **Modify** — record the desktop directory layout and the toolchain the agents must use |

### Acceptance Criteria (from ROADMAP.md Phase 2 and TASK_QUEUE.md)
- The Tauri 2 application builds and runs on the developer machine
- The front end is React + TypeScript with strict typing and the project
  formatting/lint rules
- Secure IPC: shell commands are invoked with an explicit argument allowlist and
  environment variables are passed explicitly, never through a shell string
- The desktop app talks to the local core engine over the versioned API on
  localhost, with authentication handled
- The start-up integrity sweep is invoked by the desktop client on launch, via
  `POST /api/v1/content-packs/startup-verification` or by calling the service
  in-process
- The shared API contract types are published in a way the Android client can
  consume
- No new paid service, no large binary asset and no credential committed

### Exact Next Commands
```powershell
cd D:\Atlas
git pull --ff-only origin master        # confirm the T108 commit landed
git status                              # expect a clean tree
python -m pytest -q                     # expect 313 passed
```

### Verification Commands (at the end of the task)
```powershell
python -m pytest -q --cov=atlas
ruff check .
ruff format --check .
python -m mypy atlas tests
python -m bandit -c pyproject.toml -r atlas -q
# Desktop gates, once the scaffold exists:
npm --prefix desktop run lint
npm --prefix desktop run build
npm --prefix desktop run test
cargo fmt --manifest-path desktop/src-tauri/Cargo.toml --check
cargo clippy --manifest-path desktop/src-tauri/Cargo.toml -- -D warnings
```

### Expected Outcome
- The desktop application builds and starts
- It reaches the local core engine and renders a real response from it
- The IPC boundary is an explicit allowlist, not a shell
- The contract types the desktop and Android clients share are in one place
- Every quality gate green; the core-engine test count stays at or above 313
- `TASK_QUEUE.md`, `PROJECT_STATUS.md`, `DECISIONS.md`, `ARCHITECTURE.md`,
  `ROADMAP.md`, `.agent-memory/*`, `CHECKPOINTS/` and `HANDOFFS/opencode/` updated;
  commit pushed to `master` and the remote commit verified

### Anticipated Blockers
- **Toolchain availability**: Tauri 2 needs Rust, the Tauri CLI and a
  WebView toolchain. Check what is installed before planning the work; if the
  toolchain is missing, that is an environment blocker, not a design one, and it
  must be reported rather than worked around with a substitute stack
- **Network access**: `npm install` and `cargo fetch` reach the network. That is
  normal dependency resolution, not a content download, but it should be
  confirmed against the approval boundaries and the resulting lockfiles committed
- **Binary assets**: Tauri pulls platform WebView tooling at build time. No
  prebuilt binaries should be committed to the repository
- **Directory layout**: the agreed baseline lists `tauri/` as a suggested
  location and the roadmap says `atlas/tauri/`. Settle on one path in T201 and
  record it, rather than carrying both
- **Auth on localhost**: the core engine requires authentication on the
  versioned routes. The desktop client needs a credential strategy that does not
  write a secret into the repository — record the choice as a decision

### Author
Lead Architect / OpenCode Agent Session

### Date
2026-12-11
