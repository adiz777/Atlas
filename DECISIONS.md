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

### D013: Environment-Sourced JWT Signing Key with Fail-Safe Production Startup
- **Decision**: The HS256 signing key comes from `ATLAS_SECRET_KEY`. Outside production a built-in development key is used with a `RuntimeWarning`; in production the process refuses to start unless an explicit key of at least 32 characters is supplied.
- **Alternatives**: Hard-coded key in source, key file on disk, asymmetric JWT (RS256/EdDSA), no signing key at all
- **Rationale**:
  - Security: a repository-visible signing key would let anyone mint valid tokens
  - Fail-safe: an unsigned or well-known-key deployment is a worse failure than a refused startup
  - Configuration layer is the single place that validates the algorithm, so algorithm confusion (`alg: none`, RS256→HS256 key confusion) is impossible
  - HS256 chosen over RS256 for the desktop/Android topology, where there is no separate verification key distribution problem; revisiting this when a remote home-server tier is added
- **Consequence**: `get_settings()` resolves lazily rather than at import time, so a changed environment is picked up without a module reload
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D014: bcrypt over SHA-256 Pre-Hash to Avoid Password Truncation
- **Decision**: Passwords are hashed with `bcrypt(SHA-256(password))`, where the 32-byte digest is base64-encoded to a 44-byte ASCII string before bcrypt is applied.
- **Alternatives**: Plain `bcrypt(password)`, Argon2id, scrypt, PBKDF2, passlib `CryptContext`
- **Rationale**:
  - bcrypt silently truncates input beyond 72 bytes, which would make two long passphrases sharing a 72-byte prefix interchangeable
  - Pre-hashing with SHA-256 fixes the truncation without weakening the slow KDF
  - `bcrypt` was chosen over Argon2id to avoid an additional native dependency; the KDF choice is recorded here so it can be revisited if a native build dependency becomes acceptable
  - passlib was dropped: it was installed but redundant, and passlib 1.7.4 does not support the current bcrypt releases cleanly
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D015: Database-Backed API Keys with a Non-Secret Lookup Prefix
- **Decision**: API keys are stored as a SHA-256 hash plus a short, random, non-secret prefix. The plaintext key (`atlas_<prefix>_<secret>`) is returned exactly once at creation and is never recoverable afterwards.
- **Alternatives**: Storing plaintext keys, storing reversible ciphertext, opaque UUIDs with no lookup index, external secret managers
- **Rationale**:
  - A database dump does not yield usable credentials
  - The prefix narrows the candidate set before verification; verification itself uses `hmac.compare_digest` and every candidate is checked so the work performed does not depend on where a match sits
  - No mandatory external service — consistent with the offline-first, no-paid-API constraint
  - The prefix length is bounded by configuration (4-32 characters) so the index can neither collapse nor become needlessly distinctive
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D016: Token Revocation by JTI plus Account Token Version
- **Decision**: Two mechanisms invalidate an access token. Logout records the token's `jti` in a `revoked_tokens` table. A password change increments `users.token_version`, and every token carries the version it was minted under as a `ver` claim.
- **Alternatives**: Short-lived tokens only, a server-side session table, a denylist keyed by token hash, token introspection on every request
- **Rationale**:
  - Logout must take effect immediately, not when the token happens to expire
  - A password change must invalidate every outstanding token; the `jti` denylist alone would not do this without enumerating all live tokens
  - The `jti` denylist rows carry the token expiry so stale rows can be pruned without a full scan
  - Both checks are local SQLite lookups, so no network round-trip is added to request handling
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D017: Role Resolution Against the Database, Not Token Claims
- **Decision**: Authorization reads role assignments from the database on every request. Roles embedded in the token are informational only.
- **Alternatives**: Trust the token's role claim, cache roles in the token, maintain a separate permission service
- **Rationale**:
  - A role change or deactivation must take effect immediately, not at the next token expiry
  - Keeps the revocation surface small: there is only one source of truth for privileges
  - The token still carries the role list so that clients can render UI without a second round-trip
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D018: Ruff, mypy and bandit as the Python Quality Gates
- **Decision**: Ruff is the single formatter and linter, mypy is the type checker, bandit is the security scanner. The earlier plan of black + isort was replaced.
- **Alternatives**: black + isort + flake8 + pylint, no type checking, security review by inspection only
- **Rationale**:
  - Ruff covers formatting, import order and linting in one fast tool, so the pipeline stays simple and fast enough to run on every push
  - mypy catches contract drift that tests miss, especially at the FastAPI dependency boundary
  - bandit gives a repeatable security gate rather than relying on review discipline
  - Every gate runs in CI on push and pull request, and a failing gate fails the job
