# Project ATLAS - ARCHITECTURE.md

## Overall Architecture: Modular Monolith with Versioned APIs

### High-Level Design

Project ATLAS follows a **modular monolith** architecture where:
- Core functionality is unified in a single deployable unit
- Features are organized as independent modules with clear boundaries
- Shared versioned APIs enable inter-module communication
- Content formats are standardized and extensible

### Module Structure

```
atlas/                    # Core engine (Python package)
  core/                   # Core engine (Python FastAPI)
  │   ├─ api/             # Versioned API endpoints (/v1, /v2)
  │   │   ├─ errors.py    # Contract error envelope + exception handlers
  │   │   ├─ content.py   # Shared content router (mounted at v1 and v2)
  │   │   ├─ versioning.py# Contract standards + compatibility policy
  │   │   ├─ v1/          # v1 routers (health, content)
  │   │   └─ v2/          # v2 routers (health, content, content extras)
  │   ├─ db/              # Database layer (SQLite FTS5, optional PostgreSQL)
  │   ├─ models/          # Pydantic/SQLModel models
  │   ├─ security/        # JWT issuance, RBAC, API keys, /auth routes
  │   └─ services/        # Business logic services (framework-free)
  │       └─ content.py   # Content persistence, validation and FTS5 search
desktop/                   # Tauri 2 desktop client (React + TS) — D032
  ├─ src/                  # React + TypeScript front end
  └─ src-tauri/            # Rust crate, Tauri config, capabilities, icons
android/                   # Android module (Kotlin + Jetpack Compose)
content/                   # Content-pack management system
  ├─ packs/                # Registered content packs with metadata
  ├─ licenses/             # License verification and attribution
  └─ download/             # Download management with integrity verification
packages/                  # Shared npm packages
  └─ api-contracts/        # Committed OpenAPI document + generated client types (D033)
docs/                      # Project documentation
```

### API Design

- **Base URL**: `/api/v1/` for stable endpoints
- **Versioning**: URL-path versioning (`/api/v1/`, `/api/v2/`)
- **Content Negotiation**: Accept headers for format selection
- **Standard Responses**: `{ data, error, meta }` structure
- **Authentication**: Bearer tokens, optional API keys for external access

### Data Flow

1. **User Interface** (React/Tauri or Jetpack Compose) → **API Layer** (FastAPI)
2. **API Layer** → **Database** (SQLite FTS5 with PostgreSQL fallback)
3. **API Layer** → **Content Packs** (metadata-driven loading)
4. **API Layer** → **AI Services** (Ollama/llama.cpp local inference)
5. **API Layer** → **Map Services** (MapLibre static, PMTiles vector tiles)

### Offline-First Strategy

- **Local Cache**: SQLite persists all user data locally
- **Content Packs**: Stored in user-accessible directory with integrity hashes
- **Synchronization**: Optional online sync; offline mode uses local data only
- **Queue**: Download queue with user confirmation for optional content

### Security Model

- **Credential Storage**: OS credential manager (Windows Credential Manager, Keyring on macOS/Linux)
- **Data Encryption**: SQLite at-rest encryption; sensitive fields encrypted before persist
- **API Authentication**: Bearer tokens; no secrets in URL bars or client code
- **Content Licences**: Verified before integration; license metadata stored with each pack

#### Authentication Architecture (T104/T105)

```
POST /auth/login
  └─ verify bcrypt hash against `users` row
     └─ mint JWT (HS256): sub, username, roles, exp, iat, jti, ver
        └─ client sends `Authorization: Bearer <token>`

Protected route
  └─ get_current_user
     ├─ verify signature (HS256 only) + exp + sub
     ├─ reject if jti is in `revoked_tokens`       (logout)
     ├─ reject if claim `ver` != users.token_version (password changed)
     ├─ re-read the user row                       (deactivation applies now)
     └─ resolve roles from `role_assignments`      (RBAC applies now)
        └─ with_scopes("admin") → check_scopes → 403 when missing
```

