# Project ATLAS - Next Action

## Current Task: T203 - Offline-First State Management (Phase 2 - Desktop)

### Objective

T202 delivered the desktop front end: the component library, the pack discovery
and browse screen, the download confirmation modal with the size display, the
pack list with licence and attribution, and the settings page for the per-cuisine
preferences. ROADMAP Phase 2 milestone M2 ("React content-pack discovery UI
renders") and milestone M3 ("Download confirmation modal appears with size
display") pass, and milestones M4 and M5 pass because the desktop client
surfaces the core engine's integrity sweep and its rollback result.

T203 is the **state-management** task. It replaces T202's hand-rolled loaders
with a real query layer and makes the client work when the core engine cannot
be reached:

- **TanStack Query (React Query V5)** for the server state — caching,
  deduplication, request identity, stale-while-revalidate and the retry policy
- a **local cache that survives a restart**, so the catalogue and the pack
  details are readable while the engine is down
- **opt-in local persistence** for the user's preferences
- the **cache strategies** the offline-first principle requires: what is
  cached, for how long, and what happens when a request fails and there is
  nothing cached

T203 is **not** a rewrite of the screens. The components take their data
through props and call the IPC bridge through `desktop/src/lib/ipc.ts`; that
seam is deliberate (D040) and T203 works behind it.

### The constraints that matter

1. **The query layer must not widen the IPC boundary.** Every query goes
   through the existing typed bridge in `desktop/src/lib/ipc.ts`, so it
   reaches the engine through the Rust route allow-list exactly as T202's
   loaders do. A `fetch()` against the engine from the webview would bypass
   the allow-list and the credential boundary — it must not appear.
2. **Nothing may download automatically.** The Phase 2 exit criterion is
   "download workflow fully user-initiated (no auto-download)". A query that
   refetches the catalogue is fine; a query or a cache rule that starts an
   install is not. `packInstall` stays reachable only through the
   `ConfirmationDialog`'s confirm action.
3. **The cache is a cache, not a source of truth.** The core engine owns the
   catalogue, the lifecycle and the preferences. A cached page is what the
   client showed last; it is labelled as such in the UI.
4. **Preference persistence is opt-in.** The roadmap says "Local storage for
   user preferences (opt-in only)". Nothing is written to the local store
   until the user asks for it.

### Files to Inspect First
1. `.agent-memory/CURRENT_STATE.md` — confirm current project state
2. `TASK_QUEUE.md` — confirm the Phase 2 task list and T203's acceptance criteria
3. `ROADMAP.md` — the "PHASE 2: Desktop Application" section, its state-management
   objective, its dependencies and its exit criteria
4. `ARCHITECTURE.md` — the "Desktop Front End as Implemented (T202)" section, the
   component library table, the download-gate description and the request-identity
   description
5. `AGENTS.md` — the "Desktop Layout and Toolchain (T201)" section
6. `desktop/src/hooks/useContentPackCatalogue.ts` and
   `desktop/src/hooks/usePackDetail.ts` — the loaders T203 replaces
7. `desktop/src/lib/ipc.ts` — the typed bridge every query must use
8. `desktop/src/screens/DiscoveryScreen.tsx` and
   `desktop/src/screens/SettingsScreen.tsx` — the consumers
9. `desktop/src/components/ErrorState.tsx` and
   `desktop/src/components/EmptyState.tsx` — the states an offline cache changes
10. `packages/api-contracts/src/index.ts` — the shared types the queries bind to

### Planned Files to Create/Modify
| File | Change |
|------|--------|
| `package.json` / `packages/api-contracts/package.json` | **Modify** — add `@tanstack/react-query` (and the persistence packages, if the evaluation justifies them). Evaluate maintenance, licence, security, bundle size and platform support before adding; record the evaluation in `DECISIONS.md` |
| `desktop/src/lib/queryClient.ts` | **Create** — the query client, its defaults (stale time, gc time, retry policy) and the persistence wiring |
| `desktop/src/lib/persist.ts` | **Create** — the opt-in local store: what is persisted, the key prefix, the version and the opt-out path |
| `desktop/src/hooks/useContentPackCatalogue.ts` | **Modify** — replace the hand-rolled loader with a query hook behind the same props |
| `desktop/src/hooks/usePackDetail.ts` | **Modify** — as above |
| `desktop/src/main.tsx` | **Modify** — mount the `QueryClientProvider` |
| `desktop/src/components/ErrorState.tsx` | **Modify** — distinguish "the request failed" from "the request failed and this is the last known good data" |
| `desktop/src/screens/DiscoveryScreen.tsx`, `SettingsScreen.tsx` | **Modify** — consume the query results; keep the explicit download gate and the optimistic preference write |
| `desktop/src/**/*.test.tsx` | **Modify/Create** — the Vitest coverage for the query client, the persistence opt-in and the offline behaviour |

### Acceptance Criteria (from ROADMAP.md Phase 2 and TASK_QUEUE.md)
- The front end remains React 19 + TypeScript with strict typing and the
  project formatting/lint rules
- TanStack Query owns the server state: the catalogue, the pack detail, the
  pack status and the cuisine preferences are all queries, and the T202
  hand-rolled loaders are gone rather than duplicated
- Every query reaches the core engine through `desktop/src/lib/ipc.ts` — there
  is no direct `fetch` to the engine from the webview, and the Rust route
  allow-list remains the only way through
- The cache survives a restart: the catalogue and the pack details are
  readable with the engine unreachable, and the UI says the data is the last
  known good copy rather than presenting it as live
- The preference persistence is **opt-in**: nothing is written to the local
  store until the user enables it, the choice itself is visible in the
  settings, and turning it off clears what was stored
- No download ever starts without the explicit user gate — the confirmation
  dialog remains the only path to `packConfirm` → `packInstall`
- The offline states are explicit: a missing credential, an unreachable
  engine and a failed request each render their own message
- Every quality gate green: `npm run lint`, `npm run typecheck`, `npm test`,
  `npm run build`, `cargo fmt --check`, `cargo clippy -- -D warnings`,
  `cargo test`; the Python gates stay green and the test count does not drop
  below 322
- No new paid service, no large binary asset and no credential committed; any
  new dependency is evaluated and recorded first

### Exact Next Commands
```powershell
cd D:\Atlas
git pull --ff-only origin master        # confirm the T202 commit landed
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
- The desktop application reads the content-pack catalogue through a query
  layer that caches, deduplicates and revalidates
- The catalogue and the pack details are readable while the core engine is
  unreachable, and the interface says so
- The user's preferences are stored locally only when the user asks for it
- A download still cannot begin without the user confirming it
- Every quality gate green; the core-engine test count stays at or above 322
- `TASK_QUEUE.md`, `PROJECT_STATUS.md`, `DECISIONS.md`, `ARCHITECTURE.md`,
  `ROADMAP.md`, `.agent-memory/*`, `CHECKPOINTS/` and `HANDOFFS/opencode/` updated;
  commit pushed to `master` and the remote commit verified

### Anticipated Blockers
- **The dependency evaluation is mandatory.** `@tanstack/react-query` is a new
  dependency in a project that currently has none for the front end. Check its
  maintenance, licence, transitive dependencies and bundle cost, and record the
  result in `DECISIONS.md` before it is added
- **Persistence has a storage choice.** The roadmap says "local storage", and
  the WebView provides it, but the catalogue can be larger than the local
  storage budget. Decide what is persisted, bound the size, and make the
  persistence version-aware so a schema change discards the old cache rather
  than misreading it
- **A cache must not become a download.** The query layer must not treat the
  catalogue or the pack detail as an instruction to install anything. The
  confirmation gate is checked in the engine, and the UI must not undermine it
- **The Rust allow-list is the security boundary.** No route may be added to
  the client without adding it to the Rust allow-list first, and a route that
  is in Rust but not published in the shared contract is a drift failure
- **The offline path is easy to over-claim.** A cached catalogue is the last
  known good copy, not the current state. The UI must say which one it is
  showing; the Phase 2 exit criterion is about honesty as much as about
  caching

### Author
Lead Architect / OpenCode Agent Session

### Date
2026-12-11
