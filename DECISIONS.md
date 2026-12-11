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

### D028: Version Comparison Follows SemVer 2.0.0 Precedence
- **Decision**: The offered `version` and the recorded `installed_version` are compared with a SemVer 2.0.0 parser implemented in the service layer (`parse_version`, `compare_versions`, `is_newer_version`). Build metadata is ignored, prerelease identifiers rank below the associated release and are compared identifier by identifier — numeric identifiers numerically, alphanumeric identifiers in ASCII order. A version that does not parse is never treated as newer.
- **Alternatives**: Compare the version strings lexicographically, compare only the numeric `major.minor.patch` components, adopt a third-party SemVer library, and treat a malformed version as "newer" so the user is offered it anyway
- **Rationale**:
  - A lexicographic comparison makes `1.10.0` *older* than `1.9.0` because `"1"` sorts before `"9"`. That is the exact bug the acceptance criteria call out, and it would silently hide a real update
  - Comparing only `major.minor.patch` discards the prerelease information the manifest format already carries, so a `1.0.0-rc.1` release would be treated as identical to `1.0.0`
  - The curated-identifier precedent set by D025 applies here too: a small, dependency-free parser is auditable and adds no supply-chain surface to a module whose whole purpose is to verify what it downloads
  - Failing closed on an unparseable version is the safe direction — a pack is never offered as an update on the strength of a string the engine could not understand
- **Consequence**: `compare_versions` returns `-1`, `0` or `1` and raises `InvalidVersionError` on a malformed input; `is_newer_version` swallows that error and returns `False`. The SemVer rules are covered by a parameterised test over ten precedence pairs
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D029: The Installed Digest Is Recorded Separately From the Offered Digest
- **Decision**: `content_packs` carries two digest columns. `expected_hash` describes the version currently on offer (the manifest hash); `installed_hash` records the digest of the archive that is actually on disk. The start-up integrity sweep compares the file against `installed_hash`, never against `expected_hash`.
- **Alternatives**: Compare the installed file against `expected_hash` and treat a mismatch as corruption, keep only one digest and overwrite it when a new manifest is registered, store the installed digest in the on-disk `hash.txt` only
- **Rationale**:
  - Registering a newer manifest changes `expected_hash` while the installed files are untouched. Comparing against `expected_hash` would therefore declare a perfectly good installation corrupted the moment a new version is offered — and the rollback would delete a pack the user never broke
  - Overwriting a single column loses the ability to answer "is what I have the thing I think I have?", which is the whole point of the integrity protocol
  - The on-disk `hash.txt` cannot be the source of truth for the sweep: it is part of the installed payload, so a tamperer who rewrites it would defeat the check. The digest has to live outside the payload it protects
- **Consequence**: The additive migration `d5b9c3e2f8a4` adds the nullable `installed_hash` column; `expected_hash` keeps its meaning. A test registers a newer manifest over a good installation and proves the sweep still accepts it
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D030: Per-Cuisine Enablement Is a Preference Row, and the Pack Flag Is Denormalised
- **Decision**: The user's enable/disable choice per cuisine lives in its own `cuisine_preferences` table — one row per cuisine, absent row meaning "enabled", so only the choices actually made are stored. `content_packs.enabled` is a denormalised flag recomputed from the preferences whenever a preference changes or a manifest is registered: a pack is enabled when *any* of its cuisines is enabled.
- **Alternatives**: Store the enablement as a flag on the pack row only, store a list of disabled cuisines in a single settings row, add a join table of pack-to-cuisine with an enabled column, keep the preference in the settings JSON
- **Rationale**:
  - The choice is made per *cuisine*, not per pack, so it must survive a pack being added, removed or re-registered. A flag on the pack row would lose the user's intent every time the catalogue changed
  - An absent row meaning "enabled" keeps the table proportional to the user's actual choices rather than to the size of the catalogue
  - A pack may declare several cuisines, so "the pack is enabled" is not a single cuisine's state — it is the disjunction over its cuisines. Storing that disjunction on the pack row makes the listing endpoint a cheap indexed query instead of a JSON parse per row, which is what the desktop and Android clients need
  - The denormalised flag is derived state, so it is always recomputed from the source of truth and never written by hand