| Concern | Mechanism | Reference |
|---------|-----------|-----------|
| Signing key | `ATLAS_SECRET_KEY`; production refuses to start below 32 chars | D013 |
| Password storage | `bcrypt(SHA-256(password))` — no 72-byte truncation | D014 |
| Login enumeration | Identical 401 body for unknown user and wrong password; bcrypt is still evaluated on the unknown-user path to equalise timing | — |
| Logout | `jti` written to `revoked_tokens`; rejected before natural expiry | D016 |
| Password change | `users.token_version` increments; tokens carry `ver` | D016 |
| API keys | `atlas_<prefix>_<secret>`; SHA-256 hash + non-secret prefix stored; plaintext shown once; `hmac.compare_digest` | D015 |
| Role changes | Roles read from the database per request, never trusted from the token | D017 |
| Algorithm confusion | `ATLAS_JWT_ALGORITHM` must be `HS256`; configuration rejects anything else | D013 |
| Secrets in logs | Passwords, tokens and key material are never logged or returned by any response schema | — |

#### Data Model (authentication)

| Table | Purpose | Key constraints |
|-------|---------|-----------------|
| `users` | Accounts, bcrypt hashes, `is_active`, `token_version` | unique `username`, unique `email` |
| `role_assignments` | Per-user role grants | unique (`user_id`, `role`) |
| `api_keys` | Hashed service credentials | indexed `prefix`, indexed `key_hash` |
| `revoked_tokens` | Logged-out JWT identifiers | unique `jti`, carries `expires_at` for pruning |

Authentication routes live under `/auth` and are mounted outside the `/api/{version}`
prefix: they are the credential-issuing surface, not versioned business API. Business
endpoints under `/api/v1` and `/api/v2` consume the tokens these routes issue.

#### Content Service and Content API (T106)

```
HTTP request
  └─ /api/v{1,2}/content...   (atlas/core/api/content.py — thin)
     ├─ validates the request (Pydantic) and the query contract
     ├─ translates domain errors into the contract error envelope
     └─ calls the service (atlas/core/services/content.py — no FastAPI import)
        ├─ validates content, normalises tags, enforces pagination/sort/filter rules
        ├─ persists through SQLModel against the `content` table
        ├─ searches the `content_fts` virtual table (FTS5 `MATCH`)
        └─ falls back to an escaped `LIKE` scan when FTS5 is unavailable
```

