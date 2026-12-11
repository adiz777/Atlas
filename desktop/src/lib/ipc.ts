/**
 * The typed bridge between the React front end and the Rust desktop backend.
 *
 * Every call in this module goes through a Tauri command. The front end can
 * never name a URL, a route or a credential: the Rust side owns all of that.
 * The command names below are the single source of truth on the TypeScript
 * side and are mirrored by the `tauri::generate_handler!` list in
 * `desktop/src-tauri/src/lib.rs`.
 */

import { invoke } from "@tauri-apps/api/core";
import type {
  ContentPackCuisineListResponse,
  ContentPackCuisineResponse,
  ContentPackListQuery,
  ContentPackPageResponse,
  ContentPackResponse,
  ContentPackStartupVerificationResponse,
  ContentPackStatusResponse,
} from "@atlas/api-contracts";

/** The health payload reported by the core engine. */
export interface DesktopCoreHealth {
  /** The service status, normally `ok`. */
  readonly status: string;
  /** The service name, normally `atlas-core`. */
  readonly service: string;
  /** The database status, normally `connected`. */
  readonly database: string;
}

/** The state of the core engine as seen by the desktop client. */
export interface DesktopCoreEngineStatus {
  /** One of `ready`, `starting` or `stopped`. */
  readonly state: string;
  /** The loopback base URL of the core engine. */
  readonly baseUrl: string;
  /** Whether this desktop client owns the core engine process. */
  readonly managed: boolean;
  /** A short human-readable explanation. */
  readonly detail: string;
}

/** The error shape the Rust backend returns. */
export interface DesktopErrorPayload {
  /** The stable machine-readable error code. */
  readonly code: string;
  /** The human-readable message. */
  readonly message: string;
}

/** Make sure the core engine is reachable, starting it when configured to. */
export function coreEngineStart(): Promise<DesktopCoreEngineStatus> {
  return invoke<DesktopCoreEngineStatus>("core_engine_start");
}

/** Stop the core engine process owned by this desktop client. */
export function coreEngineStop(): Promise<DesktopCoreEngineStatus> {
  return invoke<DesktopCoreEngineStatus>("core_engine_stop");
}

/** Fetch the health payload from the core engine. */
export function coreHealth(): Promise<DesktopCoreHealth> {
  return invoke<DesktopCoreHealth>("core_health");
}

/** Fetch the installed / out-of-date content pack surface. */
export function packStatus(): Promise<ContentPackStatusResponse> {
  return invoke<ContentPackStatusResponse>("pack_status");
}

/** Fetch the cuisine preferences. */
export function packCuisines(): Promise<ContentPackCuisineListResponse> {
  return invoke<ContentPackCuisineListResponse>("pack_cuisines");
}

/** Run the start-up integrity sweep over the installed content packs. */
export function startupVerification(): Promise<ContentPackStartupVerificationResponse> {
  return invoke<ContentPackStartupVerificationResponse>("startup_verification");
}

/** The base URL of the core engine the desktop client talks to. */
export function coreBaseUrl(): Promise<string> {
  return invoke<string>("core_base_url");
}

/**
 * List one page of the content-pack catalogue.
 *
 * The query carries only filter and sort fields; the Rust side checks every
 * value against the core engine's own allow-lists before the request is
 * built, so an unknown value is refused rather than forwarded.
 */
export function packCatalogue(
  query: ContentPackListQuery = {},
): Promise<ContentPackPageResponse> {
  return invoke<ContentPackPageResponse>("pack_catalogue", { query });
}

/** Fetch one content pack. */
export function packDetail(packId: string): Promise<ContentPackResponse> {
  return invoke<ContentPackResponse>("pack_detail", { packId });
}

/**
 * Record the explicit user confirmation that authorises a download.
 *
 * The core engine refuses to install a pack that the requesting user has
 * not confirmed, so this call is the gate that authorises the download.
 */
export function packConfirm(packId: string): Promise<ContentPackResponse> {
  return invoke<ContentPackResponse>("pack_confirm", { packId });
}

/** Postpone the decision to download a content pack. */
export function packDefer(packId: string): Promise<ContentPackResponse> {
  return invoke<ContentPackResponse>("pack_defer", { packId });
}

/** Download, verify and install a confirmed content pack. */
export function packInstall(packId: string): Promise<ContentPackResponse> {
  return invoke<ContentPackResponse>("pack_install", { packId });
}

/** Remove an installed content pack. */
export function packRemove(packId: string): Promise<ContentPackResponse> {
  return invoke<ContentPackResponse>("pack_remove", { packId });
}

/** Enable or disable every pack of a cuisine. */
export function packSetCuisine(
  cuisine: string,
  enabled: boolean,
): Promise<ContentPackCuisineResponse> {
  return invoke<ContentPackCuisineResponse>("pack_set_cuisine", { cuisine, enabled });
}

/**
 * Whether an unknown rejection value is a desktop error payload.
 *
 * Tauri rejects with the serialised error object, but a transport failure can
 * reject with a plain string, so both shapes are handled.
 */
export function isDesktopErrorPayload(value: unknown): value is DesktopErrorPayload {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const candidate = value as { code?: unknown; message?: unknown };
  return typeof candidate.code === "string" && typeof candidate.message === "string";
}

/**
 * The stable error code of a rejected command.
 *
 * The code is what lets the interface tell a missing credential apart from
 * an unreachable engine or a refused download, so the user is told what to
 * do next instead of only what went wrong.
 */
export function readIpcErrorCode(error: unknown): string | null {
  if (isDesktopErrorPayload(error)) {
    return error.code;
  }
  return null;
}

/**
 * Turn a rejected command into a message that is safe to show.
 *
 * The fallback text never contains the rejected value itself, so an
 * unexpected rejection cannot leak an internal detail into the interface.
 */
export function readIpcError(error: unknown): string {
  if (isDesktopErrorPayload(error)) {
    return error.message;
  }
  if (typeof error === "string" && error.trim().length > 0) {
    return error;
  }
  return "the desktop backend could not complete the request";
}
