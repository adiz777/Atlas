# @atlas/api-contracts

The **single** API contract shared by the ATLAS desktop and Android clients.

## What is in here

| File | What it is | How it is produced |
|------|------------|-------------------|
| `openapi.json` | The core engine's own OpenAPI document | `python scripts/export_openapi.py` |
| `src/schema.d.ts` | TypeScript types generated from `openapi.json` | `openapi-typescript` |
| `src/index.ts` | Named aliases, route constants and the error envelope | Hand-written |

`src/index.ts` is the package entry point (`@atlas/api-contracts`). The
generated `src/schema.d.ts` is **not** edited by hand — it is overwritten on
every regeneration.

## Regenerating

From the repository root:

```powershell
npm install
npm run contracts:generate
```

That runs the two steps in order:

1. `python packages/api-contracts/scripts/export_openapi.py` boots the core
   engine against a throwaway database and writes `openapi.json`.
2. `openapi-typescript openapi.json -o src/schema.d.ts` turns that document
   into TypeScript types.

Both the JSON and the generated types are committed, so a consumer never needs
Python or Node to read the contract.

## Drift protection

CI runs:

```powershell
npm --prefix packages/api-contracts run check:drift
```

It regenerates the schema into a temporary file and compares it with the
committed one. A mismatch fails the build, which is what stops a server-side
API change from landing without the clients being updated.

## How the Android client consumes it

The Android client is Kotlin, so it binds to `openapi.json` rather than to the
TypeScript types:

- **Ktor / Retrofit** — point the code generator at `openapi.json`
  (`openapi-generator` with the `kotlin` generator, or
  `openapi-generator-gradle-plugin`).
- **Hand-written Ktor client** — use `openapi.json` as the reference for the
  request/response shapes; the same field names appear in the Kotlin data
  classes.
- **Contract tests** — a test can assert that every path the Kotlin client
  calls exists in `openapi.json`, the same way the Rust desktop client
  asserts its allowlist against `ATLAS_ROUTES`.

The error envelope is **not** part of the generated OpenAPI document, because
it is produced by FastAPI exception handlers rather than by a response model.
It is declared by hand in `src/index.ts` as `AtlasErrorEnvelope` and must be
kept in step with `atlas/core/api/errors.py`.