| Concern | Mechanism | Reference |
|---------|-----------|-----------|
| Layering | Service imports no FastAPI; it raises domain errors carrying `status_code` + `code`, and the API layer maps them to HTTP | D023 |
| Version drift | One `build_content_router(api_version, include_extras=False)` implementation; v1 and v2 are the same router with additive extras only | D020 |
| Error contract | `{"error": {"code", "message"}}` under `/api/v1` and `/api/v2`; `/auth` keeps FastAPI's `{"detail": ...}` | D020 |
| Read policy | Reads are public; writes require an authenticated user | D021 |
| Pagination | `{page, per_page, total, items}`; `per_page` bounded by the service constant | D023 |
| Sorting | `sort=id|title|created_at` with `order=asc|desc`, validated against an allow-list | D023 |
| Tag filter | Comma-separated tags, lower-cased, de-duplicated and sorted; the filter is token-exact, so `pl` does not match `plain` | D023 |
| Search injection | Each search term is quoted as an FTS5 phrase, so user input cannot alter the query structure; the fallback `LIKE` pattern escapes `\`, `%` and `_` | D023 |
| Field selection | `?fields=id,title` omits unselected fields instead of returning them as null | D023 |
| FTS5 ownership | Exactly two idempotent owners: the runtime bootstrap in `db/base.py` and the Alembic baseline migration | D022 |

### Module Boundaries & Interfaces

Each module exports a ** typed interface** following the ATLAS package specification:

```typescript
// Package interface example
interface AtlasModule {
  id: string;
  version: string;
  init(): Promise<void>;
  getApiBase(): string;
  handleEvent(event: string, payload: any): Promise<any>;
}
```

### Content Pack Format

Content packs are JSON manifests with:
- `id`: Unique pack identifier (format: `atlas.cuisine-type.v1`, e.g. `atlas.italian.v1`)
- `name`: Human-readable name
- `version`: SemVer version (e.g. `1.0.0`)
- `description`: Human-readable content description
- `cuisines`: Array of cuisine type strings (e.g. `["italian", "mexican"]`) — users select by cuisine
- `license`: SPDX license identifier (e.g. `CC_BY_4.0`, `ODbL-1.0`, `MIT`, `CC0-1.0`)
  - Must be verified before integration (see DECISIONS.md D012)
  - License metadata stored with each pack in `content/licenses/`
- `sizeEstimate`: Estimated download size in bytes (integer) — displayed to user before confirmation
- `hash`: SHA-256 hash of the complete downloaded pack content — integrity verification on every load
- `sizeActual`: Actual downloaded size in bytes (populated after download, for user visibility)
- `endpoints`: Array of API endpoints the pack requires, each with:
  - `method`: HTTP method (GET, POST, etc.)
  - `path`: URL path relative to API base
  - `auth`: Authentication requirement (`none`, `bearer`, `api-key`)
- `dependencies`: Array of other content-pack IDs required by this pack (enables selective update ordering)
- `releaseDate`: ISO 8601 date string — for update checking and deprecated pack management
- `url`: Download URL (optional, for initial pack registration; not used for automatic download)

### Download Workflow

The content-pack download workflow is user-initiated and follows these steps:

1. **Pack Discovery**: User browses available content packs via the ATLAS UI (desktop or Android)
2. **Pack Information**: System displays pack metadata:
   - Pack name and description
   - Supported cuisines
   - License type and attribution requirements
   - **Estimated download size** (from `sizeEstimate`)
   - **Estimated storage size** (compressed vs extracted)
   - Dependencies on other packs
3. **User Confirmation**: User explicitly confirms the download — this is the critical gate:
   - "Download [pack name]? [X] MB download, [Y] MB storage"
   - Options: Confirm, Defer, Cancel
   - No download proceeds without explicit user confirmation
4. **Download Initiation**: If confirmed, download begins from the registered URL (or from content pack registry)
5. **Integrity Verification**: After download completes:
   - Compute SHA-256 hash of downloaded file
   - Compare against `hash` field in the pack manifest
   - If hash matches: proceed to installation
   - If hash mismatches: show error "Integrity verification failed. Pack may be corrupted." Offer:
     - Retry download
     - Report issue
     - Rollback: remove partially installed pack, restore previous state
6. **Installation**: If verification succeeds, install the pack content into the user's local content directory
7. **Storage Display**: After installation, show actual storage size used (`sizeActual`)

### Integrity Verification Protocol

- **Algorithm**: SHA-256 (FIPS 180-4)
- **Scope**: Hash of the entire downloaded archive/file
- **Frequency**: On every app start-up, each installed pack's hash is re-verified
- **Failure Action**: 
  - If hash mismatch detected: automatic rollback — remove the corrupted pack, restore previous state
  - User notification: "Content pack integrity check failed. [Pack Name] has been removed."
  - Log the event for security/audit purposes
- **Rollback Procedure**:
  1. Detect hash mismatch on load
  2. Remove pack files from `content/packs/[id]/`
  3. Restore any configuration changes the pack made (tracked in pack metadata)
  4. Notify user via UI toast/notification
  5. Log event with pack ID, expected hash, actual hash, timestamp
  6. Continue operation without the failed pack — user can re-download later

The sweep is implemented as `ContentPackOrchestrator.verify_installed_packs(session)`
(D031). It is an explicit service call — never an import-time side effect — so the
service layer stays free of framework dependencies. The client invokes it at
start-up; `POST /api/v{1,2}/content-packs/startup-verification` exposes the same
call over HTTP so an operator can re-run it on demand.

The digest the sweep compares against is the one recorded when the pack was
installed (`content_packs.installed_hash`), not the digest of the version
currently on offer (`expected_hash`). Registering a newer manifest therefore
does not make a good installation look corrupted (D029).

The sweep is entirely local: it re-hashes the installed `pack.zip` and never
touches a pack source, so it works while offline. It is idempotent — a pack
that has already been rolled back is no longer installed, so a second sweep
does not roll it back again. A failure in one pack does not stop the sweep:
the remaining packs are still verified and the report lists every result.

### Rollback Procedure on Verification Failure

When integrity verification fails at any point (download, installation, or runtime re-verification):

1. **Immediate**: Stop using the pack; mark it as "corrupted" in the pack index
2. **File Removal**: Delete the pack's directory from `content/packs/[id]/`
3. **Configuration Restoration**: If the pack modified any global configuration, restore from backup (maintained in `content/backups/`)
4. **User Notification**: Display clear message in the UI explaining what happened and offering:
   - "Re-download [Pack Name]" button
   - "Learn more about integrity checks" link
5. **Logging**: Write to persistent log with:
   - Pack ID and name
   - Expected SHA-256 hash
   - Actual computed hash
   - Timestamp
   - User action taken (rollback, retry, ignore)
6. **Continue**: App continues operation without the removed pack
7. **User-Initiated Re-download**: User can choose to re-download the pack, which re-enters the confirmation workflow (step 3 of Download Workflow)

### Per-Cuisine Content Pack Organization

Content packs are organized by pack identifier, with the cuisine grouping kept as
metadata. The normative Download Workflow and Rollback Procedure above both
address the pack as `content/packs/[id]/`, and that is the layout the engine
implements (D024):

```
content/
  licenses/
    atlas.italian.v1.json   # Per-pack licence + attribution metadata
  packs/
    atlas.italian.v1/
      manifest.json       # Pack metadata (id, version, description, license, etc.)
      data/               # Downloaded content files
      hash.txt            # Expected SHA-256 hash (for quick comparison)
      pack.zip            # The verified archive, kept for local re-verification
    atlas.mexican.v1/
      manifest.json
      data/
      hash.txt
      pack.zip
    ...