- **Consequence**: Python baseline raised to 3.12+ because the numpy stubs in the pytest import graph require 3.12 syntax
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D019: Explicit Table Names and a Real Alembic Baseline Migration
- **Decision**: Every SQLModel table declares an explicit `__tablename__`, and the Alembic history starts from a single hand-reviewed baseline migration that creates every table, index, unique constraint, the FTS5 virtual table and its sync triggers — with a working downgrade.
- **Alternatives**: Rely on SQLModel's generated singular table names, generate migrations with `alembic revision --autogenerate`, keep an empty baseline migration
- **Rationale**:
  - SQLModel's default names are singular (`user`, `content`); foreign keys declared as `users.id` would not resolve
  - The previous baseline migration was a no-op, so a database created from migrations did not match the schema the application expected
  - A hand-reviewed baseline is reviewable and deterministic; autogenerate output is easy to approve without reading
  - The downgrade is exercised in CI, so a broken rollback is caught before it is needed
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D020: Contract Error Envelope Scoped to the Versioned API
- **Decision**: Versioned endpoints under `/api/v1` and `/api/v2` answer every failure with the contract envelope `{"error": {"code", "message"}}`. The `/auth` surface keeps FastAPI's default `{"detail": ...}` body. The bridge lives in `atlas/core/api/errors.py`.
- **Alternatives**: Rewrite the `/auth` responses to the new envelope, apply the envelope to every route including `/auth` and `/health`, leave the contract standards as an unimplemented aspiration and record the deviation
- **Rationale**:
  - `atlas/core/api/versioning.py` (T103) specifies the envelope; leaving it unimplemented is silent contract drift, which is exactly what the standards forbid
  - T105 shipped the `/auth` contract and 14 test assertions against `{"detail": ...}`; rewriting it in T106 would have broken a published contract for no functional gain
  - Scoping by URL prefix keeps the versioned contract enforceable while leaving the pre-existing surface untouched — the two surfaces do not drift apart silently, they are explicitly partitioned
  - Routing by prefix means a future `/api/v3` must be added to `VERSIONED_API_PREFIXES` deliberately, rather than inheriting the contract by accident
- **Consequence**: `ApiError` carries a machine-readable `code` alongside the HTTP status, so a client can branch on `ERR_CONTENT_NOT_FOUND` rather than parsing a message string
- **Resolves**: I01
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D021: Content Reads Are Public, Content Writes Require Authentication
- **Decision**: Content read endpoints (`list`, `get`, `search`, and the v2-only `stats` and `tags`) are reachable without credentials. Content write endpoints (`create`, `update`, `delete`) require an authenticated user via `Depends(with_scopes(UserRole.AUTHENTICATED))`.
- **Alternatives**: Require authentication for every content route, require authentication for reads only when the engine is bound to a non-localhost address, leave the policy unstated
- **Rationale**:
  - ATLAS is an offline-first, single-user-on-own-machine platform: the desktop and Android clients render content locally, and requiring a token to read local content would add ceremony without adding confidentiality
  - The write path is the one that mutates shared state, so it is the one that needs the identity trail — attribution, revocation and auditability all flow from the authenticated user
  - `with_scopes` is a dependency *factory*, so the policy is declared once at the route and can be tightened per route later (e.g. editor-only updates) without touching the service layer
  - Stating the policy explicitly means a future remote/home-server tier can tighten reads in one place instead of discovering an undocumented assumption
