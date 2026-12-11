# Project ATLAS - Implementation Roadmap (Phases 0–5)

## Overview
A comprehensive phased roadmap for the ATLAS offline-first platform, covering architecture, content management, desktop, Android, and optional home-server deployment. All Phase 0 decisions (D001-D012) are confirmed baselines. Items marked "assumed" require later validation.

---

## PHASE 0: Foundation (COMPLETE ✅)
**Duration**: ~2 weeks  
**Objective**: Establish project governance, architecture, licence compliance, and content-pack infrastructure.

### Deliverables
- ✅ AGENTS.md — Shared agent workflow and approval boundaries
- ✅ ARCHITECTURE.md — Modular monolith with versioned APIs
- ✅ DECISIONS.md — 12 architectural decisions (D001-D012)
- ✅ PROJECT_STATUS.md — Phase tracking and status
- ✅ TASK_QUEUE.md — Prioritized task queue (T001-T006)
- ✅ Git repository initialized and synchronized with GitHub adiz777/Atlas

### Acceptance Criteria
- All foundation files present, committed, and pushed to GitHub
- Phase 0 tasks T001-T003 complete (NOMAD research, licence audit, content-pack design)
- Agent workflow verified: both OpenCode and Antigravity follow shared-memory protocol

### Exit Criteria / Go-No-Gate
- All Phase 0 acceptance criteria met
- GitHub repo clean, no uncommitted secrets or large files
- Next phase (T004) roadmap can be drafted

---

## PHASE 1: Core Engine & API (T004+)
**Duration**: ~4 weeks  
**Objective**: Implement the Python FastAPI core engine with versioned APIs, database layer, and service foundation.

### Objectives & Deliverables
1. **Core Engine** (`atlas/core/`)
   - FastAPI application structure with modular routers
   - Pydantic/SQLModel model definitions for core entities
   - Dependency injection container
   - Configuration management (environment variables, secrets)
   - Basic health check and metrics endpoints

2. **Versioned API** (`atlas/core/api/`)
   - v1 API with base endpoints
   - API versioning strategy (URL path: `/api/v1/`)
   - OpenAPI 3.1 schema generation
   - Request validation and response modeling

3. **Database Layer** (`atlas/core/db/`)
   - SQLite with FTS5 integration
   - SQLAlchemy 2.0 model definitions
   - Migration tooling (Alembic)
   - Connection pooling and session management
   - Optional PostgreSQL driver ready (psycopg3)

4. **Services** (`atlas/core/services/`)
   - Content pack management service
   - Download orchestration service
   - Integrity verification service
   - License compliance service

5. **Testing Foundation**
   - pytest configuration and conftest
   - Unit tests for core models and services
   - Integration test database (SQLite in-memory)

### Module-by-Module Sequence
1. Core app factory and routing
2. Models and database initialization
3. API routers with versioning
4. Service layer extraction
5. Test suite expansion

### Desktop & Android Dependencies
- None (pure backend)
- API contract serves as source of truth for frontend types

### External Dependencies
- FastAPI + uvicorn
- SQLModel / SQLAlchemy 2.0
- Pydantic V2
- Alembic for migrations
- pytest for testing

### Effort Estimate
- **Person-weeks**: 4 (2 backend, 1 QA, 1 setup)
- **Risk**: Medium — SQLite FTS5 gotchas, migration tooling

### Risk Register & Mitigations
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| SQLite FTS5 relevance ranking issues | Medium | Medium | Prototype search queries early; document limitations |
| Alembic migration conflicts | Medium | High | Squash migrations; squash branches before merge |
| Pydantic V2 breaking changes | Low | High | Pin exact versions; test upgrade path separately |

### Testing, Security & Acceptance
- Unit tests: 80% coverage for core models
- Security: Input validation via Pydantic; no secrets in code
- Performance: SQLite under <100MB expected content base
- Acceptance: `GET /health` returns 200; DB migrations dry-run passes