```

- Each pack directory contains the pack manifest and its data
- Users can enable/disable entire cuisine categories — the cuisine is a field of
  the manifest (`cuisines`) and an indexed column of the `content_packs` table,
  so the grouping is a query rather than a directory name
- The user's per-cuisine choice is persisted in the `cuisine_preferences`
  table, one row per cuisine; an absent row means the cuisine is enabled. The
  denormalised `content_packs.enabled` flag is recomputed from the preferences
  whenever a preference changes or a manifest is registered, and a pack is
  enabled when *any* of its cuisines is enabled (D030)
- A pack may declare more than one cuisine, so it cannot be filed under a single
  cuisine directory
- Dependencies between packs of different cuisines are tracked in the manifest
- Update system checks all enabled cuisine packs for updates and prompts user confirmation
- The licence metadata of every installed pack is written to
  `content/licenses/<pack_id>.json` (one JSON file per pack) so the attribution
  ATLAS owes to a content author survives independently of the database

### Content Pack Update Workflow

1. **Check**: On app start, scan for newer pack versions (compare `version` field)
2. **Prompt**: Show user: "Update available for [Pack Name]: [current] → [new]. Download? [X] MB"
3. **Confirm**: User explicitly confirms the update
4. **Download**: Enter the download workflow (steps 4-7 above)
5. **Replace**: On successful verification, replace old pack files with new
6. **Rollback on Failure**: If verification fails during update, invoke the rollback procedure

Steps 1 and 2 are implemented in the core engine. The comparison follows SemVer
2.0.0 precedence, so `1.10.0` is correctly recognised as newer than `1.9.0` and
a prerelease ranks below its release (D028). An installed pack whose offered
version is newer is reported as an **update candidate** by
`detect_update_candidates`, which is entirely read-only: it never mutates the
catalogue and never downloads anything.

Step 3 reuses the confirmation gate from the download workflow verbatim. The
`installed → confirmed` transition is legal, so confirming an update moves the
pack back into the `confirmed` state and the install path refuses to fetch a
single byte until that confirmation exists and belongs to the requesting user.
The installed pack stays usable in the meantime — the update does not remove
the working version before the new one has been verified.

A dependency-aware plan is available for any pack:
`build_update_plan(session, pack_id)` returns the packs that have to be handled
and the order they have to be handled in, dependencies first. A dependency that
is not in the catalogue, or that is not installed, is **surfaced** in
`missing_dependencies` and blocks the plan — it is never downloaded
implicitly. A dependency cycle is reported as a blocked plan rather than
recursing.

### License Verification Before Integration (D012)

Before integrating any content pack:
1. Check `license` field in manifest against allowed licence list
2. If license requires attribution: display attribution text in UI
3. If license is NC (NonCommercial): if ATLAS is operated commercially, flag for review; may require separate licensing
4. If license is GPL/copyleft: evaluate if copyleft terms are compatible with ATLAS's modular monolith model (DECISIONS.md D004)
5. If license has redistribution restrictions: verify offline redistribution permissions per audit (T002)
6. Only after all checks pass: integrate the pack into the application

The engine enforces steps 1-3 automatically when a manifest is registered: the
licence identifier is resolved against the curated SPDX set (D025), the
identifier is canonicalised, the pack is classified as `allowed`,
`review_copyleft` or `review_noncommercial`, and the attribution requirement is
recorded. An unknown identifier is rejected outright rather than offered for
review.

### Content-Pack Surface as Implemented (T107 + T108)

The core engine exposes the pack lifecycle over the versioned API. One shared
router implementation serves both versions, so v1 and v2 can only differ by
additions (D023):

| Endpoint | Method | Role | Purpose |
|----------|--------|------|---------|
| `/content-packs` | GET | authenticated | List packs — paginated, filterable by state, cuisine and `?enabled_only=`, with `?fields=` selection |
| `/content-packs/{pack_id}` | GET | authenticated | Read one pack, including its licence, attribution and sizes |
| `/content-packs` | POST | admin | Register or refresh a manifest — validation and licence assessment happen here |
| `/content-packs/{pack_id}/confirm` | POST | authenticated | The user confirmation gate — records the confirming user |
| `/content-packs/{pack_id}/defer` | POST | authenticated | Postpone the decision and withdraw the confirmation |
| `/content-packs/{pack_id}/pause` | POST | authenticated | Suspend an in-flight download request |
| `/content-packs/{pack_id}/resume` | POST | authenticated | Re-arm a paused download request |
| `/content-packs/{pack_id}/retry` | POST | authenticated | Re-arm a failed or corrupted request |
| `/content-packs/{pack_id}/cancel` | POST | authenticated | Cancel the request and withdraw the confirmation |
| `/content-packs/{pack_id}/install` | POST | authenticated | Download, verify and atomically install the confirmed pack |
| `/content-packs/{pack_id}/verify` | POST | authenticated | Re-verify an installed pack against its manifest hash |
| `/content-packs/{pack_id}` | DELETE | authenticated | Remove the installed pack from disk and mark it removed |
| `/content-packs/{pack_id}/attribution` | PUT | admin | Record the attribution text for the pack |
| `/content-packs/license-policy` | GET | authenticated | **v2 only** — the curated SPDX catalogue and its assessment |
| `/content-packs/status` | GET | authenticated | **T108** — the read-only "what is installed / what is out of date" surface |
| `/content-packs/{pack_id}/update-plan` | GET | authenticated | **T108** — the dependency-aware update plan for one pack |
| `/content-packs/cuisines` | GET | authenticated | **T108** — every known cuisine with its enable state and pack count |
| `/content-packs/cuisines/{cuisine}` | PUT | authenticated | **T108** — enable or disable a whole cuisine category |
| `/content-packs/startup-verification` | POST | authenticated | **T108** — run the local start-up integrity sweep |

The static routes (`/status`, `/cuisines`, `/cuisines/{cuisine}`,
`/startup-verification`) are registered **before** `/content-packs/{pack_id}`,
so a fixed path is never shadowed by the path parameter.

The status surface is read-only and local: it assembles the installed versions
and the update candidates from the catalogue alone, so it is available offline
and downloads nothing. The update plan is likewise read-only.

The installation path is transport-agnostic and local by default (D026): the
core engine ships only a local-mirror transport, and with no source configured
every download is refused with `ERR_PACK_SOURCE_UNAVAILABLE`.

The install is atomic. The payload is downloaded into a staging directory,
verified against the manifest hash, extracted into a second staging directory
and only then swapped into `content/packs/[id]/` — with the previous
installation moved aside first and restored if anything fails. A failed or
corrupted download therefore never leaves a half-installed pack behind and
never disturbs a pack that is already installed.

### Desktop Client as Implemented (T201)

The desktop application lives in `desktop/` at the repository root — the React
front end in `desktop/src/`, the Rust crate in `desktop/src-tauri/` (D032). It is
a **thin secure shell** around the core engine: the business logic stays in the
Python service, and the desktop client contributes an interface, a credential
boundary and a process boundary.

```
desktop/
  package.json                  # @atlas/desktop workspace package
  vite.config.ts                # Vite + React build; proxies /api to the core engine in dev
  eslint.config.js
  tsconfig.json                 # strict
  src/
    main.tsx                    # React entry point
    App.tsx                     # the application shell and launch sequence
    styles.css                  # the in-project token layer and the layout primitives
    lib/ipc.ts                  # the typed Tauri command bridge
    lib/format.ts               # byte/size/date formatting
    lib/pack.ts                 # pack presentation helpers and the actionable-error map
    hooks/useDesktopBackend.ts  # the launch sequence and the panel state
    hooks/useContentPackCatalogue.ts  # the request-keyed catalogue loader
    hooks/usePackDetail.ts      # the request-keyed pack-detail loader
    components/                 # EngineStatusBar, StartupVerificationPanel,
                                # ContentPackPanel, CuisinePanel, Button, Badge,
                                # Card, Spinner, EmptyState, ErrorState, SizeLabel,
                                # LicenceBadge, PackCard, PackGrid,
                                # ConfirmationDialog, CuisineToggle
    screens/                    # OverviewScreen, DiscoveryScreen,
                                # PackDetailScreen, SettingsScreen
    test/setup.ts
  src-tauri/
    Cargo.toml                  # atlas-desktop / atlas_desktop_lib
    build.rs
    tauri.conf.json             # window, CSP, frontendDist
    capabilities/default.json   # core:default only
    icons/                      # generated icon set (~376 KB)
    src/
      main.rs                   # the Windows-subsystem entry point
      lib.rs                    # app setup and the command registry
      commands.rs               # the fourteen Tauri commands
      core_client.rs            # the loopback HTTP client and the route allow-list
      core_process.rs           # the fixed-argv / env-allow-list engine spawn
      credentials.rs            # keyring → env resolution, SecretString
      settings.rs               # environment configuration and the loopback check
      error.rs                  # the DesktopError → {code, message} envelope
    tests/core_client.rs        # the live contract test (ignored by default)
