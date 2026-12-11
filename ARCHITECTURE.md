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
atlas/
  ├─ core/                   # Core engine (Python FastAPI)
  │   ├─ api/                # Versioned API endpoints (/v1, /v2)
  │   ├─ db/                 # Database layer (SQLite FTS5, optional PostgreSQL)
  │   ├─ models/             # Pydantic/SQLModel models
  │   └─ services/           # Business logic services
  ├─ desktop/                # Tauri 2 desktop application (React + TS)
  │   ├─ src/               # Frontend source
  │   └─ tauri/             # Tauri backend configuration
  ├─ android/                # Android module (Kotlin + Jetpack Compose)
  ├─ content/                # Content-pack management system
  │   ├─ packs/              # Registered content packs with metadata
  │   ├─ licenses/           # License verification and attribution
  │   └─ download/           # Download management with integrity verification
  ├─ packages/               # Shared npm/pip packages
  │   ├─ api-types/          # Shared TypeScript/Python types
  │   └─ utils/              # Shared utilities
  └─ docs/                   # Project documentation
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
- `id`: Unique pack identifier
- `name`: Human-readable name
- `version`: SemVer version
- `description`: Content description
- `cuisines`: Array of cuisine types supported
- `license`: SPDX license identifier
- `sizeEstimate`: Download size estimate (bytes)
- `hash`: SHA-256 integrity hash
- `endpoints`: API endpoints the pack uses
- `dependencies`: Other pack IDs required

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

### CI/CD Pipeline

- **GitHub Actions**: Build, test, lint on every PR
- **Build Matrix**: Desktop (Windows/macOS/Linux) + Android
- **Artifact Publishing**: npm packages, Python wheels, Tauri binaries
- **Release Draft**: Automatic GitHub release creation on version tags