- **Consequence**: The policy is enforced by the route definitions, not by the service layer, so the service remains usable by any trusted local caller
- **Resolves**: I02
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D022: The FTS5 Index Has Exactly Two Owners
- **Decision**: The `content_fts` virtual table and its three sync triggers are created by exactly two idempotent owners: the runtime bootstrap in `atlas/core/db/base.py` and the Alembic baseline migration. No third owner is introduced.
- **Alternatives**: Add a dedicated FTS5 migration separate from the baseline, let the service layer create the index on demand, drop the runtime bootstrap and rely on Alembic exclusively
- **Rationale**:
  - The runtime bootstrap covers developer workflows where `create_db_and_tables()` runs without a migration step; the migration covers deployed and migrated databases. Both paths are real, so both must provision the index
  - A third owner would make it possible for three code paths to disagree about the trigger definitions, and FTS5 drift is silent — search returns stale or empty results with no error
  - Keeping the definitions in one place per owner, and keeping both idempotent, means running either owner twice is harmless
- **Consequence**: Changes to the FTS5 schema must be applied to both owners in the same change, and the migration round trip in CI keeps them honest
- **Resolves**: I03
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D023: The Content Service Layer Has No Framework Dependencies
- **Decision**: `atlas/core/services/content.py` owns content persistence, validation, tag handling, pagination, sorting and FTS5 search. It imports no FastAPI, no HTTP types and no request/response schemas. It raises typed domain errors carrying a `status_code` and a machine-readable `code`, and the API layer translates those into HTTP responses.
- **Alternatives**: Put persistence and search in the route handlers, let the service raise `HTTPException` directly, split the logic across a repository and a service
- **Rationale**:
  - The desktop client, the Android client and any future local tool need the same content rules; a service that raises `HTTPException` cannot be called from outside HTTP without dragging in a framework it does not use
  - The service raises a domain error and the API maps it — there is exactly one place where a domain error becomes a wire response, so the status/code mapping cannot drift between routes
  - A single service module is sufficient at this size. A repository/service split would add an indirection layer that currently carries no independent decision
- **Consequence**: The service is directly testable without a `TestClient`, which is how `tests/test_content.py` covers the business rules
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D024: Content Packs Are Installed Under `content/packs/[id]/`, With Cuisine Kept as Metadata
- **Decision**: An installed pack lives in `content/packs/<pack_id>/` (for example `content/packs/atlas.italian.v1/`), holding `manifest.json`, `data/`, `hash.txt` and the verified `pack.zip`. The cuisine grouping is recorded in the `cuisines` manifest field and the `content_packs` table, not in the directory name.
- **Alternatives**: Install under `content/packs/<cuisine>/` as sketched in the "Per-Cuisine Content Pack Organization" section of `ARCHITECTURE.md`, install under `content/packs/<cuisine>/<pack_id>/`, keep both layouts in parallel
- **Rationale**:
  - `ARCHITECTURE.md` and `ROADMAP.md` both specify `content/packs/[id]/` in the normative *Download Workflow* and *Rollback Procedure* sections; the per-cuisine directory tree is a sketch in a descriptive section and directly contradicts them
  - The manifest format allows a pack to declare several cuisines (`"cuisines": ["italian", "mexican"]`). A pack with two cuisines has no single cuisine directory, so the per-cuisine layout cannot represent the format it is meant to store
  - Two packs from the same cuisine would collide in a cuisine-named directory, since the pack id carries a version label (`atlas.italian.v1`) and the cuisine alone is not unique
  - The rollback procedure has to name one directory to delete. With `[id]` the deletion target is derivable from the pack row alone, so the rollback never has to guess
  - Cuisine selection is a *query* concern ("show me the Mexican packs"), and the `content_packs` table already indexes and filters on it