```

#### The IPC boundary

The webview can ask for exactly fourteen operations, and nothing else:

| Command | Purpose |
|---------|---------|
| `core_health` | Read the engine health payload |
| `pack_status` | Read the installed/out-of-date pack status |
| `pack_cuisines` | Read the cuisine enable states |
| `startup_verification` | Run the start-up integrity sweep |
| `core_base_url` | Report the loopback address the client is bound to |
| `core_engine_start` | Start the core engine when this client owns it |
| `core_engine_stop` | Stop the core engine when this client owns it |
| `pack_catalogue` | Read the filterable, paginated pack catalogue |
| `pack_detail` | Read one pack, with its licence, attribution and sizes |
| `pack_confirm` | Record the requesting user's confirmation of a pack |
| `pack_defer` | Postpone the decision about a pack |
| `pack_install` | Download, verify and install a confirmed pack |
| `pack_remove` | Remove an installed pack |
| `pack_set_cuisine` | Enable or disable one cuisine preference |

No command accepts a URL, a path, a route or a shell fragment. The Rust client
holds the route allow-list and refuses anything outside it, so the webview
cannot steer a request at an arbitrary endpoint. No command returns a
credential: the API key never crosses the IPC boundary.

The crate has **no `tauri-plugin-shell` dependency at all** and the Tauri
capabilities grant only `core:default`, so the webview has no permission to run
a process. The core engine is spawned from Rust with `std::process::Command`,
a fixed argument template and an explicitly cleared-and-repopulated environment
(D035).

#### Credentials

The API key is resolved in Rust from `ATLAS_DESKTOP_API_KEY` first and from the
OS-native credential store second, wrapped in a `SecretString` whose `Debug` and
`Display` are opaque, attached to outgoing requests as `X-API-Key`, and then
forgotten (D034). It is never returned to the webview and never logged.

#### The launch sequence

The front end drives one ordered sequence on launch, and each step reports
independently so a failure in one does not hide the others:

1. `coreEngineStart` — make sure the engine is reachable (starting it when the
   desktop client owns it).
2. `coreHealth` — read the health payload.
3. `startupVerification` — run the start-up integrity sweep. This is what
   turns the sweep on: the core engine deliberately does **not** verify packs on
   import (D031), so the desktop client is the trigger (R14).
4. `packStatus` — read the installed and out-of-date packs.
5. `packCuisines` — read the cuisine enable states.

#### Shared contracts

`packages/api-contracts/` holds the committed `openapi.json`, the TypeScript
types generated from it, and a hand-written surface with the error envelope and
the route constants (D033). The desktop client imports its types from
`@atlas/api-contracts`; the Android client generates its Kotlin types from the
same JSON document. `npm run contracts:check` fails when the committed document
no longer matches the server.

### Desktop Front End as Implemented (T202)

The front end is a thin view over the core engine. It holds no business rule:
the lifecycle, the licence assessment, the confirmation gate, the integrity
check and the rollback all live in Python. What the front end owns is the
**presentation**, the **explicit user gate** and the **request identity**.

```
desktop/src/
  App.tsx              # the shell: three views and the launch sequence
  styles.css           # the token layer (D038) and the layout primitives
  components/          # twelve reusable primitives
  screens/             # Overview, Discovery, PackDetail, Settings
  hooks/               # the request-keyed loaders
  lib/ipc.ts           # the typed Tauri bridge
  lib/pack.ts          # the pack presentation helpers
