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
