# Project ATLAS - Known Issues and Risks

## Phase 0 (Foundation) — All Complete ✅

No active known issues. All T001-T006 tasks completed successfully.

## Phase 1 (Core Engine)

### Active Issues
| ID | Issue | Status | Mitigation Notes |
|----|-------|--------|-----------------|
| I04 | Revoked-token rows are never pruned | Open (low severity) | `revoked_tokens.expires_at` is populated, so a periodic prune job can delete expired rows. Not yet scheduled. |
| I05 | `get_api_key` writes `last_used_at` on every request | Open (low severity) | Correct but chatty on SQLite. Consider throttling the write to once per minute if API-key traffic becomes high. |
| I20 | The core engine has no network transport for content packs, so a pack can only be downloaded from a local mirror | Open (by design) | `ATLAS_CONTENT_PACK_SOURCE` points at a mirror directory; with it unset every download is refused with `ERR_PACK_SOURCE_UNAVAILABLE` rather than reaching the network (D026). A network transport belongs in the desktop app or a home-server deployment, not in the core engine. Until one exists, updating a pack requires the operator to stage the archive in the mirror. |
| I21 | The `ARCHITECTURE.md` and `ROADMAP.md` pack layouts disagreed with each other (`content/packs/<cuisine>/` vs `content/packs/[id]/`) | Resolved | T107 implemented `content/packs/<pack_id>/` — the layout the normative Download Workflow and Rollback Procedure sections specify — and corrected both documents (D024). The per-cuisine grouping is now a query over the indexed `cuisines` column, not a directory name. |

### Resolved in T108
| ID | Issue | Status | Resolution |
|----|-------|--------|------------|
| I25 | A lexicographic version comparison would rank `1.9.0` above `1.10.0`, hiding a real update | Resolved | T108 implemented a SemVer 2.0.0 comparison in the service layer — numeric components numerically, prerelease identifiers by SemVer §11 precedence, build metadata ignored — and a malformed version is never treated as newer (D028). Ten precedence pairs are covered by a parameterised test. |
| I26 | The manifest hash (`expected_hash`) describes the version on offer, so registering a newer manifest would make the start-up sweep declare a good installation corrupted and delete it | Resolved | T108 added `content_packs.installed_hash`, which records the digest of the archive actually on disk. The sweep compares the file against `installed_hash`, never against `expected_hash` (D029). A test registers a newer manifest over a good installation and proves the sweep still accepts it. |
| I27 | The per-cuisine enable/disable had nowhere to live — a flag on the pack row would lose the user's choice whenever the catalogue changed | Resolved | T108 added the `cuisine_preferences` table (one row per cuisine, absent row = enabled) and a denormalised `content_packs.enabled` flag recomputed from the preferences on every change and on every registration (D030). |
| I28 | The engine had no start-up lifecycle hook, so the "re-verify every installed pack on start-up" rule had no natural home — and an import-time side effect would have put FastAPI into the service layer | Resolved | T108 made the sweep an explicit service call, `ContentPackOrchestrator.verify_installed_packs(session)`, and exposed the same call over `POST /content-packs/startup-verification` (D031). The desktop client invokes it at start-up. The sweep is local, idempotent and routes a tampered pack through the existing rollback path. |

### Resolved in T107
| ID | Issue | Status | Resolution |
|----|-------|--------|------------|
| I22 | The manifest format allows a pack to declare several cuisines, but the per-cuisine directory layout could not represent that, and two packs from one cuisine would collide | Resolved | T107 installed packs under `content/packs/<pack_id>/` and kept the cuisine as metadata (D024). The layout is now derivable from the pack row alone, so rollback never has to guess a directory. |
| I23 | The licence identifiers in `ROADMAP.md` (`CC_BY_4.0`) and `ARCHITECTURE.md` (`CC-BY-4.0`) disagreed, and the deprecated `GPL-2.0` spelling was in circulation | Resolved | T107 normalises the identifier (underscores folded to hyphens, case-insensitive) and canonicalises deprecated identifiers to their `-only` form. The accepted set is curated and published through `GET /api/v2/content-packs/license-policy` (D025). |
| I24 | The `content_packs` table had no migration, so a migrated database did not match the application schema | Resolved | T107 added the additive migration `c4a8f2e1b7d3` with a working downgrade, and added a single-head assertion to `tests/test_migrations.py` so a branched history fails the suite instead of being discovered in production. |