### Milestones & Measurable Acceptance Criteria
- **M1**: Core FastAPI app runs with `uvicorn atlas.core.app:app --reload` ✓
- **M2**: API OpenAPI spec generated and valid ✓
- **M3**: SQLite schema created and FTS5 functional ✓
- **M4**: Basic content-pack CRUD API endpoints operational ✓ (T106 + T107 + T108)
- **Go/no-go**: All M1-M4 pass; proceed to Phase 2

### Phase 1 Task Status
| Task | Title | Status |
|------|-------|--------|
| T101 | Python FastAPI Core Engine Scaffold | ✅ COMPLETE |
| T102 | SQLite with FTS5 Database Schema | ✅ COMPLETE |
| T103 | API Versioning and Contract Design | ✅ COMPLETE |
| T104 | Authentication and Authorization Model | ✅ COMPLETE |
| T105 | Production-Grade JWT Authentication and Repository Hardening | ✅ COMPLETE |
| T106 | Content Service Layer and Content CRUD API | ✅ COMPLETE |
| T107 | Content-Pack Manifest and Download Orchestration with Integrity Verification | ✅ COMPLETE |
| T108 | Content-Pack Update Detection and Startup Integrity Verification | ✅ COMPLETE |

### Exit Criteria
- Core API operational with versioned endpoints
- Database layer functional with migration tooling
- Test suite passing on CI
- Authentication and authorization live and verified against the database
  (not a placeholder identity) — added after T105
- Content CRUD API operational with contract error envelope, pagination and FTS5
  search — added after T106
- Content-pack download orchestration with SHA-256 verification and rollback —
  added after T107
- Content-pack update detection, dependency-aware update planning and the
  offline start-up integrity sweep — added after T108

---

## PHASE 2: Desktop Application (Tauri 2 + React)
**Duration**: ~6 weeks  
**Objective**: Build the desktop Tauri 2 application with React + TypeScript, sharing core API contracts.

> **Layout correction (T201, D032).** The paths below originally read `atlas/tauri/`
> and `atlas/desktop/src/`. The application lives in `desktop/` at the repository
> root — the front end in `desktop/src/`, the Rust crate in `desktop/src-tauri/` —
> and the shared contract in `packages/api-contracts/`. The `atlas/` directory stays
> a pure Python package.

### Objectives & Deliverables
1. **Tauri 2 Backend** (`desktop/src-tauri/`) ✅
   - Tauri menu, tray, and window configuration
   - Secure IPC — the webview asks for fourteen named operations and nothing else;
     the Rust side holds the route allow-list. No `tauri-plugin-shell` dependency
     at all, and the capabilities grant only `core:default` (D035)
   - Credential storage integration (OS-native) — the API key is resolved in
     Rust from the environment first and the OS credential store second, and never
     crosses the IPC boundary (D034)
   - File picker and dialog APIs — deferred to T202/T203
   - Updater scaffolding (EAS/vercel-like pattern) — deferred
2. **React + TypeScript Frontend** (`desktop/src/`) ✅ (T202)
   - Global app shell with route layout ✅ — three views (Overview, Discover
     packs, Settings) behind a single shell (T202)
   - Content pack discovery and browse UI ✅ (T202 — the catalogue, its filters,
     its pagination and the per-pack detail view)
   - Download confirmation modal (explicit user gate) ✅ (T202 — shows the
     estimated and the actual size, traps the focus, closes on Escape)
   - Pack list with size display and license info ✅ (T202 — `PackGrid`,
     `PackCard`, `SizeLabel` and `LicenceBadge`)
   - Settings page for content preferences ✅ (T202 — the per-cuisine toggles)
3. **State Management**
   - TanStack Query (React Query) for server state — T203
   - Local storage for user preferences (opt-in only) — T203
   - Offline-capable cache strategies — T203
