/**
 * Shared ATLAS API contract surface.
 *
 * The bulk of the types in this module are **generated** from the core
 * engine's OpenAPI schema (`openapi.json` in this package) by
 * `openapi-typescript`. They are committed to the repository so that the
 * desktop and Android clients bind to exactly the contract the server
 * publishes, and so a CI drift check can fail when the two disagree.
 *
 * Regenerate with:
 *
 * ```text
 * npm run contracts:generate
 * ```
 *
 * Only the hand-written helpers below — the error envelope, the route
 * constants and the small type guards — live in this file.
 */

import type { components, paths } from "./schema";

export type { components, operations, paths } from "./schema";

/* ------------------------------------------------------------------ */
/* Generated schema aliases                                            */
/* ------------------------------------------------------------------ */

/** Health payload returned by `GET /api/v{1,2}/health`. */
export type HealthResponse = paths["/api/v1/health"]["get"]["responses"][200]["content"]["application/json"];

/** `GET /api/v1/content-packs/status` — what is installed and what is stale. */
export type ContentPackStatusResponse =
  components["schemas"]["ContentPackStatusResponse"];

/** One installed pack inside {@link ContentPackStatusResponse}. */
export type ContentPackInstalledResponse =
  components["schemas"]["ContentPackInstalledResponse"];

/** One pack with a newer version on offer. */
export type ContentPackUpdateCandidateResponse =
  components["schemas"]["ContentPackUpdateCandidateResponse"];

/** `POST /api/v1/content-packs/startup-verification` — the integrity sweep. */
export type ContentPackStartupVerificationResponse =
  components["schemas"]["ContentPackStartupVerificationResponse"];

/** One pack's result inside the start-up sweep report. */
export type ContentPackVerificationResultResponse =
  components["schemas"]["ContentPackVerificationResultResponse"];

/** `GET /api/v1/content-packs/{pack_id}/update-plan`. */
export type ContentPackUpdatePlanResponse =
  components["schemas"]["ContentPackUpdatePlanResponse"];

/** `GET /api/v1/content-packs/cuisines`. */
export type ContentPackCuisineListResponse =
  components["schemas"]["ContentPackCuisineListResponse"];

/** One cuisine and its enable state. */
export type ContentPackCuisineResponse =
  components["schemas"]["ContentPackCuisineResponse"];

/** The body of `PUT /api/v1/content-packs/cuisines/{cuisine}`. */
export type ContentPackCuisineUpdateRequest =
  components["schemas"]["ContentPackCuisineUpdateRequest"];

/** One content pack as returned by the content-pack CRUD endpoints. */
export type ContentPackResponse = components["schemas"]["ContentPackResponse"];

/** A page of content packs. */
export type ContentPackPageResponse =
  components["schemas"]["ContentPackPageResponse"];

/** The licence and attribution metadata recorded for one pack. */
export type ContentPackLicenceResponse =
  components["schemas"]["ContentPackLicenceResponse"];

/** Login response used when the desktop client exchanges credentials. */
export type LoginResponse = components["schemas"]["LoginResponse"];

/** The API key creation response — the only time the plaintext key is shown. */
export type ApiKeyCreatedResponse = components["schemas"]["ApiKeyCreatedResponse"];

/** The roles the core engine knows about. */
export type UserRole = components["schemas"]["UserRole"];

/* ------------------------------------------------------------------ */
/* Catalogue query                                                     */
/* ------------------------------------------------------------------ */

/** The fields the catalogue listing may be sorted by. */
export const CONTENT_PACK_SORT_FIELDS = [
  "pack_id",
  "name",
  "version",
  "size_estimate",
  "state",
  "created_at",
  "updated_at",
] as const;

/** A field the catalogue listing may be sorted by. */
export type ContentPackSortField = (typeof CONTENT_PACK_SORT_FIELDS)[number];

/** The accepted sort directions. */
export const CONTENT_PACK_SORT_ORDERS = ["asc", "desc"] as const;

/** A sort direction. */
export type ContentPackSortOrder = (typeof CONTENT_PACK_SORT_ORDERS)[number];

/** The lifecycle states a content pack may occupy. */
export const CONTENT_PACK_STATES = [
  "discovered",
  "deferred",
  "confirmed",
  "downloading",
  "paused",
  "verifying",
  "installed",
  "failed",
  "corrupted",
  "cancelled",
  "removed",
] as const;

/** A content-pack lifecycle state. */
export type ContentPackState = (typeof CONTENT_PACK_STATES)[number];