### Resolved in T106
| ID | Issue | Status | Resolution |
|----|-------|--------|------------|
| I01 | API error envelope not implemented — the contract standards specify `{"error": {"code", "message"}}`, but FastAPI emits `{"detail": ...}` | Resolved | T106 added `atlas/core/api/errors.py`: the envelope is installed for `/api/v1` and `/api/v2` only, while `/auth` keeps FastAPI's default body so the T105 auth contract is preserved. Recorded as D020. |
| I02 | Content read/write auth policy is undefined — the roadmap does not state whether content reads are public | Resolved | T106 implemented public reads and authenticated writes via `with_scopes(UserRole.AUTHENTICATED)`, and recorded the policy in D021. |
| I03 | `content_fts` has two owners — created at runtime by `atlas/core/db/base.py` and by the Alembic migration | Resolved | T106 confirmed exactly two idempotent owners and added no third; the ownership rule is recorded in D022 and both paths are still exercised by the tests. |

### Resolved in T105
| ID | Issue | Status | Resolution |
|----|-------|--------|------------|
| I06 | `get_current_user` returned a hard-coded "system" identity — protected routes were never authenticated | Resolved | T105 replaced it with real JWT verification and a database lookup. 105 tests cover the unauthorized paths. |
| I07 | Logout was a no-op — revoked tokens kept working until natural expiry | Resolved | T105 writes a `revoked_tokens` row keyed on `jti` and checks it on every request. |
| I08 | API keys were not database-backed | Resolved | T105 stores a SHA-256 hash plus a non-secret prefix; the plaintext is shown once. |
| I09 | `TokenPayload.username` was declared non-optional but could be absent; `Optional`/`AuthContext` were undefined | Resolved | T105 rewrote `schemas.py` with accurate types; no undefined names remain. |
| I10 | `passlib` was installed but unused and is incompatible with current bcrypt releases | Resolved | Removed from the dependency set; `bcrypt` is used directly. |
| I11 | The Alembic baseline migration was a no-op — a migrated database did not match the application schema | Resolved | T105 replaced it with a real baseline (5 tables, indexes, uniques, FTS5 virtual table + triggers, working downgrade). |
| I12 | CI never ran: the workflow file was named `ci.yml` with a space, dependencies were not installed, and pytest ended in `|| true` | Resolved | T105 renamed it to `.github/workflows/ci.yml`, added dependency installation, and made every gate fail the job. |
| I13 | Dependencies were undeclared and tracked `__pycache__` was committed | Resolved | T105 added `.gitignore`, pinned `requirements.txt` / `requirements-dev.txt`, and untracked the compiled artifacts. |
| I14 | Malformed module filenames (`db models.py`, `security/auth__init__.py`) and broken `_init__.py` packages | Resolved | Renamed via `git mv`; malformed duplicates deleted. |
| I15 | SQLModel's default singular table names broke foreign-key resolution | Resolved | Every model declares an explicit `__tablename__`. |
| I16 | `bcrypt` silently truncates passwords beyond 72 bytes | Resolved | Passwords are SHA-256 pre-hashed and base64-encoded before bcrypt; verified by test. |
| I17 | Stale module-level `get_settings()` snapshots froze configuration at import time | Resolved | `get_settings()` is now called lazily inside the functions that need it. |
| I18 | API key prefix generation and extraction disagreed on the prefix format | Resolved | Keys now use `atlas_<prefix>_<secret>`; generation and extraction share the same format, and the length is bounded by configuration. |
| I19 | Login timing could reveal whether a username exists | Resolved | A dummy bcrypt hash is evaluated on the unknown-user path; the 401 body is byte-identical in both cases. |