4. **UI Components** ✅ (T202)
   - Hero section with Core Web Vitals attention — deferred; the catalogue grid is
     the landing surface and no hero was needed (T202)
   - Pack grid with lazy loading ✅ (T202 — the grid renders the catalogue page;
     the windowing/lazy strategy belongs to T203's cache work)
   - Download progress indicator ✅ (T202 — the pack's state and its `last_error`
     are shown; the byte-level progress of the download itself is a core-engine
     concern and belongs with T203's background work)
   - License attribution display ✅ (T202 — `LicenceBadge` plus the attribution
     text on the pack card and the detail view)
   - Error boundaries and loading states ✅ (T202 — `Spinner`, `EmptyState` and
     `ErrorState` on every screen; the four T201 panels already report loading,
     success and error states independently)
5. **Authentication & Authorization** ✅
   - Optional OAuth2 integration (if home-server phase enables it) — deferred to Phase 5
   - Local-only auth for offline mode ✅ — the versioned API accepts either a
     Bearer JWT or an `X-API-Key` header (D037); the desktop client uses the key
   - Token storage in OS-native vault ✅ — D034

### Module-by-Module Sequence
1. Tauri configuration and build pipeline ✅ (T201)
2. Core layout and routing scaffold ✅ (T201 shell; the routed shell is T202 ✅)
3. Content pack discovery UI ✅ (T202)
4. Download workflow UI (7-step process) ✅ (T202 — the confirmation gate, the
   defer path, the install and the remove path)
5. Settings and preferences ✅ (T202)
6. Polish: accessibility, theming, error handling ✅ (T202 for the front end;
   the theming pass continues in T203)

### Desktop-Specific Dependencies
- Tauri 2 with system webview (no bundled Chromium)
- React 19 + TypeScript
- TanStack Query V5 — T203
- ~~clsx for class utility~~ — **not adopted**; the component set needs nothing
  beyond plain string composition, so no class-name dependency was added
- Focus-visible polyfills for accessibility — not needed; the in-project token
  layer carries the focus ring directly

### External Dependencies
- @tauri-apps/api (all features)
- ~~@tauri-apps/plugin-shell~~ — **not adopted**; the core engine is spawned from
  Rust with `std::process::Command` and a fixed argument template, so the crate
  carries no shell plugin and the webview has no permission to run a process (D035)
- @tanstack/react-query — T203
- ~~@styleseed/tsconfig (or equivalent)~~ — **not adopted**; the package is not
  published on npm (the name returns 404), so the token layer is built in-project
  as CSS custom properties and the component library is a local set of
  primitives (D038)
- typescript, react, dom packages

### Effort Estimate
- **Person-weeks**: 6 (2 frontend, 2 Tauri, 1 QA, 1 setup)
- **Risk**: Medium — Tauri IPC security, React state hydration

### Risk Register & Mitigations
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Tauri IPC command injection | Low | Critical | **Mitigated in T201** — no shell plugin at all; the webview can only invoke fourteen named commands, the Rust side holds the route allow-list, and no command accepts a URL, path, route or shell fragment (D035). T202 extended the boundary without widening it: every catalogue query parameter is checked against an allow-list in Rust (D039) |
| React state hydration mismatch | Medium | Medium | SSR not used (Tauri); ensure consistent initial state — deferred to T203 |
| Accessibility non-compliance | Medium | Medium | **Partly mitigated in T202** — the confirmation modal traps the focus, closes on Escape and carries an accessible name, and the controls are keyboard reachable; a Vitest suite asserts the trap and the Escape handling. An automated axe-core scan is still outstanding |

### Testing, Security & Acceptance
- Unit tests: Vitest for React components ✅ (49 tests in T202, up from 17 in T201)
- E2E: Playwright tests for download workflow (happy path + error paths) — **not
  written**; the download interaction is covered at the component level by Vitest
  and the wire contract by the live Rust test, but there is no browser-level E2E
  run. Recorded as an open issue, not claimed as done
- Security: Tauri security checklist (sandbox, IPC allowlist) ✅ (the Tauri
  capability set is `core:default` only and there is no shell plugin)
- Performance: First paint < 1s on target hardware — the production bundle is
  250.42 kB of JavaScript (75.56 kB gzipped) and 13.65 kB of CSS (3.06 kB
  gzipped), with no runtime CSS-in-JS and no font or icon download; first paint
  on target hardware has not been measured
- Acceptance: Download confirmation gate works; integrity verification triggers rollback

### Milestones & Measurable Acceptance Criteria
- **M1**: Tauri app builds and runs on developer machine ✓ (T201)
- **M2**: React content-pack discovery UI renders ✓ (T202 — the catalogue, its
  filters and its pagination render the real packs from the core engine; proven
  against a live engine by `cargo test --test core_client -- --ignored --nocapture`)
- **M3**: Download confirmation modal appears with size display ✓ (T202 — the
  modal shows the estimated size and the actual size, and it is the only path to
  a download)
- **M4**: SHA-256 integrity verification triggers on tampered pack ✓ (the
  verification and the rollback live in the core engine — T107/T108, proven by
  the Python tests — and the desktop client surfaces them: the sweep runs on
  every launch and the Overview screen lists each pack's integrity result,
  including the failure detail from the rollback path)
- **M5**: Rollback on integrity failure removes corrupted pack ✓ (as M4 — the
  rollback runs in the core engine through the existing rollback path and the
  desktop client reports its outcome; the corrupted pack is marked `corrupted`
  and removed from the installation, and the sweep's per-pack result says so)
- **Go/no-go**: All M1-M5 pass; proceed to Phase 3

### Phase 2 Task Status
| Task | Title | Status |
|------|-------|--------|
| T201 | Tauri 2 Project Scaffold | ✅ COMPLETE |
| T202 | React + TypeScript UI Component Library | ✅ COMPLETE |
| T203 | Offline-First State Management | PLANNED |

### Exit Criteria
- Desktop app installable and functional
- Download workflow fully user-initiated (no auto-download)
- Integrity verification + rollback operational

---

## PHASE 3: Android Application (Jetpack Compose)
**Duration**: ~5 weeks  
**Objective**: Build the Android module with Kotlin + Jetpack Compose, sharing core API contracts and content-pack format.

### Objectives & Deliverables
1. **Android Core** (`atlas/android/`)
   - Kotlin 1.9+ + Jetpack Compose 1.6+
   - Android App Bundle (AAB) build configuration
   - Min SDK: 21 (Android 5.0), Target SDK: 34
   - Navigation component with Compose

2. **Content Pack UI** (Compose)
   - Pack discovery screen with cuisine filtering
   - Download confirmation dialog (explicit user gate)
   - Progress tracking with size display
   - License attribution text
   - Settings for content preferences

3. **Android-Specific Features**
   - WorkManager for background downloads (respecting user settings)
   - Storage management (Scoped Storage API)
   - AsyncTask / Coroutines for network ops
   - SharedPreferences for user preferences (opt-in only)

4. **Architecture Parity with Desktop**
   - Same content-pack manifest format
   - Same download workflow (7-step, user-initiated)
   - Same SHA-256 integrity verification
   - Same rollback procedure

### Module-by-Module Sequence
1. Android project setup and Compose scaffold
2. Content pack discovery UI
3. Download workflow UI (adapted for mobile)
4. WorkManager integration for background respecting
5. Storage management and cleanup
6. Polish: theming, accessibility, error states

### Android-Specific Dependencies
- Kotlin 1.9+
- Jetpack Compose 1.6+
- AndroidX Activity/Fragment/Lifecycle
- WorkManager library
- Room (if local caching needed)
- OkHttp (for API calls)

### External Dependencies
- Same content-pack JSON manifest format (Phase 1 & 2)
- Cross-platform: same SHA-256, same license checks
- Platform-specific: AndroidX, WorkManager

### Effort Estimate
- **Person-weeks**: 5 (2 Android, 1 Compose, 1 QA, 1 setup)
- **Risk**: Medium — Scoped Storage, background download limits

### Risk Register & Mitigations
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Scoped Storage API complexity | High | Medium | Abstract behind ContentStorage interface; test on target devices |
| Background download interruptions | Medium | Medium | WorkManager retry policy; user can resume |
| App size bloat from content packs | Low | Medium | Modular loading; only load enabled cuisines |

### Testing, Security & Acceptance
- Unit tests: Jest/Vitest for compose semantics
- UI tests: Espresso + Compose test rules
- Security: Scoped Storage compliance; no BACKGROUND_DOWNLOAD without user consent
- Performance: Layout performance < 16ms/frame on mid-range devices
- Acceptance: Download confirmation works; rollback on integrity failure

### Milestones & Measurable Acceptance Criteria
- **M1**: Android project builds on developer machine ✓
- **M2**: Compose content-pack discovery UI renders ✓
- **M3**: Download confirmation dialog appears with size ✓
- **M4**: SHA-256 verification triggers on tampered pack ✓
- **M5**: Rollback on integrity failure removes corrupted pack ✓
- **Go/no-go**: All M1-M5 pass; proceed to Phase 4

### Exit Criteria
- Android app installable and functional
- Download workflow user-initiated (no auto-download)
- Integrity verification + rollback operational on Android

---

## PHASE 4: Core Platform & Knowledge Library
**Duration**: ~8 weeks  
**Objective**: Implement the core knowledge domains and content-pack infrastructure with selective downloads, licensing, and offline updates.

### Objectives & Deliverables
1. **Knowledge Library** (`atlas/content/`)
   - Pre-built content packs organized by cuisine (italian, mexican, japanese, etc.)
   - Each pack: manifest.json + data/ directory
   - Hash verification files (SHA-256)
   - License metadata per pack (SPDX identifiers)

2. **Content-Pack Infrastructure** (cross-platform)
   - Download workflow (7-step, user-initiated)
   - Size display before confirmation (estimated + actual)
   - Integrity verification (SHA-256 on every start)
   - Rollback procedure on verification failure
   - Update checking and user-initiated updates

3. **Content Domains** (initial packs)
   - **Cooking**: Recipe packs with ingredients, instructions, attribution
   - **Botanical Knowledge**: Plant guides, safe/unsafe identification
   - **Practical Skills**: How-to guides, safety warnings
   - **Cybersecurity**: Threat scenarios, defensive patterns
   - **AI**: LLM prompt libraries, tool-use patterns
   - **Astronomy**: Star maps, constellation guides, observation tips
   - **Religions**: Comparative religion overviews (respectful, non-proselytizing)
   - **Mathematics**: Formula reference, problem-solving patterns

4. **Selective Download & Storage Management**
   - User enables/disables entire cuisine categories
   - Storage quota warnings and enforcement
   - Automatic cleanup of expired/corrupted packs
   - Compressed vs extracted size reporting

5. **Offline Update System**
   - On-app start: scan for newer pack versions
   - Compare `version` field in manifests
   - Prompt user: "Update available for [Pack Name]: [current] → [new]. Download? [X] MB"
   - User-initiated re-download enters confirmation workflow

6. **License Verification Before Integration** (DECISIONS.md D012)
   - SPDX license check against allowed list
   - Attribution display in UI if required
   - NC (NonCommercial) flagging for commercial ATLAS operation
   - GPL copyleft compatibility evaluation
   - Redistribution restrictions verification (from T002 audit)

### Module-by-Module Sequence
1. Content library scaffolding with sample packs
2. Download workflow implementation (shared across desktop/Android)
3. Integrity verification service (shared across desktop/Android)
4. License compliance service
5. Storage management and quota handling
6. Update checking and user prompting
7. Pre-built content packs for all domains

### Cross-Platform Dependencies
- Same content-pack JSON manifest format (Phase 0 T003)
- Same download workflow (7-step, user-initiated)
- Same SHA-256 integrity verification
- Same rollback procedure
- Same license verification (DECISIONS.md D012)

### External Dependencies
- SHA-256 implementation (built-in or crypto library)
- SPDX license identifier list
- OS-native storage for pack metadata
- JSON parsing (built-in)

### Effort Estimate
- **Person-weeks**: 8 (2 library, 2 download/infrastructure, 2 content packs, 1 QA, 1 setup)
- **Risk**: Medium — Content licence compatibility, storage quota edge cases

### Risk Register & Mitigations
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| GPL-incompatible pack integration | Medium | High | Pre-integration licence evaluation; flag and exclude |
| Storage quota overflow | Medium | High | Quota enforcement; user notification before overflow |
| NC-licensed pack in commercial deployment | Medium | High | Pre-deployment licence review; separate licensing path |
| Update check false positives | Low | Medium | Semantic versioning strict; only prompt on true new version |

### Testing, Security & Acceptance
- Unit tests: Pack manifest validation; licence check edge cases
- Integration: End-to-end download + verify + install flow
- Security: No pack runs without integrity verification passing
- Performance: Start-up hash verification < 5s for 50 packs
- Acceptance: NC-checked; GPL-checked; all licences verified before UI display

### Milestones & Measurable Acceptance Criteria
- **M1**: Content library with 8 domain packs operational ✓
- **M2**: Download workflow end-to-end (discovery → confirm → download → verify → install) ✓
- **M3**: SHA-256 integrity verification on app start ✓
- **M4**: Rollback on integrity failure works ✓
- **M5**: License verification blocks incompatible packs before integration ✓
- **M6**: User can enable/disable cuisine categories ✓
- **Go/no-go**: All M1-M6 pass; proceed to Phase 5

### Exit Criteria
- Knowledge library operational with pre-built packs
- Download + verify + install workflow fully functional
- License compliance automated
- User can manage content selections offline

---

## PHASE 5: Home-Server & Optional Synchronization
**Duration**: ~6 weeks  
**Objective**: Add home-server synchronization, user accounts, and cross-device content synchronization as an optional layer.

### Objectives & Deliverables
1. **Home-Server Backend** (`atlas/home-server/`)
   - Optional Node.js/Go/Python server for synchronization
   - User account management (opt-in only)
   - Content pack repository mirroring
   - Update propagation from server to client devices

2. **Cross-Device Synchronization**
   - Optional: sync enabled content packs across user's devices
   - Conflict resolution: local changes vs server updates
   - Bandwidth-aware sync (user-configurable)
   - Manual sync trigger (not automatic)

3. **User Preferences & Settings**
   - Optional account creation (local-only, no mandatory paid API)
   - Sync state tracking per device
   - Per-cuisine enable/disable sync state

4. **API Extensions** (optional, opt-in)
   - `GET /api/v1/user/packs` — user's enabled packs
   - `POST /api/v1/user/sync` — manual sync trigger
   - `GET /api/v1/packs/repository` — content pack repository index

5. **Privacy & Security**
   - No mandatory paid APIs or accounts
   - All sync opt-in; user can disable at any time
   - Local-first: all content stored locally; server is optional mirror
   - End-to-end encryption not required (local network only, opt-in)

### Module-by-Module Sequence
1. Home-server scaffolding (technology choice: Python FastAPI or Go)
2. User preferences and sync state management
3. Cross-device sync protocol (simple HTTP, no complex topology)
4. Conflict resolution logic
5. UI settings for sync enable/disable
6. Documentation: how to self-host optional server

### External Dependencies (Optional)
- FastAPI or Go web framework (if home-server chosen)
- JWT for optional authenticated routes (opt-in only)
- Network library (httpx, requests, curl equivalents)
- No mandatory cloud services or paid APIs

### Effort Estimate
- **Person-weeks**: 6 (1 server, 1 sync logic, 1 UI, 1 QA, 1 docs, 1 setup)
- **Risk**: Low — Entirely optional; can be deferred indefinitely
- **Assumed**: User has a machine always-on or VPS willingness

### Risk Register & Mitigations
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Server becomes single point of failure | Low | Medium | Design for offline-first; server outage = no sync, app still works |
| Sync conflict data loss | Low | Medium | Simple last-write-wins; user can manually resolve |
| Optional feature bloat | Medium | Low | Feature flag; can be disabled at build time |

### Testing, Security & Acceptance
- Unit tests: sync protocol edge cases
- Integration: sync from server to clean device; server removal
- Security: no data transmitted without user-initiated sync
- Performance: sync does not block app startup
- Acceptance: Sync is truly optional; app fully functional without server

### Milestones & Measurable Acceptance Criteria
- **M1**: Home-server scaffold runs and serves pack index ✓
- **M2**: Manual sync trigger moves packs from server to client ✓
- **M3**: Sync can be disabled; app fully functional without server ✓
- **M4**: Conflict resolution handles version conflicts ✓
- **Go/no-go**: All M1-M4 pass; Phase 5 complete

### Exit Criteria
- Optional home-server fully functional
- Cross-device sync operational (opt-in)
- App fully functional in offline-first mode without server

---

## PHASE 0–5 TRANSITION GATES

### Gate 0→1 (after T004)
**Criteria**: All Phase 0 acceptance + core API operational (M1-M4)  
**Decision**: Proceed to desktop implementation  
**Blockers**: API test failures, DB migration issues

### Gate 1→2 (after Phase 2 Milestones)
**Criteria**: M1-M5 all pass (Tauri + React functional)  
**Decision**: Proceed to Android implementation  
**Blockers**: Tauri IPC security, download workflow failures

### Gate 2→3 (after Phase 3 Milestones)
**Criteria**: M1-M5 all pass (Android Compose functional)  
**Decision**: Proceed to knowledge library  
**Blockers**: Scoped Storage, background download limits

### Gate 3→4 (after Phase 4 Milestones)
**Criteria**: M1-M6 all pass (knowledge library + download + verify + license)  
**Decision**: Proceed to optional home-server  
**Blockers**: GPL-incompatible packs, storage quota overflow

### Gate 4→5 (after Phase 4 + optional validation)
**Criteria**: All Phase 4 milestones + optional server validation  
**Decision**: Declare Phase 0–5 complete; begin maintenance mode  
**Blockers**: Server integration issues, sync conflict edge cases

---

## RESOURCES & DEVELOPMENT EFFORT SUMMARY

| Phase | Duration (person-weeks) | Key Deliverables |
|-------|------------------------|------------------|
| 0 | 2 | Foundation, governance, licence audit, content-pack design |
| 1 | 4 | Core FastAPI engine, versioned APIs, DB layer, services |
| 2 | 6 | Tauri 2 + React desktop, download workflow, integrity verification |
| 3 | 5 | Android Compose, download workflow (mobile), rollback procedure |
| 4 | 8 | Knowledge library, 8 domain packs, download + verify + install, license compliance |
| 5 | 6 | Optional home-server, cross-device sync, user preferences |
| **Total** | **31 person-weeks** | **Complete offline-first platform** |

### External Dependencies Summary
- **Confirmed**: FastAPI, SQLModel, Tauri 2, React 19, Jetpack Compose, Kotlin 1.9, SQLite FTS5, SHA-256
- **Assumed**: No breaking changes in dependency minor versions; OS-native credential storage available
- **Optional**: Home-server technology (FastAPI/Go), VPS hosting

### Risk Register (Consolidated, All Phases)
| ID | Risk | Phase | Likelihood | Impact | Mitigation |
|----|------|-------|-----------|--------|-----------|
| R01 | SQLite FTS5 relevance issues | 1 | Medium | Medium | Prototype search early; document limitations |
| R02 | Alembic migration conflicts | 1 | Medium | High | Squash migrations; branch before merge |
| R03 | Tauri IPC command injection | 2 | Low | Critical | Strict allowlist; sandbox config |
| R04 | React state hydration mismatch | 2 | Medium | Medium | Consistent initial state; no SSR |
| R05 | Scoped Storage API complexity | 3 | High | Medium | Abstract behind interface; test on devices |
| R06 | Background download interruptions | 3 | Medium | Medium | WorkManager retry; user-resumable |
| R07 | GPL-incompatible pack integration | 4 | Medium | High | Pre-integration licence evaluation |
| R08 | Storage quota overflow | 4 | Medium | High | Quota enforcement; user notification |
| R09 | NC-licensed pack in commercial deployment | 4 | Medium | High | Pre-deployment licence review |
| R10 | Server single point of failure | 5 | Low | Medium | Offline-first design; server outage = no sync only |
| R11 | Sync conflict data loss | 5 | Low | Medium | Last-write-wins; manual resolution |

---

## TECHNICAL SPECIFICATION HIGHLIGHTS

### Content-Pack Manifest (JSON) — Phase 0 T003 Design
```json
{
  "id": "atlas.italian.v1",
  "name": "Italian Cuisine Content Pack",
  "version": "1.0.0",
  "description": "Recipes and cooking tips for Italian cuisine",
  "cuisines": ["italian"],
  "license": "CC_BY_4.0",
  "sizeEstimate": 2_500_000,
  "hash": "sha256:abc124...def456",
  "sizeActual": 2_480_342,
  "endpoints": [
    {"method": "GET", "path": "/recipes", "auth": "none"}
  ],
  "dependencies": [],
  "releaseDate": "2026-12-11",
  "url": "https://example.com/packs/italian-v1.zip"
}
```

### Download Workflow — 7-Step User-Initiated Process
1. **Pack Discovery**: User browses available packs via UI
2. **Pack Information**: System displays metadata (name, description, cuisines, license, sizeEstimate, sizeActual, dependencies)
3. **User Confirmation**: User explicitly confirms: "Download [pack name]? [X] MB download, [Y] MB storage"
4. **Download Initiation**: Download begins from registered URL
5. **Integrity Verification**: SHA-256 of downloaded file compared to `hash` field
6. **Installation**: If verification succeeds, install into `content/packs/[id]/`
7. **Storage Display**: Show `sizeActual` after installation

### Integrity Verification Protocol
- **Algorithm**: SHA-256 (FIPS 180-4)
- **Scope**: Hash of entire downloaded archive/file
- **Frequency**: On every app start-up; each installed pack's hash re-verified
- **Failure**: Automatic rollback — remove corrupted pack, restore previous state, user notification

### License Verification Before Integration (DECISIONS.md D012)
1. Check `license` field against allowed list (CC BY, CC BY-SA, CC0, MIT, Apache, ODbL; GPL flagged)
2. If attribution required: display in UI
3. If NC (NonCommercial): flag for commercial ATLAS review
4. If GPL: evaluate copyleft compatibility with modular monolith model
5. If redistribution restrictions: verify offline permissions (from T002 audit)
6. Only after all checks pass: integrate pack

### Per-Cuisine Organization
Content packs are stored under their pack identifier; the cuisine grouping is
metadata, not a directory name (DECISIONS.md D024). A pack may declare more
than one cuisine, so it cannot be filed under a single cuisine directory.
```
content/
  licenses/
    atlas.italian.v1.json   # Per-pack licence + attribution metadata
  packs/
    atlas.italian.v1/
      manifest.json
      data/
      hash.txt
      pack.zip
    atlas.mexican.v1/
      manifest.json
      data/
      hash.txt
      pack.zip
```

### Rollback Procedure on Verification Failure
1. Stop using pack; mark as "corrupted" in pack index
2. Delete pack directory from `content/packs/[id]/`
3. Restore config changes from `content/backups/`
4. UI notification: "Content pack integrity check failed. [Pack Name] has been removed."
5. Log event: pack ID, expected hash, actual hash, timestamp, user action
6. Continue without removed pack; user can re-download later

---

## GO/NO-GO GATE SUMMARY

| Gate | Pass Criteria | If Failed |
|------|--------------|-----------|
| 0→1 | T001-T003 complete + core API M1-M4 | Rework foundation; delay Phase 1 |
| 1→2 | Phase 2 M1-M5 all pass | Fix Tauri/React issues; iterate |
| 2→3 | Phase 3 M1-M5 all pass | Fix Android/Compose issues; iterate |
| 3→4 | Phase 4 M1-M6 all pass | Fix licence/content issues; iterate |
| 4→5 | Phase 4 complete + optional server validation | Defer home-server; continue Phase 4 only |

---

## CHANGELOG

| Date | Version | Change |
|------|---------|--------|
| 2026-12-11 | 0.1.0 | Initial roadmap; Phases 0–5 outlined; all Phase 0 tasks T001-T003 complete |
| 2026-12-11 | 0.1.1 | Added risk register, go/no-go gates, effort estimates |
| 2026-12-11 | 0.1.2 | Updated with licence verification protocol, rollback procedure, per-cuisine organization |
| 2026-12-11 | 0.2.0 | T107 complete — content-pack manifest validation, user-gated download orchestration, SHA-256 verification and atomic install with rollback; M4 passes |
| 2026-12-11 | 0.3.0 | T201 complete — Tauri 2 desktop scaffold at `desktop/`, the shared OpenAPI contract package, the composite Bearer/API-key authentication and the start-up integrity sweep wired into the desktop launch sequence; Phase 2 M1 passes |