- **Consequence**: The additive migration `d5b9c3e2f8a4` adds the table and the `enabled` column plus its index. `GET /content-packs?enabled_only=true` and the status surface honour the preference, and a pack registered after a cuisine was disabled is disabled from the start
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D031: The Start-Up Integrity Sweep Is an Explicit Service Call
- **Decision**: The start-up integrity sweep is `ContentPackOrchestrator.verify_installed_packs(session)`. It is a plain method on the service layer, invoked by the client (or by an application lifespan hook) — never an import-time side effect and never a FastAPI dependency.
- **Alternatives**: Run the sweep from a module-level import in the service layer, register it as an `on_event("startup")` handler inside the service module, run it from the FastAPI lifespan hook, run it as a scheduled background job
- **Rationale**:
  - D023 requires the service layer to stay free of framework dependencies. An import-time side effect would need a database session, and the only convenient way to get one is the framework's session dependency — which would put FastAPI into the service layer
  - An import-time side effect is also hostile to testing and to the CLI: importing the module would mutate the database, so a test would have to import the module *before* preparing its fixtures
  - The sweep needs a configured install root, which is deployment configuration rather than a code-level constant, so the caller has to supply the orchestrator anyway
  - Exposing it as an endpoint as well as a method lets the desktop app trigger it explicitly at start-up and lets an operator re-run it on demand, which is what the audit trail wants
- **Consequence**: `verify_installed_packs` takes a session and returns a `StartupVerificationReport`; the method is entirely local (it never touches a `PackSource`) and is idempotent — a pack that was already rolled back is no longer installed, so a second sweep does not re-rollback it. The desktop client calls it at start-up; `POST /api/v{1,2}/content-packs/startup-verification` exposes the same call over HTTP
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D032: The Desktop Application Lives in `desktop/`, Not `atlas/tauri/`
- **Decision**: The Tauri 2 desktop application lives in `desktop/` at the repository root. The React front end is in `desktop/src/`, the Rust crate is in `desktop/src-tauri/`, and the Tauri configuration is in `desktop/src-tauri/tauri.conf.json`.
- **Alternatives**: `atlas/tauri/` as the roadmap originally suggested, `atlas/desktop/` inside the Python package, a separate repository for the client
- **Rationale**:
  - The roadmap's `atlas/tauri/` path and `atlas/desktop/src/` path contradicted each other, and the technical baseline lists `tauri/` as a *suggested* location. A decision had to be made rather than both carried
  - The desktop client is not part of the Python package. Putting it inside `atlas/` would make `atlas/` a mixed Python/JavaScript/Rust package, which would break the tooling of every other consumer of that package (pytest, mypy, ruff, the wheel build) and pollute the `atlas` namespace in the core engine
  - `desktop/` sits beside `packages/`, `atlas/`, `android/` and `content/` at the same level, which matches the directory-structure guidelines in `AGENTS.md` and keeps the npm workspace root at the repository root
  - `src-tauri/` is the layout the Tauri CLI itself expects and generates; `desktop/src-tauri/` makes `tauri build`, `tauri dev` and `tauri icon` work without a wrapper
  - A separate repository would break the "GitHub is the shared source of truth" rule in `AGENTS.md` and split the API contract from its server
- **Consequence**: The Python package remains importable as `atlas` with no JavaScript or Rust inside it; the npm workspace at the repository root lists `packages/*` and `desktop`; the Rust crate is `atlas-desktop` with the library target `atlas_desktop_lib` so integration tests can link it without the Windows subsystem entry point
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D033: The Shared API Contract Is a Committed OpenAPI Document Plus Generated Types
- **Decision**: The shared client contract lives in `packages/api-contracts/`. The package contains the core engine's own OpenAPI document (`openapi.json`), TypeScript types generated from it (`src/schema.d.ts`), and a hand-written surface (`src/index.ts`) with type aliases, the error envelope, and the route constants. `scripts/export_openapi.py` regenerates the document and `scripts/check_drift.py` fails when the committed document no longer matches the server.
- **Alternatives**: Hand-write the client types, publish an OpenAPI URL that the clients fetch at runtime, generate the types on every build without committing them, use a single `packages/api-types/` package holding both TypeScript and Python models
- **Rationale**:
  - The clients must bind to exactly what the server publishes. Exporting the server's *own* document removes the possibility of a hand-written type drifting away from the implementation — the drift check turns that from a runtime surprise into a CI failure
  - The document is committed rather than fetched at runtime because the clients must work offline. A client that needs the network to learn the contract cannot work without the network, which defeats the product's offline-first principle
  - The types are committed rather than generated on every build so that a consumer — the Android client in particular — can depend on a stable artefact without running the Python toolchain
  - The hand-written surface exists because the OpenAPI document cannot express the exception handlers: the ATLAS error envelope (`{"error": {"code", "message"}}`) is declared by hand and kept in step with `atlas/core/api/errors.py`
  - The route constants live in the shared package so the desktop and Android clients cannot disagree about a path and the Rust side can assert that every path it requests is on the published list
  - Kotlin clients generate from the same JSON with the standard OpenAPI generators, which is why the artefact is JSON rather than TypeScript-only