### Assumed Risks
| ID | Risk | Status | Mitigation Notes |
|----|------|--------|-----------------|
| R01 | SQLite FTS5 relevance ranking issues | Assumed (partly addressed in T106) | FTS5 results are ordered by `content_fts.rank` (bm25). The portable `LIKE` fallback has no relevance ranking and orders by row id, so results are less precise on backends without FTS5. Documented in `ARCHITECTURE.md`. |
| R02 | Alembic migration conflicts | Assumed | Squash migrations; squash branches before merge; keep migration history clean |
| R12 | A shared signing key across desktop and mobile clients | Assumed | The desktop and Android clients talk to the local core service, so the key never leaves the machine. Revisit when a remote tier is added. |
| R13 | HS256 key distribution if a home-server tier is added | Assumed | Re-evaluate RS256/EdDSA at that point; recorded as an open question in D013. |
| R14 | The desktop client is responsible for invoking the start-up integrity sweep — if it forgets, installed packs are not re-verified on start-up | **Resolved in T201** | The sweep is a plain service method and is also exposed as `POST /content-packs/startup-verification`. T201 wired the desktop launch sequence to call it as its third step, so the sweep runs on every launch (D031, I34). The client can no longer forget it. |
| R15 | The update plan is advisory — it reports the order but does not enforce it, so a client could install a pack before its dependency | Assumed (new in T108) | The plan surfaces the missing dependency and marks the plan `blocked`, and the pack's manifest still declares its dependencies. Enforcing the ordering in the install path is deferred until a client actually executes a plan; recorded here so it is not lost. |

## Phase 2 (Desktop Tauri 2 + React) — Active Issues

