/** Presentation helpers shared by the content-pack views. */

import type { BadgeTone } from "../components/Badge";

/**
 * The stable error code the core engine uses when no pack source is set.
 *
 * The transport is opt-in: while `ATLAS_CONTENT_PACK_SOURCE` is unset the
 * engine refuses every download with this code.
 */
export const PACK_SOURCE_UNAVAILABLE = "ERR_PACK_SOURCE_UNAVAILABLE";

/** The stable error code the desktop uses when no API key is available. */
export const MISSING_CREDENTIAL = "DESKTOP_MISSING_CREDENTIAL";

/**
 * Explain a failure in terms the user can act on.
 *
 * The backend message is kept for every other failure, because it names the
 * operation that failed. The two codes below are the ones whose remedy is
 * a configuration step rather than a retry.
 */
export function describePackError(code: string | null, message: string): string {
  if (code === PACK_SOURCE_UNAVAILABLE) {
    return "No content-pack source is configured. Set ATLAS_CONTENT_PACK_SOURCE to a local mirror before downloading.";
  }
  if (code === MISSING_CREDENTIAL) {
    return "No core engine credential is available. Set ATLAS_DESKTOP_API_KEY before managing content packs.";
  }
  return message;
}

/**
 * The badge tone that matches a content-pack lifecycle state.
 *
 * The mapping is deliberately conservative: a state the interface does not
 * know about is shown as neutral rather than as a failure.
 */
export function toneForPackState(state: string | null | undefined): BadgeTone {
  switch (state) {
    case "installed":
    case "confirmed":
      return "ok";
    case "downloading":
    case "paused":
    case "verifying":
    case "deferred":
      return "warn";
    case "failed":
    case "corrupted":
      return "bad";
    case "removed":
    case "cancelled":
      return "neutral";
    default:
      return "neutral";
  }
}

/** Whether the pack is physically present on disk. */
export function isPackInstalled(state: string | null | undefined): boolean {
  return state === "installed";
}

/**
 * Whether the pack still needs a download.
 *
 * A pack that is confirmed, downloading or paused has an outstanding
 * request; every other state is either settled or has never started.
 */
export function needsDownload(state: string | null | undefined): boolean {
  return state === "discovered" || state === "deferred" || state === "failed";
}