- **Consequence**: `npm run contracts:export` regenerates `openapi.json`, `npm run contracts:generate` regenerates `src/schema.d.ts` from it, and `npm run contracts:check` fails when the committed document has drifted. CI runs the drift check on every push
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D034: The API Key Lives in Rust and Is Resolved From the Environment First, Then the OS Credential Store
- **Decision**: The core engine API key is held by the Rust side of the desktop client only. It is resolved from the `ATLAS_DESKTOP_API_KEY` environment variable when that is set, and otherwise from the OS-native credential store (Windows Credential Manager, macOS Keychain, Secret Service on Linux) under the service `org.atlas.desktop`. It is attached to outgoing requests as `X-API-Key` and is never returned to the webview, never serialised into a command response, never written to disk and never logged.
- **Alternatives**: Ask the user for their password on every launch and mint a JWT in the webview, store the key in a plain file next to the application, keep the key in the webview's JavaScript memory, use only the OS credential store with no environment-variable path
- **Rationale**:
  - The webview is the least trusted part of the desktop client. A key held in JavaScript is reachable by any script that runs there, including anything injected into the rendered content. Holding it in Rust keeps the credential behind the IPC boundary
  - A file on disk would be a credential in the repository's blast radius: it would have to be gitignored, would be copied by backups and synchronisation tools, and would be read by anything running as the same user. The OS credential store is designed for exactly this and is what the roadmap asks for ("Credential storage integration (OS-native)")
  - The environment variable is read first because it is the path a developer and a CI job can use without touching the user's credential manager, and because a packaged application can be launched with an explicit key for a one-off diagnostic session
  - The key is wrapped in a `SecretString` whose `Debug` and `Display` implementations are opaque, so an accidental `{:?}` in a log statement cannot leak it. A unit test asserts the rendered output contains no part of the secret
  - `ATLAS_SECRET_KEY` (the JWT signing key) is a separate concern and is never resolved by the desktop client; only the API key is
- **Consequence**: `resolve_api_key()` returns `Option<SecretString>` — a missing key is not an error, because the health endpoint works without one and the authenticated commands report the missing credential themselves. The credential never crosses the IPC boundary
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D035: The Core Engine Is Spawned with a Fixed Argument List and an Explicit Environment Allow-List
- **Decision**: When the desktop client owns the core engine process, it starts it with `std::process::Command`: the program is a Python interpreter named by configuration, the arguments are a fixed template (`-m uvicorn atlas.core.app:app --host 127.0.0.1 --port <port>`) assembled one argument per call, and the child environment is cleared with `env_clear()` and repopulated from two explicit allow-lists — twelve inherited variables the platform loader needs and eight `ATLAS_*` configuration variables. The Tauri shell plugin is not a dependency of the crate at all.
- **Alternatives**: Use `tauri-plugin-shell` and let the webview invoke a command, build a shell command string and run it through `cmd.exe`/`sh -c`, inherit the whole environment, spawn the engine from the webview
- **Rationale**:
  - A shell plugin would put command execution in reach of the webview. Even with a per-command allow-list, the plugin's surface is the well-known route to a desktop client's command-injection vulnerability, and the Tauri security checklist treats "no shell plugin" as the strongest possible answer
  - `std::process::Command` on Windows does not go through a command interpreter: each argument is passed to `CreateProcess` separately, so a value containing `&`, `|` or `;` is data, never syntax
  - The environment is cleared deliberately. Inheriting everything would leak whatever the desktop process happens to hold — a proxy configuration, a cloud token, an unrelated `ATLAS_*` variable — into the core engine. The two allow-lists make the child's environment an explicit, reviewable contract
  - The argument template is a constant, and the only variable parts are the loopback host and a validated port, so there is no request-controlled string anywhere near the command line
  - `atlas.core.app:app` is used because the core engine has no `__main__` or console-script entry point; adding one would be a new public interface for a single caller