```

#### The component library

Twelve primitives, composed by every screen rather than repeated per screen:

| Component | Purpose |
|-----------|---------|
| `Button` | The one button, in its variants |
| `Badge` | A short status label |
| `Card` | The surface every panel and pack sits on |
| `Spinner` | The busy indicator |
| `EmptyState` | "There is nothing here yet" |
| `ErrorState` | "Something went wrong", with the reason |
| `SizeLabel` | One size, formatted, with the estimate/actual distinction |
| `LicenceBadge` | The licence identifier and its category |
| `PackCard` | One pack in the catalogue grid |
| `PackGrid` | The catalogue grid |
| `ConfirmationDialog` | The download gate |
| `CuisineToggle` | One per-cuisine preference switch |

The style tokens are CSS custom properties declared once in `desktop/src/styles.css`
(D038). No style framework, no CSS-in-JS runtime, no icon package and no font
download: the bundle stays small and the front end works offline.

#### The download gate

`ConfirmationDialog` is the only path from the interface to a download:

- it shows the **estimated size** before the download and the **actual size**
  once the pack is installed, and it never shows one as the other
- it traps the keyboard focus inside the dialog and restores it on close
- it closes on **Escape**
- it carries an accessible name and a description
- its confirm action calls `packConfirm(packId)` and then `packInstall(packId)`

The chain matters. The confirmation is recorded by the **requesting user**, and
the engine refuses the install unless that confirmation exists. The UI gate is
therefore a convenience, not the security boundary — a webview driven directly
at `pack_install` still cannot start a download without a confirmed request.

#### Request identity

The loaders keep one result record tagged with a key — the serialised request
plus a run counter — and derive `loading`, `data` and `error` by comparing the
stored key against the current one (D040). A result whose key does not match is
treated as absent, so a slow response cannot overwrite a newer one. This is
also the seam T203 replaces: TanStack Query owns request identity, caching and
staleness, and the components take their data through props, so the swap does
not touch them.

#### The catalogue query

The catalogue is read through `pack_catalogue`, which takes a structured query
rather than a query string. Rust validates every part of it against an
allow-list — the sortable fields, the sort orders, the pack states and the page
size — before a request is built, and refuses an invalid value with
`DESKTOP_INVALID_ARGUMENT` without echoing it (D039). The check lives in Rust
because the webview is the untrusted side of the boundary.

### Map Integration

- **MapLibre**: Renderer for static maps and custom overlays
- **PMTiles**: Vector tile streaming for scalable map data
- **Offline Tiles**: Pre-generated tile caches stored locally
- **Tile Server**: Optional local tile server for offline regions

### AI Integration

- **Ollama**: Primary local LLM runtime
- **llama.cpp**: Fallback/optimization for CPU inference
- **Model Cache**: Versioned model storage with integrity verification
- **Prompt Templates**: Standardized prompt formats across modules

### Testing Strategy

- **Unit Tests**: pytest for Python, Vitest for TypeScript
- **Integration Tests**: API contract testing
- **E2E Tests**: Playwright for web, Espresso for Android
- **Property-Based Testing**: Hypothesis for Python, fast-check for TS
- **Python Baseline**: 3.12+ (mypy `python_version = "3.12"`, Ruff `target-version = "py312"`)

### CI/CD Pipeline

- **GitHub Actions**: Build, test, lint on every PR
- **Build Matrix**: Desktop (Windows/macOS/Linux) + Android
- **Artifact Publishing**: npm packages, Python wheels, Tauri binaries
- **Release Draft**: Automatic GitHub release creation on version tags

#### Python Quality Gates (`.github/workflows/ci.yml`)

Every gate below fails the job. There is no `|| true` anywhere in the workflow.

| Gate | Tool | Scope | Configuration |
|------|------|-------|---------------|
| Format | `ruff format --check .` | repository | `pyproject.toml` |
| Lint | `ruff check .` | repository | `pyproject.toml` (E, F, I, B, UP, SIM, S, RUF) |
| Types | `mypy atlas tests` | source + tests | `pyproject.toml` (strict, `python_version = "3.12"`) |
| Security | `bandit -c pyproject.toml -r atlas` | source | `pyproject.toml` (skips B105/B106 — OpenAPI examples and the OAuth2 `token_type` literal) |
| Tests | `pytest --cov=atlas` | source | `pyproject.toml` (coverage threshold 70%) |
| Migrations | `alembic upgrade head` → `downgrade base` → `upgrade head` | migrations | `migrations/env.py` |

The React/Vitest job is deferred until a `package.json` exists in the desktop application
(Phase 2); running it before then would fail on a missing manifest.

#### Contract Drift Gate

| Gate | Tool | Scope | Configuration |
|------|------|-------|---------------|
| Drift | `python packages/api-contracts/scripts/check_drift.py` | `packages/api-contracts/openapi.json` | imports the core engine against a throwaway database and compares the rendered document |

The gate re-exports the core engine's OpenAPI document into a temporary file and
compares it byte-for-byte with the committed one. A stale contract fails the
job rather than surfacing as a client-side type error.

#### Desktop Quality Gates

The `desktop` job in `.github/workflows/ci.yml` runs on `windows-latest` and
`macos-latest`. The front end is built before the Rust crate, because
`tauri::generate_context!` embeds `desktop/dist` at build time.

| Gate | Tool | Scope |
|------|------|-------|
| Lint | `eslint .` | `packages/api-contracts`, `desktop` |
| Types | `tsc --noEmit` | `packages/api-contracts`, `desktop` (strict) |
| Tests | `vitest run` | `desktop` |
| Build | `tsc --noEmit && vite build` | `desktop` |
| Format | `cargo fmt --check` | `desktop/src-tauri` |
| Lint | `cargo clippy --all-targets -- -D warnings` | `desktop/src-tauri` |
| Tests | `cargo test` | `desktop/src-tauri` |

The Linux runner is **not** in the matrix yet: the Rust crate needs the
WebKitGTK development packages, which the GitHub runner image does not install
by default. The entry is added once the Linux toolchain is verified (I29).