| ID | Issue | Status | Mitigation Notes |
|----|-------|--------|-----------------|
| I29 | The desktop CI job does not cover Linux | Open (low severity) | The Rust crate needs the WebKitGTK development packages, which the GitHub runner image does not install by default. The `desktop` job runs on `windows-latest` and `macos-latest`; the Linux entry is added once the toolchain is verified. The local Windows build proves the crate compiles against MSVC and WebView2. |
| I30 | `npm` cannot find `python` when the inherited `PATH` contains a quote character | Open (environment) | The npm scripts that shell out to `python` fail with a "not recognized" error under a malformed `PATH`. Strip the quote from `$env:PATH` before invoking npm, or call `python packages/api-contracts/scripts/export_openapi.py` directly. The scripts themselves are correct. |
| I31 | The content-pack routes are authenticated, so the desktop screens need the API key before they can show anything | Open (by design) | The key is resolved in Rust and never crosses the IPC boundary (D034). A missing credential is a normal state, not an error: the health panel still renders and the pack panels report it. **T202 renders that state explicitly** — the discovery screen reports the missing credential rather than hanging |
| I35 | The roadmap listed Playwright end-to-end tests for the download workflow under T202; they were not written | Open (deferred) | The download interaction is covered at the component level by Vitest (the modal's focus trap, its Escape handling, its accessible name and the confirm → install chain) and the wire contract by the live Rust test against a real engine. There is **no browser-level E2E run** — the roadmap item is recorded as outstanding rather than claimed as done. The `playwright` npm package is not installed in this project; the browser binaries are cached on the machine only |
| I36 | The roadmap's `@styleseed/tsconfig` dependency is not published on npm — the package name returns 404 | Resolved | T202 built the token layer in-project instead: CSS custom properties in `desktop/src/styles.css` and a local component library under `desktop/src/components/`. The roadmap's "or equivalent" escape clause was used, exactly as the T202 specification anticipated (D038). **No dependency was added at all** |
| I37 | The MSVC linker and Windows SDK are not on `PATH` by default on this machine, so `cargo build`, `cargo clippy` and `cargo test` fail with `failed to find tool "cl.exe"` | Open (environment) | The commands need the `msvc-env.ps1` shim (which points at the Visual Studio Build Tools compiler and the `cargo-xwin` SDK cache) **and** the cargo bin directory on `PATH`. `cargo fmt` alone works without the shim. The CI workflow does not need it — `windows-latest` has the toolchain already. Recorded so the next session does not lose an hour to it |

### Resolved in T201
| ID | Issue | Status | Resolution |
|----|-------|--------|------------|
| I32 | The desktop directory layout was ambiguous — the roadmap said `atlas/tauri/` for the backend and `atlas/desktop/src/` for the front end | Resolved | T201 settled on `desktop/` at the repository root, with the React front end in `desktop/src/` and the Rust crate in `desktop/src-tauri/` (D032). The `atlas/` directory stays a pure Python package. The roadmap's paths were corrected. |
| I33 | The desktop client had no way to reach the core engine's authenticated routes — the API key needed an exchange for a JWT at every launch | Resolved | T201 added the composite `get_authenticated_user` dependency: the versioned API accepts either a Bearer JWT or an `X-API-Key` header (D037). A presented-but-invalid Bearer token is rejected rather than falling back to a valid key, and the `/auth` lifecycle surface stays Bearer-only. |
| I34 | The "re-verify every installed pack on start-up" rule had no trigger — the core engine has no import-time side effect by design | Resolved | T201 wired the desktop launch sequence to call `POST /content-packs/startup-verification` as its third step, so the sweep runs on every launch (D031, R14). The sweep stays local and idempotent. |

### Assumed Risks
| ID | Risk | Status | Mitigation Notes |
|----|------|--------|-----------------|
| R03 | Tauri IPC command injection | **Mitigated in T201** | The crate carries no `tauri-plugin-shell` dependency at all, the Tauri capabilities grant only `core:default`, the webview can invoke exactly fourteen named commands, no command accepts a URL, path, route or shell fragment, and the Rust side holds the route allow-list. The core engine is spawned from Rust with `std::process::Command` and a fixed argument template (D035). T202 extended the boundary without widening it — every catalogue query parameter is validated against an allow-list in Rust (D039) |
| R04 | React state hydration mismatch | Assumed | No SSR (Tauri); ensure consistent initial state via TanStack Query — deferred to T203. T202's request-keyed loaders already guarantee that a stale response cannot overwrite a newer one (D040), so the migration to TanStack Query changes the data source without changing the components' props |
| R16 | The desktop client is the only trigger of the start-up integrity sweep — if the desktop is not used, installed packs are not re-verified on start-up | Assumed (new in T201) | The sweep is also exposed as a plain service method and as an HTTP route, so an operator or a future CLI can trigger it. The desktop trigger is the product path; a core-engine lifespan trigger would put the sweep back under D031's explicit-call rule and is deliberately not automatic. |
| R17 | The desktop client holds a long-lived API key in the OS credential store | Assumed (new in T201) | The key is scoped to the local loopback engine, is never returned to the webview and is never logged. It is revocable through the core engine's API-key surface. A future remote tier would replace it with a short-lived token (D013). |
| R18 | The front end has no automated accessibility scanner | Assumed (new in T202) | The roadmap called for axe-core integration. It was not added — T202 instead proves the behaviours that matter most by assertion: the focus trap moves and restores the focus, Escape closes the modal, the dialog carries an accessible name, and the controls are keyboard reachable (49 Vitest tests). An axe-core pass over the rendered screens is outstanding |

## Phase 3 (Android Jetpack Compose) — Assumed Risks

| ID | Risk | Status | Mitigation Notes |
|----|------|--------|-----------------|
| R05 | Scoped Storage API complexity | Assumed | Abstract behind ContentStorage interface; test on target devices (API 21+) |
| R06 | Background download interruptions | Assumed | WorkManager retry policy; user can resume; respect user settings |

## Phase 4 (Content Library & Knowledge) — Assumed Risks

| ID | Risk | Status | Mitigation Notes |
|----|------|--------|-----------------|
| R07 | GPL-incompatible pack integration | Assumed | Pre-integration licence evaluation; flag and exclude incompatible packs |
| R08 | Storage quota overflow | Assumed | Quota enforcement; user notification before overflow; graceful degradation |
| R09 | NC-licensed pack in commercial deployment | Assumed | Pre-deployment licence review; separate licensing path if needed |

## Phase 5 (Home-Server Optional) — Assumed Risks

| ID | Risk | Status | Mitigation Notes |
|----|------|--------|-----------------|
| R10 | Server becomes single point of failure | Assumed | Design for offline-first; server outage = no sync, app still works fully |
| R11 | Sync conflict data loss | Assumed | Last-write-wins conflict resolution; user can manually resolve conflicts |

## Document Conventions
- **ID**: Risk identifier matching the consolidated risk register in ROADMAP.md
- **Status**: "Assumed" = risk identified but not yet encountered; "Open" = a real, currently
  unaddressed issue; "Resolved" = fixed and verified
- All risks are documented in ROADMAP.md Appendix for full context

## Update Protocol
- Add new risks during respective phase implementation
- Mark risks as "resolved" when mitigated
- Move "assumed" risks to "active" when they become actual blockers
- Record resolution approach and outcome for future reference

### Last Updated
2026-12-11 (T202)

### Maintainer
Lead Architect / OpenCode Agent Session