- **Consequence**: The crate has no `tauri-plugin-shell` dependency and the Tauri capabilities grant only `core:default`, so the webview has no permission to run a process at all. A unit test asserts the environment allow-lists are disjoint and bounded
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D036: The Desktop Client Talks to the Core Engine Over Plain HTTP on Loopback Only
- **Decision**: The desktop client reaches the core engine at an `http://` URL whose host is `127.0.0.1`, `::1` or `localhost`. Any other scheme, host, credential, query or fragment is refused before a connection is made, and the `reqwest` dependency is built with `default-features = false, features = ["json"]` so no TLS stack is linked into the application.
- **Alternatives**: Use `https://` to the loopback address, allow any host and rely on the address being configured correctly, link the default `reqwest` feature set with TLS
- **Rationale**:
  - The core engine holds the content packs and the API key, and neither may leave the machine. Refusing a non-loopback address makes that a property of the code rather than a property of a configuration file
  - TLS to a loopback address protects nothing meaningful while adding a certificate-trust problem: a self-signed certificate on `127.0.0.1` would have to be pinned, and the trust store would then carry an exception for an address that never crosses a network boundary. A traffic capture on the local loopback is not the threat model
  - Dropping the TLS feature removes the OpenSSL or `rustls` dependency from the shipped binary entirely, which cuts its size and removes a native-code surface
  - The check rejects credentials, query strings and fragments in the base URL as well, so the address cannot smuggle a secret or redirect a request
- **Consequence**: The Rust client links no TLS implementation. The base URL is validated in `DesktopSettings::from_env` and again in `CoreClient::new`, so a URL that reaches the client by any other route is refused as well
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D037: The Versioned API Accepts Either a Bearer Token or an API Key
- **Decision**: The `/api/v1` and `/api/v2` surfaces accept either credential: a Bearer JWT or an `X-API-Key` header. A new composite dependency, `get_authenticated_user`, resolves the Bearer token first and the API key second, and `with_scopes` now depends on it. The `/auth` lifecycle surface stays Bearer-only. A presented-but-invalid Bearer token is rejected outright and never falls back to a valid API key.
- **Alternatives**: Keep the versioned API Bearer-only and have the desktop client exchange its API key for a JWT at start-up, accept either credential on every route including `/auth`, let an invalid Bearer token fall back to the API key
- **Rationale**:
  - The versioned routes are the business API, and the desktop client holds an API key. Requiring it to exchange that key for a JWT at every launch would add a second credential, a second failure mode and a second thing to store, for no gain
  - An API key already carries its owner's roles, so it can satisfy the same scope checks as a token. The role check does not need to know which credential presented it
  - The `/auth` surface is deliberately left Bearer-only. It is the credential-issuing lifecycle — login, logout, token revocation, key management — and letting a long-lived API key manage the credential lifecycle would make a leaked key far more powerful than it needs to be
  - The precedence rule is the important part. If a broken Bearer token silently fell back to a valid API key, then a client that meant to present one credential could be authenticated by another, and a token expiry would look like a working session. Failing closed on a presented-but-invalid token keeps exactly one credential in charge at a time
  - The OpenAPI document now advertises both schemes on the versioned routes, so the generated client types describe the real surface