- **Consequence**: The per-cuisine tree in `ARCHITECTURE.md` and `ROADMAP.md` is corrected to describe the `[id]` layout, and the enable/disable-by-cuisine behaviour moves to the data layer where it can be expressed without a filesystem constraint
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D025: Licence Validation Uses a Curated SPDX Identifier Set
- **Decision**: `atlas/core/services/content_packs.py` validates licence identifiers against a curated set of the SPDX identifiers ATLAS actually supports (CC BY, CC BY-SA, CC0, ODbL, MIT, Apache, and the copyleft/non-commercial variants), rather than against the full SPDX licence list.
- **Alternatives**: Add the `license-expression` or `spdx-tools` package and validate against the complete SPDX list, vendor the full SPDX list, accept any syntactically plausible identifier and flag it for human review
- **Rationale**:
  - The full SPDX list is roughly 600 identifiers and a heavyweight dependency for a check that ATLAS performs against a handful of content sources audited in T002
  - An identifier that is not in the curated set is *rejected*, not silently accepted, so the failure mode is a refused pack rather than an unreviewed licence
  - The set is published by the API (`GET /api/v2/content-packs/license-policy`), so the client can show the user exactly which licences are acceptable and what each one demands
  - The deprecated `GPL-2.0` / `GPL-3.0` / `AGPL-3.0` spellings are accepted and canonicalised to the `-only` form, and the underscore spelling used by `ROADMAP.md` (`CC_BY_4.0`) is accepted alongside the hyphen spelling used by `ARCHITECTURE.md` (`CC-BY-4.0`) — the two documents disagreed, and the parser follows the identifier rather than the document
- **Consequence**: Adding a licence means adding it to the curated set; it is a one-line change with a licence-category consequence that must be decided, not a bulk import
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D026: The Core Engine Ships a Local-Only, Opt-In Pack Transport
- **Decision**: The content-pack orchestrator has no transport until `ATLAS_CONTENT_PACK_SOURCE` is set, and the only transport shipped with the engine is `LocalPackSource`, which reads from a local directory. A network transport is not part of the core engine.
- **Alternatives**: Ship an HTTP transport that fetches the manifest `url` by default, make the local transport the only option with no configuration at all, build the network transport but leave it disabled by default
- **Rationale**:
  - The approval boundary forbids downloading large datasets and unapproved assets without explicit approval, and a default-on HTTP transport would fetch third-party content the moment a pack was confirmed
  - `ARCHITECTURE.md` describes the manifest `url` as being for *initial pack registration*, not for automatic download; the download source is the registered content-pack registry, which is a deployment decision rather than a core-engine decision
  - The orchestrator depends on the `PackSource` protocol, not on a concrete transport, so a network transport can be added later — in the desktop app, in a home-server deployment — without touching the download, verification or installation logic
  - With no source configured, a download is refused with `ERR_PACK_SOURCE_UNAVAILABLE` rather than failing obscurely, so an operator can tell the difference between "not configured" and "not found"
- **Consequence**: The test suite exercises the full download path against a local fixture mirror and never reaches the network; a pack cannot be downloaded by accident
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D027: The Pack State Models the Current Request, Not the Physical Presence
- **Decision**: The `content_packs.state` column describes the lifecycle of the current *request* for a pack. Whether content is physically present on disk is recorded separately by `install_path` and `installed_version`. An installed pack may hold the `installed` state while a newer version is on offer, and confirming that update moves it to `confirmed` — so the update re-enters the same confirmation gate as a first-time download.
- **Alternatives**: Make `state` a strict "what is on disk" enum, add a second `requested_version` column and keep `state` purely physical, model the request and the installation as two separate tables
- **Rationale**:
  - One enum that tries to describe both "what the user asked for" and "what is on disk" needs contradictory values such as `installed-and-pending-update`; the state machine then has to special-case them
  - `installed_version` already answers the physical question, and it is the field the update comparison needs
  - The rollback procedure is only correct if it can restore the previous installation. That requires the previous *installation facts* to be captured separately from the request state, which is exactly how the rollback snapshot is built
  - A second table would add a join to every read for no benefit at this size — the offered manifest and the installed manifest are the same row with two version columns
- **Consequence**: `state` is not a cache of "is this pack installed"; clients must read `install_path` or `installed_version` for that. The distinction is documented on the column and in the service docstrings
- **Date**: 2026-12-11
- **Author**: Lead Architect