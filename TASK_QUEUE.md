# Project ATLAS - TASK_QUEUE.md

## Phase 0: Foundation (Current - IN PROGRESS)

### Priority Order
Phase 0 tasks are ordered by dependency - each task builds on the previous.

---

### T001: Research Project NOMAD — RESEARCH PENDING
- **Description**: Research Project NOMAD and identify reusable open-source components
- **Dependencies**: None
- **Acceptance Criteria**: 
  - List of NOMAD components evaluated
  - Reusable components identified and documented
  - Licensing compatibility verified
- **Owner**: Lead Architect
- **Status**: NOT_STARTED
- **Tags**: research, nomad, open-source, reuse

---

### T002: Audit Content Sources, Licences, Attribution and Offline Redistribution Permissions — RESEARCH PENDING
- **Description**: Audit content sources, licences, attribution and offline redistribution permissions
- **Dependencies**: None
- **Acceptance Criteria**:
  - Content source catalogue with licence status
  - Attribution requirements documented per source
  - Offline redistribution permissions catalogued
  - Ineligible sources flagged with rationale
- **Owner**: Lead Architect / Legal Compliance
- **Status**: NOT_STARTED
- **Tags**: research, licences, attribution, offline-redistribution, compliance

---

### T003: Design Modular Content-Pack and Download-Management System — DESIGN PENDING
- **Description**: Design the modular content-pack and download-management system
- **Dependencies**: T001 (NOMAD research), T002 (licence audit)
- **Acceptance Criteria**:
  - Content-pack JSON manifest format specified
  - Download workflow with user confirmation steps
  - Size display before confirmation
  - Integrity verification (SHA-256) protocol
  - Rollback procedure on verification failure
  - Per-cuisine content pack organization
- **Owner**: Lead Architect
- **Status**: NOT_STARTED
- **Tags**: content-pack, download-management, integrity, rollback

---

### T004: Prepare Full Implementation Roadmap — RESEARCH PENDING
- **Description**: Prepare the full implementation roadmap covering all phases
- **Dependencies**: T001, T002, T003 (must be completed first)
- **Acceptance Criteria**:
  - Phase 0-3 breakdown with milestones
  - Resource estimation per phase
  - Risk register with mitigations
  - Dependencies map between phases
  - Go/no-go criteria for phase transitions
- **Owner**: Lead Architect
- **Status**: NOT_STARTED
- **Tags**: roadmap, implementation-planning, milestones

---

### T005: Establish Persistent Agent Memory, Checkpoints and Handoff Documentation — SETUP PENDING
- **Description**: Establish persistent agent memory, checkpoints and handoff documentation for OpenCode and Antigravity
- **Dependencies**: T001 (some research may inform)
- **Acceptance Criteria**:
  - PROJECT_STATUS.md updated with checkpoints
  - Session handoff template documented
  - Checkpoint save/load procedure defined
  - Cross-session context preservation strategy
  - AGENTS.md verified as authoritative
- **Owner**: Lead Architect
- **Status**: NOT_STARTED
- **Tags**: agent-memory, checkpoints, handoff, persistency

---

### T006: Set Up CI/CD Baseline with GitHub Actions — SETUP PENDING
- **Description**: Set up CI/CD baseline with GitHub Actions for build, test, lint
- **Dependencies**: Repository initialized (complete)
- **Acceptance Criteria**:
  - CI workflow: Ubuntu + Windows + macOS build matrix
  - Test pipeline: pytest, Vitest execution
  - Linting: black, isort, eslint integration
  - Artifact publishing on release
  - PR comment with build status
- **Owner**: Lead Architect / DevOps
- **Status**: NOT_STARTED
- **Tags**: ci-cd, github-actions, automation

---

## Phase 1: Core Engine (Planned)

### T101: Python FastAPI Core Engine — PLANNED
### T102: SQLite with FTS5 Database Schema — PLANNED
### T103: API Versioning and Contract Design — PLANNED
### T104: Authentication and Authorization Model — PLANNED

## Phase 2: Desktop (Tauri 2) (Planned)

### T201: Tauri 2 Project Scaffold — PLANNED
### T202: React + TypeScript UI Component Library — PLANNED
### T203: Offline-First State Management — PLANNED

## Phase 3: Android (Kotlin + Jetpack Compose) (Planned)

### T301: Android Project Scaffold — PLANNED
### T302: Jetpack Compose UI Component Library — PLANNED
### T303: Offline Data Sync — PLANNED

## Phase 4: Content Packs (Planned)

### T401: Content-Pack Manifest Format — PLANNED
### T402: Download Workflow with User Confirmation — PLANNED
### T403: Integrity Verification and Rollback — PLANNED

## Phase 5: AI Integration (Planned)

### T501: Ollama Integration — PLANNED
### T502: llama.cpp Fallback — PLANNED

---

## Legend
- **RESEARCH PENDING**: Investigation and evaluation needed
- **DESIGN PENDING**: Architecture/format design needed
- **SETUP PENDING**: Tooling/infrastructure setup needed
- **PLANNED**: Scheduled for future execution

---
*Task queue is authoritative. Do not start Phase 1 work until Phase 0 is complete.*