/**
 * The filter and sort options of a catalogue listing.
 *
 * The desktop client mirrors the core engine's query parameters. The Rust
 * side checks every value against the same allow-lists before the request
 * is built, so an unknown field is refused rather than forwarded.
 */
export interface ContentPackListQuery {
  /** The 1-based page number. */
  readonly page?: number;
  /** The number of records per page, at most 100. */
  readonly perPage?: number;
  /** The field to sort by. */
  readonly sort?: ContentPackSortField;
  /** The sort direction. */
  readonly order?: ContentPackSortOrder;
  /** The lifecycle state to filter by. */
  readonly state?: ContentPackState;
  /** The cuisine to filter by. */
  readonly cuisine?: string;
  /** Whether to leave out the packs the user has disabled. */
  readonly enabledOnly?: boolean;
}

/* ------------------------------------------------------------------ */
/* Error envelope                                                      */
/* ------------------------------------------------------------------ */

/**
 * The ATLAS error envelope returned by every versioned endpoint.
 *
 * The exception handlers in the core engine are not represented in the
 * generated OpenAPI document, so this shape is declared by hand and kept in
 * step with `atlas/core/api/errors.py`.
 */
export interface AtlasErrorEnvelope {
  readonly error: {
    readonly code: string;
    readonly message: string;
  };
}

/** Whether an unknown value is an ATLAS error envelope. */
export function isAtlasErrorEnvelope(value: unknown): value is AtlasErrorEnvelope {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const candidate = value as { error?: unknown };
  if (typeof candidate.error !== "object" || candidate.error === null) {
    return false;
  }
  const detail = candidate.error as { code?: unknown; message?: unknown };
  return typeof detail.code === "string" && typeof detail.message === "string";
}

/**
 * Extract a human-readable message from an error body.
 *
 * Accepts both the ATLAS envelope and FastAPI's `{"detail": ...}` shape,
 * because the `/auth` namespace deliberately keeps the latter.
 */
export function readErrorMessage(body: unknown, fallback: string): string {
  if (isAtlasErrorEnvelope(body)) {
    return body.error.message;
  }
  if (typeof body === "object" && body !== null) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string") {
      return detail;
    }
  }
  return fallback;
}

/* ------------------------------------------------------------------ */
/* Route constants                                                     */
/* ------------------------------------------------------------------ */

/**
 * The API prefixes the clients bind to.
 *
 * `v1` is the stable contract; `v2` may only add. A client picks one prefix
 * and never mixes them.
 */
export const ATLAS_API_PREFIXES = {
  v1: "/api/v1",
  v2: "/api/v2",
} as const;

/** The API prefix version the desktop client uses. */
export const ATLAS_CLIENT_API_VERSION = "v1" as const;

/**
 * The exact core-engine routes the desktop client calls.
 *
 * Keeping them in the shared contract means the desktop and Android clients
 * cannot disagree about a path, and the Rust side can assert that every path
 * it requests is on this list.
 *
 * The `{pack_id}` and `{cuisine}` placeholders are never sent as they are:
 * the desktop client substitutes a value the Rust side has validated first.
 */
export const ATLAS_ROUTES = {
  health: "/api/v1/health",
  packStatus: "/api/v1/content-packs/status",
  packCuisines: "/api/v1/content-packs/cuisines",
  startupVerification: "/api/v1/content-packs/startup-verification",
  packCatalogue: "/api/v1/content-packs",
  packDetail: "/api/v1/content-packs/{pack_id}",
  packRemove: "/api/v1/content-packs/{pack_id}",
  packConfirm: "/api/v1/content-packs/{pack_id}/confirm",
  packDefer: "/api/v1/content-packs/{pack_id}/defer",
  packInstall: "/api/v1/content-packs/{pack_id}/install",
  packCuisine: "/api/v1/content-packs/cuisines/{cuisine}",
  apiVersions: "/api-versions",
} as const;

/** The HTTP methods used against {@link ATLAS_ROUTES}. */
export const ATLAS_ROUTE_METHODS = {
  health: "GET",
  packStatus: "GET",
  packCuisines: "GET",
  startupVerification: "POST",
  packCatalogue: "GET",
  packDetail: "GET",
  packRemove: "DELETE",
  packConfirm: "POST",
  packDefer: "POST",
  packInstall: "POST",
  packCuisine: "PUT",
  apiVersions: "GET",
} as const satisfies Record<
  keyof typeof ATLAS_ROUTES,
  "GET" | "POST" | "PUT" | "DELETE"
>;
