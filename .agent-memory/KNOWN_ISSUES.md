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
| R14 | The desktop client is responsible for invoking the start-up integrity sweep — if it forgets, installed packs are not re-verified on start-up | Assumed (new in T108) | The sweep is a plain service method and is also exposed as `POST /content-packs/startup-verification`, so it can be triggered from a Tauri start-up hook, an application lifespan hook or an operator. T201 wires the desktop client to call it at start-up; until then the core engine has no automatic trigger. |
| R15 | The update plan is advisory — it reports the order but does not enforce it, so a client could install a pack before its dependency | Assumed (new in T108) | The plan surfaces the missing dependency and marks the plan `blocked`, and the pack's manifest still declares its dependencies. Enforcing the ordering in the install path is deferred until a client actually executes a plan; recorded here so it is not lost. |

## Phase 2 (Desktop Tauri 2 + React) — Assumed Risks

| ID | Risk | Status | Mitigation Notes |
|----|------|--------|-----------------|
| R03 | Tauri IPC command injection | Assumed | Strict allowlist of permitted commands; sandbox configuration; review Tauri security checklist |
| R04 | React state hydration mismatch | Assumed | No SSR (Tauri); ensure consistent initial state via TanStack Query |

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
2026-12-11

### Maintainer
Lead Architect / OpenCode Agent Session
