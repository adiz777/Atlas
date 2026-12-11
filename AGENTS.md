# Project ATLAS - AGENTS.md

## Permanent Development Instructions

This file provides consistent, versioned guidance for all AI agents working on Project ATLAS. Never modify without explicit architectural review.

## Philosophy
- **Modular Monolith**: Separation of concerns with shared versioned APIs and content formats
- **Offline-First**: All core functionality works without internet; optional content is user-selected
- **No Mandatory Paid APIs**: Only free/libre or self-hosted services
- **User Control**: Users choose individual content packs and cuisines
- **Integrity Verification**: Selective module updates with hash/integrity checks and rollback

## Technology Stack
- **Desktop**: Tauri 2, React, TypeScript
- **Android**: Kotlin, Jetpack Compose
- **Core Engine**: Python, FastAPI
- **Database**: SQLite with FTS5; optional PostgreSQL
- **Maps**: MapLibre, PMTiles
- **AI**: Ollama with optional llama.cpp integration
- **Testing**: pytest, Vitest, Playwright, Android tests
- **CI/CD**: GitHub Actions

## Non-Negotiable Requirements
- Windows, Linux, macOS and Android support
- Offline-first operation
- No mandatory paid APIs
- No automatic downloading of optional content
- Users choose individual content packs and cuisines
- Show download and storage sizes before confirmation
- Selective module updates, integrity verification and rollback
- Protect credentials and user data
- Verify licences before integrating or redistributing content
- No DRM, paywall or access-control circumvention

## Agent Workflow
1. **Read AGENTS.md** at the start of every session
2. **Check PROJECT_STATUS.md** for current phase and blockers
3. **Review TASK_QUEUE.md** for prioritized tasks
4. **Follow ATLAS modular architecture** - never monolithic code dumps
5. **Commit and push** verified work after each meaningful completion
6. **Update documentation** before switching contexts or ending sessions

## Directory Structure Guidelines
```
atlas/
  ├─ src/                  # Source code (desktop + android + python)
  ├─ packages/             # Shared packages (API schemas, content formats, utils)
  ├─ content/              # Content packs metadata and licenses
  ├─ docs/                 # Project documentation
  ├─ tauri/                # Tauri backend configuration
  └─ android/              # Android module
```

## When Starting New Work
1. Check `TASK_QUEUE.md` for the highest-priority item
2. Review `DECISIONS.md` for existing architectural decisions
3. Verify no conflicts with existing implementations
4. Implement following the established patterns
5. Update `PROJECT_STATUS.md` on completion
6. Commit, push, and update documentation

## Code Style Enforcement
- TypeScript: follow project tsconfig, enforce strict mode
- Python: black, isort, pylint with ATLAS profile
- Commit messages: Conventional Commits format
- PRs: Must pass all gates before merge

## Session Handoff
Before ending any session:
1. Save checkpoint in PROJECT_STATUS.md
2. Commit all verified work
3. Push to origin main
4. Update TASK_QUEUE.md progress
5. Note any blockers or decisions needing review

---
*This file is auto-enforced. Do not omit or bypass.*