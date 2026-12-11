# Project ATLAS - AGENTS.md

## Purpose and Authority

This is the permanent operating agreement for every AI development agent working on Project ATLAS, including OpenCode and Antigravity. Both agents must follow the same rules. This file may be updated when the project workflow or architecture is deliberately improved; record material changes in `DECISIONS.md`.

ATLAS is intended to become a complete, integrated, tested and documented offline-first platform. Development may be phased, but do not reduce the product goal to a prototype or an MVP unless the user explicitly changes the scope.

## Shared Project Memory - Mandatory

GitHub is the shared source of truth for OpenCode and Antigravity. Neither agent may rely on private chat history, local-only notes, or the user to explain previous work.

At the start of every session, each agent must:
1. Read this `AGENTS.md`.
2. Read `PROJECT_STATUS.md`, `TASK_QUEUE.md`, `ARCHITECTURE.md`, and relevant entries in `DECISIONS.md`.
3. Read the latest checkpoint and handoff files, especially the current agent's and the previous agent's latest handoff.
4. Inspect the current Git branch, working tree, latest commit, and remote status.
5. Identify the single next actionable task and continue from the recorded state.

Maintain concise, current continuity files in the repository:
- `.agent-memory/CURRENT_STATE.md` - authoritative current project state.
- `.agent-memory/NEXT_ACTION.md` - exact next task, files to inspect, commands, and expected outcome.
- `.agent-memory/KNOWN_ISSUES.md` - known bugs, risks, blockers, and workarounds.
- `CHECKPOINTS/` - dated or sequenced progress checkpoints.
- `HANDOFFS/opencode/` and `HANDOFFS/antigravity/` - session and agent handoff reports.

Create these directories/files if missing. Keep them concise and update them as work progresses. Do not create duplicate memory systems or leave contradictory status records. If records conflict, inspect the actual code and Git history, then reconcile the documents.

Every handoff must state: agent, date, branch and commit; completed work; changed files; tests and results; unfinished work and uncommitted changes; decisions; known issues; blockers/dependencies; exact next action; and whether GitHub push was verified.

## Autonomous Development

The user supervises progress; the agents are responsible for carrying out development. Do not require the user to write prompts for individual modules or routine tasks.

Agents must:
- Maintain and execute the roadmap and task queue.
- Select the next highest-priority task when the current task is complete.
- Break large tasks into small, testable subtasks.
- Make ordinary technical decisions independently within the agreed architecture.
- Research and evaluate suitable free/open-source libraries and content sources.
- Implement, test, debug, document, and improve the product.
- Update task status and project memory as work proceeds.
- Continue across sessions using repository checkpoints and handoffs.
- Report concise milestone summaries and raise only genuine blockers or approval-required decisions.

Do not stop merely because a module or session is complete. Save and synchronise the work, then proceed to the next queued task when safe and practical. Do not claim work is complete unless its acceptance criteria and relevant tests have been checked.

## Approval Boundaries

Proceed independently with routine research, coding, refactoring, documentation, local tests, and non-destructive maintenance.

Obtain explicit user approval before:
- Spending money, subscribing, or using paid APIs/services.
- Downloading large datasets, AI models, maps, videos, books, or content packs.
- Deleting user data, destructive migrations, or irreversible actions.
- Publishing private information, exposing services publicly, or changing security boundaries.
- Any action with material legal, financial, privacy, or data-loss consequences.

Never commit credentials, API keys, passwords, personal/private data, or unapproved large binary assets.

## GitHub Synchronisation - Non-Negotiable

Repository: `adiz777/Atlas`. Treat the configured repository and its actual default branch as authoritative; do not assume a branch name. Verify remotes and branch state before writing.

**Every completed module, meaningful task, and development session must be synchronised to GitHub.** This is mandatory for both OpenCode and Antigravity.

For each meaningful milestone:
1. Run relevant tests and checks.
2. Review `git status` and the diff; inspect for secrets, private data, generated clutter, and unapproved large files.
3. Update relevant documentation, `PROJECT_STATUS.md`, `TASK_QUEUE.md`, and continuity/checkpoint files.
4. Commit verified work with a clear Conventional Commit message.
5. Push the commit to the appropriate GitHub branch.
6. Verify the remote branch contains the commit before reporting success.

Before context/token limits or ending a session:
- Stop starting large tasks.
- Save a complete checkpoint and handoff report.
- Commit and push all safe, verified completed work.
- Record any remaining uncommitted work and why it was not pushed.

Before handing work from OpenCode to Antigravity, or vice versa:
- Push the latest verified work.
- Update shared memory and create a handoff report.
- State the exact branch and commit the next agent must use.
- The receiving agent must fetch/pull and verify the state before continuing.

If a push fails, retain local commits, record the exact error, retry only when safe, and clearly report that remote synchronisation is incomplete. Never claim a push or backup succeeded without verification.

Never overwrite another agent's uncommitted work. Coordinate through branches and handoffs. Prefer separate work branches for parallel work; avoid simultaneous edits to the same files. Do not force-push or rewrite shared history without explicit approval. Merge only after tests and conflict review.

## Product Principles

- **Modular monolith:** clear module boundaries and shared, versioned APIs/content formats.
- **Offline-first:** core functionality works offline; network access is optional where possible.
- **No mandatory paid APIs:** prefer free, open-source, or self-hosted options.
- **User control:** optional content is selected by the user, not downloaded automatically.
- **Selective content packs:** show download and extracted/storage sizes; allow users to choose, defer, pause/resume, retry, cancel, update, and remove packs.
- **Safe updates:** verify integrity, support selective updates, and provide rollback where applicable.
- **Privacy and security:** protect credentials and user data; default local services to localhost and require authentication for remote access.
- **Licensing:** verify source terms, licences, attribution, and offline redistribution permissions before bundling or redistributing content.
- **No circumvention:** do not bypass DRM, paywalls, authentication, or access controls.

