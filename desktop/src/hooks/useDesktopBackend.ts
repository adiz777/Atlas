/**
 * The bridge between the React view and the Rust desktop backend.
 *
 * The hook owns the launch sequence:
 *
 * 1. make sure the core engine is reachable (starting it when the desktop
 *    client owns it);
 * 2. read the health payload;
 * 3. run the start-up integrity sweep — the core engine deliberately does
 *    not verify packs on import, so this is what turns the sweep on;
 * 4. read the content-pack status and the cuisine preferences.
 *
 * Each step reports independently: a missing credential makes the pack
 * panels unavailable, but it must not hide the result of the integrity
 * sweep that already ran.
 */

import { useCallback, useEffect, useState } from "react";

import type {
  ContentPackCuisineListResponse,
  ContentPackStartupVerificationResponse,
  ContentPackStatusResponse,
} from "@atlas/api-contracts";

import {
  coreEngineStart,
  coreHealth,
  packCuisines,
  packStatus,
  readIpcError,
  startupVerification,
  type DesktopCoreEngineStatus,
  type DesktopCoreHealth,
} from "../lib/ipc";

/** The state of one independently-loaded section of the interface. */
export interface Section<T> {
  /** The loaded payload, or `null` while loading or after a failure. */
  readonly data: T | null;
  /** The failure message, or `null` when the section is healthy. */
  readonly error: string | null;
  /** Whether the section is currently being loaded. */
  readonly loading: boolean;
}

/** The state of every section of the interface. */
export interface DesktopBackend {
  /** The state of the core engine process. */
  readonly engine: Section<DesktopCoreEngineStatus>;
  /** The health payload of the core engine. */
  readonly health: Section<DesktopCoreHealth>;
  /** The result of the start-up integrity sweep. */
  readonly verification: Section<ContentPackStartupVerificationResponse>;
  /** The installed and out-of-date content packs. */
  readonly packs: Section<ContentPackStatusResponse>;
  /** The cuisine preferences. */
  readonly cuisines: Section<ContentPackCuisineListResponse>;
  /** Re-run the launch sequence. */
  readonly refresh: () => void;
}

/** The empty state of a section that has not loaded yet. */
function idle<T>(): Section<T> {
  return { data: null, error: null, loading: true };
}

const IDLE_ENGINE: Section<DesktopCoreEngineStatus> = idle();
const IDLE_HEALTH: Section<DesktopCoreHealth> = idle();
const IDLE_VERIFICATION: Section<ContentPackStartupVerificationResponse> = idle();
const IDLE_PACKS: Section<ContentPackStatusResponse> = idle();
const IDLE_CUISINES: Section<ContentPackCuisineListResponse> = idle();

/** Run the launch sequence and report the result of every step. */
export function useDesktopBackend(): DesktopBackend {
  const [run, setRun] = useState(0);
  const [engine, setEngine] = useState<Section<DesktopCoreEngineStatus>>(IDLE_ENGINE);
  const [health, setHealth] = useState<Section<DesktopCoreHealth>>(IDLE_HEALTH);
  const [verification, setVerification] =
    useState<Section<ContentPackStartupVerificationResponse>>(IDLE_VERIFICATION);
  const [packs, setPacks] = useState<Section<ContentPackStatusResponse>>(IDLE_PACKS);
  const [cuisines, setCuisines] =
    useState<Section<ContentPackCuisineListResponse>>(IDLE_CUISINES);

  const refresh = useCallback(() => {
    setRun((previous) => previous + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;

    const load = async <T,>(
      read: () => Promise<T>,
      apply: (section: Section<T>) => void,
    ): Promise<void> => {
      try {
        const data = await read();
        if (!cancelled) {
          apply({ data, error: null, loading: false });
        }
      } catch (error: unknown) {
        if (!cancelled) {
          apply({ data: null, error: readIpcError(error), loading: false });
        }
      }
    };

    const launch = async (): Promise<void> => {
      const status = await coreEngineStart().catch((error: unknown) => {
        if (!cancelled) {
          setEngine({ data: null, error: readIpcError(error), loading: false });
        }
        return null;
      });

      if (cancelled) {
        return;
      }

      if (status !== null) {
        setEngine({ data: status, error: null, loading: false });
      }

      await load(coreHealth, setHealth);

      // The integrity sweep runs on launch, before anything else is shown as
      // authoritative: the interface must not claim a pack is sound until the
      // engine has checked it.
      await load(startupVerification, setVerification);

      await load(packStatus, setPacks);
      await load(packCuisines, setCuisines);
    };

    void launch();

    return () => {
      cancelled = true;
    };
  }, [run]);

  return { engine, health, verification, packs, cuisines, refresh };
}