- **Consequence**: `get_authenticated_user` is the single authentication entry point for the versioned API and is exported from `atlas.core.security`. A revoked key is refused exactly like a revoked token, and a key minted for a non-admin cannot reach an admin route
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D038: The UI Token Layer Is Built in-Project; the StyleSeed Package Is Not Adopted
- **Decision**: The Phase 2 front end uses a token layer written inside the project — CSS custom properties for colour, spacing, radius, typography and elevation, declared at the top of `desktop/src/styles.css` — and the component library is a local set of primitives under `desktop/src/components/`. The roadmap's `@styleseed/tsconfig` dependency is not adopted, and no class-name utility package is added.
- **Alternatives**: Adopt `@styleseed/tsconfig` as the roadmap lists, adopt `clsx` (or `tailwind-merge`) for class composition, adopt a full component framework (MUI, Chakra, Radix)
- **Rationale**:
  - `@styleseed/tsconfig` is not published on npm — the package name returns 404 — so the roadmap's dependency cannot be installed as written. The roadmap already allows "or equivalent", and the blocker record anticipated this outcome
  - A token layer is a small, reviewable artefact. Twenty-odd CSS custom properties are cheaper to own than a build-tool dependency, and they keep the design decisions in the repository where a reviewer can see them
  - No new dependency means no new licence to track, no new transitive supply chain, and no new toolchain step in CI. `clsx` is permissively licensed and would have been acceptable, but the component set needs nothing more than plain string composition
  - The components are plain React with no runtime CSS-in-JS, no icon package and no font download. The front end stays offline-capable and the bundle stays small
- **Consequence**: The component library is the project's own code, so its conventions are the project's conventions. Every screen consumes the same primitives rather than repeating markup, and the token file is the single place a visual change is made
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D039: The Desktop Client Validates Every Catalogue Query Parameter Against an Allow-List
- **Decision**: The Rust client refuses to build a catalogue request from an unvalidated query. The sortable fields, the sort orders, the pack states and the page size each have an explicit allow-list in `desktop/src-tauri/src/core_client.rs`; a value outside the list is rejected with `DESKTOP_INVALID_ARGUMENT` before a request is made, and the error message never repeats the offending value. The pack id and the cuisine name are validated against their own patterns for the same reason.
- **Alternatives**: Forward the query parameters to the engine unchanged and let it validate, escape the values and forward them, build the query string in TypeScript and hand it to Rust
- **Rationale**:
  - The IPC boundary is a security boundary (D035). A command that accepts a free-form query string would put a caller-controlled URL fragment back into the client, which is exactly the shape the boundary exists to prevent
  - The allow-list is checked in Rust rather than in TypeScript because the webview is the untrusted side of the boundary. A check in the front end protects nothing against a compromised or buggy webview; a check in Rust does
  - The error message omits the rejected value. An invalid parameter may have come from user input, and echoing it into an error surface is how a value ends up in a log or a screenshot
  - The allow-lists mirror the engine's own validation, so the client rejects a value the engine would reject anyway — the client fails early and locally rather than spending a round trip to learn the same thing
- **Consequence**: The client and the engine agree on what a valid catalogue query is, and the route allow-list remains the only way to reach the engine. Adding a sortable field is a deliberate change to two allow-lists and to the shared contract, not a query-string edit
- **Date**: 2026-12-11
- **Author**: Lead Architect

### D040: Screen State Is Derived From a Request Key, Not Mirrored Through Effects
- **Decision**: The T202 loaders (`useContentPackCatalogue`, `usePackDetail`) do not copy a request result into component state from an effect. Each loader keeps one result record tagged with a key — the serialised request plus a run counter — and derives `loading`, `data` and `error` by comparing the stored record's key against the current key. A result whose key does not match is treated as absent. The settings screen applies the same idea to its writes: an optimistic overlay holds the pending value, and a failed write rolls the overlay back.
- **Alternatives**: Mirror the request result into `useState` inside a `useEffect`, keep the request and the response in separate states, store the response in a global store
- **Rationale**:
  - The project's lint rules make `react-hooks/set-state-in-effect` an error, and the rule is right: an effect that copies state is a second source of truth that can disagree with the first for a render. Deriving from one record removes the possibility of disagreement rather than scheduling it
  - The key makes a stale response harmless. If the user changes the filter while a request is in flight, the old result's key no longer matches and it is ignored, so a slow response cannot overwrite a newer one
  - The pattern leaves a clean seam for T203. TanStack Query owns exactly this problem — request identity, caching, deduplication and staleness — and replacing the loaders with query hooks changes the screens' data source without changing the components' props
  - The optimistic overlay in the settings screen is the same discipline on the write path: the screen shows the user's intent immediately and rolls it back when the write fails, so the UI never claims a preference the engine did not accept
- **Consequence**: The components take their data through props and never fetch for themselves. T203 can introduce the TanStack Query layer behind the same props without rewriting the screens
- **Date**: 2026-12-11
- **Author**: Lead Architect