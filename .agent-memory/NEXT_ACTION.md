# Project ATLAS - Next Action

## Current Task: T202 - React + TypeScript UI Component Library (Phase 2 - Desktop)

### Objective

T201 delivered the desktop scaffold: the Tauri 2 shell, the secure Rust-side
IPC boundary, the shared API contract package and the start-up integrity sweep
wired into the launch sequence. ROADMAP Phase 2 milestone M1 ("Tauri app builds
and runs on developer machine") passes.

T202 delivers the **UI component library** and the content-pack screens that
consume it. The core engine already exposes everything the screens need:

- `GET /api/v1/content-packs` — the catalogue, paginated and filterable
- `GET /api/v1/content-packs/{pack_id}` — one pack, with its licence,
  attribution and sizes
- `POST /api/v1/content-packs/{pack_id}/confirm` — the explicit user gate
- `POST /api/v1/content-packs/{pack_id}/defer` — postpone the decision
- `POST /api/v1/content-packs/{pack_id}/install` — download, verify, install
- `GET /api/v1/content-packs/status` — installed and out-of-date
- `GET /api/v1/content-packs/{pack_id}/update-plan` — the dependency-aware plan
- `GET /api/v1/content-packs/cuisines` and
  `PUT /api/v1/content-packs/cuisines/{cuisine}` — the preference surface

T202 is therefore mostly a **front-end** task: a reusable component set, the
pack discovery and browse screen, the download confirmation modal with the size
display, the pack list with licence and attribution, and the settings page for
the per-cuisine preferences.

T202 is **not** the state-management task — the TanStack Query layer, the
offline cache and the persistence strategies are T203. T202 leaves a clean
seam for them: the components receive their data through props and call the
IPC bridge through the existing `desktop/src/lib/ipc.ts` module.

### Files to Inspect First
1. `.agent-memory/CURRENT_STATE.md` — confirm current project state
2. `TASK_QUEUE.md` — confirm the Phase 2 task list and T202's acceptance criteria
3. `ROADMAP.md` — the "PHASE 2: Desktop Application" section, its objectives,
   milestones M1-M5 and its exit criteria
4. `ARCHITECTURE.md` — the "Desktop Client as Implemented (T201)" section and the
   "Content-Pack Surface as Implemented (T107 + T108)" endpoint table
5. `AGENTS.md` — the "Desktop Layout and Toolchain (T201)" section
6. `desktop/src/App.tsx` and `desktop/src/hooks/useDesktopBackend.ts` — the
   shell and the launch sequence T201 left behind
7. `desktop/src/lib/ipc.ts` — the typed Tauri command bridge the new commands
   extend
8. `desktop/src/components/` — the four T201 panels and their styling conventions
9. `packages/api-contracts/src/index.ts` — the shared types the screens bind to
10. `atlas/core/api/content_packs.py` — the exact request and response shapes

### Planned Files to Create/Modify
| File | Change |
|------|--------|
| `desktop/src-tauri/src/commands.rs` | **Modify** — add the narrow commands the new screens need (list packs, read one pack, confirm, defer, install, remove, set the cuisine preference). Each one must stay a named operation with no free-form URL, path or route |
| `desktop/src-tauri/src/core_client.rs` | **Modify** — extend the route allow-list and the response types for the new routes |
| `desktop/src/lib/ipc.ts` | **Modify** — the typed bridge for the new commands |
| `desktop/src/components/` | **Create** — the reusable component library: the design tokens, the primitives (Button, Card, Badge, Spinner, EmptyState, ErrorState) and the domain components (PackCard, PackGrid, SizeLabel, LicenceBadge, ConfirmationDialog, CuisineToggle) |
| `desktop/src/screens/` | **Create** — the pack discovery screen, the pack detail screen, the settings screen and the app shell with navigation |
| `desktop/src/styles.css` | **Modify** — the token layer and the layout primitives |
| `desktop/src/**/*.test.tsx` | **Create** — the Vitest coverage for the new components and screens |

### Acceptance Criteria (from ROADMAP.md Phase 2 and TASK_QUEUE.md)
- The front end is React 19 + TypeScript with strict typing and the project
  formatting/lint rules ✓
- A reusable component library exists and is used by the screens — not
  one-off markup duplicated per screen
- The content-pack discovery UI renders the real catalogue from the core engine
  (ROADMAP Phase 2 milestone M2)
- The download confirmation modal appears before any download and shows both the
  estimated size and the actual size once installed (ROADMAP Phase 2 milestone
  M3)
- The explicit user gate is preserved: no download begins without a confirmed
  request, and the confirmation belongs to the requesting user
- The pack list shows the licence identifier and the attribution text
- The settings page toggles the per-cuisine preference through
  `PUT /content-packs/cuisines/{cuisine}`
- The IPC boundary stays narrow: the new commands accept no URL, path, route or
  shell fragment, and the route allow-list in Rust remains the only way to
  reach the engine
- Accessibility: the modal traps focus, closes on Escape, the controls are
  keyboard reachable and the interactive elements have accessible names
- Every quality gate green: `npm run lint`, `npm run typecheck`, `npm test`,
  `npm run build`, `cargo fmt --check`, `cargo clippy -- -D warnings`,
  `cargo test`; the Python gates stay green and the test count does not drop
- No new paid service, no large binary asset and no credential committed

### Exact Next Commands
```powershell
cd D:\Atlas
git pull --ff-only origin master        # confirm the T201 commit landed
git status                              # expect a clean tree
npm ci                                 # reproducible workspace install
python -m pytest -q                     # expect 322 passed
```

### Verification Commands (at the end of the task)
```powershell
python -m pytest -q --cov=atlas
ruff check .
ruff format --check .
python -m mypy atlas tests
python -m bandit -c pyproject.toml -r atlas -q
npm run lint
npm run typecheck
npm test
npm run build
$env:PATH = "$env:USERPROFILE\.cargo\bin;$env:PATH"
cargo fmt --manifest-path desktop/src-tauri/Cargo.toml --check
cargo clippy --manifest-path desktop/src-tauri/Cargo.toml --all-targets -- -D warnings
cargo test --manifest-path desktop/src-tauri/Cargo.toml
```

### Expected Outcome
- The desktop application shows the real content-pack catalogue from the local
  core engine
- A download cannot begin without the user confirming it, and the modal states
  the size cost before the user confirms
- The component library is reused across the screens rather than duplicated
- The IPC boundary is still an explicit allowlist of named operations
- Every quality gate green; the core-engine test count stays at or above 322
- `TASK_QUEUE.md`, `PROJECT_STATUS.md`, `DECISIONS.md`, `ARCHITECTURE.md`,
  `ROADMAP.md`, `.agent-memory/*`, `CHECKPOINTS/` and `HANDOFFS/opencode/` updated;
  commit pushed to `master` and the remote commit verified

### Anticipated Blockers
- **The catalogue needs a credential.** The content-pack routes are
  authenticated, so the new screens need the API key. T201 already resolves it
  in Rust (D034) and the authenticated commands report a missing credential
  themselves — the screens must render that state rather than hang
- **The pack source is local-only.** With `ATLAS_CONTENT_PACK_SOURCE` unset,
  every download is refused with `ERR_PACK_SOURCE_UNAVAILABLE` (D026). The UI
  must show that clearly instead of presenting a broken download; the operator
  stages the archive in a local mirror
- **The style system.** The roadmap mentions StyleSeed-conforming components and
  `@styleseed/tsconfig` (or equivalent). Evaluate the dependency before adding
  it — if it is not available as a free, permissively licensed package, build
  the token layer in the project instead
- **No route may be added to the client without adding it to the Rust
  allow-list first.** The allow-list is the security boundary; a route that is
  reachable from the webview but missing from Rust is a bug, and a route that is
  in Rust but not published in the shared contract is a drift failure

### Author
Lead Architect / OpenCode Agent Session

### Date
2026-12-11