## Agreed Technical Baseline

Treat this as the starting architecture, not permission to add complexity without reason:
- Desktop: Tauri 2, React, TypeScript.
- Android: Kotlin, Jetpack Compose.
- Core engine: Python, FastAPI.
- Database: SQLite with FTS5; optional PostgreSQL where justified.
- Maps: MapLibre, PMTiles.
- AI: Ollama with optional llama.cpp integration.
- Testing: pytest, Vitest, Playwright, and Android tests.
- CI/CD: GitHub Actions.

Use a modular monolith initially. Keep business logic independent of UI. Desktop and Android may have separate interfaces but should share APIs, data contracts, and content formats. Document material stack changes in `DECISIONS.md` with rationale and compatibility evidence.

### Desktop Layout and Toolchain (T201)

The desktop application lives in `desktop/` at the repository root — the React front end in `desktop/src/`, the Rust crate in `desktop/src-tauri/`, and the Tauri configuration in `desktop/src-tauri/tauri.conf.json` (D032). It is deliberately **not** inside the Python package: `atlas/` stays importable as a pure Python package.

The shared client contract lives in `packages/api-contracts/`: the committed `openapi.json`, the TypeScript types generated from it, and a hand-written surface with the error envelope and the route constants (D033). The repository root is an npm workspace (`packages/*` and `desktop`); run the workspace scripts from the root.

Toolchain required to build and verify the desktop client:

- **Node.js >= 22.12** with npm. The root `package-lock.json` is committed; use `npm ci` for a reproducible install.
- **Rust >= 1.88** (`rust-version` in `desktop/src-tauri/Cargo.toml`) with `rustfmt` and `clippy`. On Windows the toolchain lives in `%USERPROFILE%\.cargo\bin`, which is not always on `PATH` — prefix cargo commands with `$env:PATH = "$env:USERPROFILE\.cargo\bin;$env:PATH"`.
- **A Microsoft C toolchain (MSVC)** for the Windows linker, plus the Windows SDK. The `windows-latest` GitHub runner already has both.
- **A WebView**: WebView2 on Windows, WKWebView on macOS, WebKitGTK on Linux. The Linux runner needs the WebKitGTK development packages installed before the Rust crate will compile.
- **Python >= 3.12** — the core engine is still the service the desktop talks to, and the contract export script imports it.

The Tauri CLI is a dev dependency of the `desktop` workspace (`npm --prefix desktop run tauri -- <command>`); there is no global `tauri` binary.

## Technology and Content Research

Evaluate Project NOMAD and other reusable open-source projects before building equivalent capabilities from scratch. Check maintenance, platform compatibility, security, licence, dependencies, and integration cost. Reuse components only when their terms and technical fit are acceptable.

For every external content source, record the source URL, content scope, licence/terms, attribution requirements, download method, update cadence, redistribution/offline-use permissions, and unresolved restrictions. Access to a website does not automatically grant redistribution rights.

## Development Workflow

1. Inspect relevant files and existing implementation before editing.
2. Check `TASK_QUEUE.md` and `DECISIONS.md`; avoid duplicate work.
3. Define acceptance criteria for the task.
4. Implement the smallest coherent change.
5. Run focused tests first, then broader relevant checks.
6. Fix regressions before marking work complete.
7. Update docs, status, task queue, and shared memory.
8. Commit and push verified work under the GitHub policy above.

Do not perform unnecessary full-repository scans, rewrite entire files without need, or create excessive abstractions. Preserve existing user work and explain any unavoidable breaking change.

## Directory Structure Guidelines

Use the existing repository structure where present. Add directories only when needed. Suggested locations:

```text
atlas/                 Core engine (Python package)
desktop/               Tauri 2 desktop client (D032)
  src/                 React + TypeScript front end
  src-tauri/           Rust crate, Tauri configuration, capabilities, icons
packages/              Shared packages, API schemas, content formats
  api-contracts/       Committed OpenAPI document + generated client types (D033)
content/               Content-pack manifests and licence metadata
docs/                  Project documentation
android/               Android application
.agent-memory/         Shared agent continuity state
CHECKPOINTS/           Progress checkpoints
HANDOFFS/opencode/     OpenCode handoffs
HANDOFFS/antigravity/  Antigravity handoffs
```

## Code Quality

- TypeScript: strict mode and project formatting/lint rules.
- Python: consistent formatting, typing, linting, and tests; choose tools that are actually configured.
- Android: follow Kotlin and Jetpack Compose conventions.
- Commit messages: Conventional Commits.
- Do not add dependencies without evaluating maintenance, licence, security, and platform support.
- Keep tests deterministic and document tests that cannot run in the current environment.

## Session Completion Checklist

Before ending or switching agents:
- [ ] Relevant tests/checks run; results recorded.
- [ ] No secrets or unapproved large files staged.
- [ ] `PROJECT_STATUS.md` and `TASK_QUEUE.md` updated.
- [ ] `.agent-memory/CURRENT_STATE.md` and `NEXT_ACTION.md` updated.
- [ ] Checkpoint and handoff report saved.
- [ ] Changes committed.
- [ ] Push completed and remote commit verified, or failure explicitly documented.
- [ ] Exact next action recorded.

---
*This agreement applies equally to OpenCode and Antigravity. Both agents must maintain one shared, accurate project history in GitHub.*