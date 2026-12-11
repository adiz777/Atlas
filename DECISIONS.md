# Project ATLAS - DECISIONS.md

## Record of Key Architectural Decisions

Each entry includes the decision, alternatives considered, and the rationale.

### D001: Modular Monolith vs Microservices
- **Decision**: Modular monolith with shared versioned APIs
- **Alternatives**: Full microservices architecture, monolithic single app
- **Rationale**: 
  - Reduces operational complexity for a desktop+mobile app
  - Shared database (SQLite) avoids inter-service network latency
  - Easier debugging and deployment for a small team
  - Can extract services later if needed (strangler fig pattern)
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D002: Tauri 2 + React for Desktop
- **Decision**: Tauri 2 with React + TypeScript
- **Alternatives**: Electron, Blazor, Flutter desktop, Tauri + Svelte
- **Rationale**:
  - Smaller binary footprint (uses system webview, not bundled Chromium)
  - Leverages existing React/TS skills
  - Better native integration and performance
  - No mandatory paid APIs (unlike some cross-platform solutions)
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D003: Python FastAPI for Core Engine
- **Decision**: Python + FastAPI for backend/core engine
- **Alternatives**: Node.js/Express, Go, Ruby on Rails, FastAPI alternative: Flask
- **Rationale**:
  - Python ecosystem best for AI/ML integration (Ollama, llama.cpp)
  - FastAPI: automatic OpenAPI docs, type validation, async support
  - Extensive library support for SQLite, FTS5, cryptography
  - Development velocity balanced with production readiness
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D004: SQLite with FTS5 as Primary Database
- **Decision**: SQLite with FTS5 as primary; optional PostgreSQL
- **Alternatives**: PostgreSQL-only, MySQL, MongoDB, embedded LMDB
- **Rationale**:
  - Offline-first: SQLite embeds locally, no server required
  - FTS5: Full-text search natively in SQLite
  - Zero-config deployment for desktop users
  - PostgreSQL optional for multi-user/sync scenarios
  - Avoids NoSQL complexity when relational model suffices
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D005: MapLibre + PMTiles for Mapping
- **Decision**: MapLibre rendering + PMTiles vector tile format
- **Alternatives**: Mapbox GL JS, HERE Maps, Google Maps, OpenLayers, vector tiles from proprietary services
- **Rationale**:
  - Fully open source, no vendor lock-in
  - PMTiles: Google's portable vector tile format, offline-capable
  - No mandatory paid APIs (Mapbox free tier limitations)
  - Self-hosted tile server possible with PMTiles
  - Works across all target platforms
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D006: Ollama + Optional llama.cpp for AI
- **Decision**: Ollama as primary AI runtime; llama.cpp as optimization/fallback
- **Alternatives**: OpenAI API, Anthropic API, local GGUF via server, huggingface transformers
- **Rationale**:
  - Offline-first: models run locally, no internet required after download
  - No mandatory paid APIs (satisfies non-negotiable requirement)
  - Ollama: simplified model management, GPU/CPU auto-detection
  - llama.cpp: CPU inference support when no GPU available
  - User chooses model downloads (selective content-pack approach)
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D007: User-Selected Content Packs (No Automatic Download)
- **Decision**: Users individually choose and confirm each content pack download
- **Alternatives**: Auto-download on install, bundled all content, subscription-based unlock
- **Rationale**:
  - Satisfies: "No automatic downloading of optional content"
  - Satisfies: "Users choose individual content packs and cuisines"
  - Respects bandwidth and storage constraints
  - Enables selective module updates and rollback
  - Aligns with offline-first principle (user controls what's downloaded)
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D008: Show Download/Storage Sizes Before Confirmation
- **Decision**: Display estimated and actual download sizes before any content pack confirmation
- **Alternatives**: Download without preview, fixed-size bundles only
- **Rationale**:
  - User empowerment and informed consent
  - Storage planning on devices with limited space
  - Transparency around content origins and sizes
  - Prevents surprise data overages
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D009: Integrity Verification and Rollback for Modules
- **Decision**: SHA-256 hash verification + atomic updates with rollback on failure
- **Alternatives**: Simple file replacement, no verification, backup-only rollback
- **Rationale**:
  - Security: Prevents tampered or corrupted content execution
  - User trust: Visible integrity checks
  - Reliability: Rollback if update damages existing state
  - Selective updates: Per-module rather than monolithic
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D010: No DRM, Paywall, or Access-Control Circumvention
- **Decision**: Explicit prohibition of DRM, paywalls, or access-control bypass
- **Alternatives**: Usage-based licensing, timed trials, feature gating
- **Rationale**:
  - Satisfies all non-negotiable requirements collectively
  - Ethical stance: purchased/licensed content should work offline
  - Technical: Hard to enforce DRM in offline-first context
  - Legal: Must respect existing content licences separately
  - Alternative: License verification (check SPDX, attribution) without restriction
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D011: OS Credential Manager for Protecting Credentials
- **Decision**: Use OS-native credential storage (Windows Credential Manager, Keyring/secrets on macOS/Linux)
- **Alternatives**: Environment variables, encrypted config files, custom encrypted storage
- **Rationale**:
  - Security: Native OS integration is more secure than custom solutions
  - Convenience: User already authenticated to OS
  - Cross-platform: Standard libraries exist for all target OS
  - Satisfies: "Protect credentials and user data" requirement
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D012: Content Licence Verification Before Integration
- **Decision**: Verify SPDX license identifiers and attribution requirements before integrating any content
- **Alternatives**: No licence check, automatic acceptance of all contributions
- **Rationale**:
  - Legal compliance: Ensure redistributable licences
  - Attribution: Track and display required credits
  - Risk mitigation: Avoid redistributing non-free content as free
  - User trust: Transparent licence information displayed
- **Date**: 2026-12-11
- **Author**: Lead Architect