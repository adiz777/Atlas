# Project ATLAS - Known Issues and Risks

## Phase 0 (Foundation) — All Complete ✅

No active known issues. All T001-T004 tasks completed successfully.

## Phase 1 (Core Engine) — Assumed Risks

| ID | Risk | Status | Mitigation Notes |
|----|------|--------|-----------------|
| R01 | SQLite FTS5 relevance ranking issues | Assumed | Prototype search queries early; document limitations in ARCHITECTURE.md |
| R02 | Alembic migration conflicts | Assumed | Squash migrations; squash branches before merge; keep migration history clean |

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
- **Status**: "Assumed" = risk identified but not yet encountered; will be validated during respective phase implementation
- All risks are documented in ROADMAP.md Appendix for full context

## Update Protocol
- Add new risks during respective phase implementation
- Mark risks as "resolved" when mitigated
- Move "assumed" risks to "active" when they become actual blockers
- Record resolution approach and outcome for future reference

### Last Updated
2026-12-11

### Maintainer
Lead Architect / Current Agent Session