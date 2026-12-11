/**
 * The content-pack detail loader.
 *
 * The detail view always reads the pack from the core engine rather than
 * from the catalogue page, so the licence, the attribution and the measured
 * size it shows are the current values.
 */

import { useCallback, useEffect, useState } from "react";

import type { ContentPackResponse } from "@atlas/api-contracts";

import { packDetail, readIpcError } from "../lib/ipc";

/** The state of the detail loader. */
export interface PackDetail {
  /** The loaded pack, or `null` while loading or after a failure. */
  readonly data: ContentPackResponse | null;
  /** The failure message, or `null` when the pack is healthy. */
  readonly error: string | null;
  /** Whether a request is in flight. */
  readonly loading: boolean;
  /** Run the request again. */
  readonly reload: () => void;
}

/** The result of one detail request. */
interface DetailResult {
  /** The key of the request the result belongs to. */
  readonly key: string;
  /** The loaded pack. */
  readonly data: ContentPackResponse | null;
  /** The failure message. */
  readonly error: string | null;
}

/** Load one content pack. */
export function usePackDetail(packId: string | null): PackDetail {
  const [run, setRun] = useState(0);
  const [result, setResult] = useState<DetailResult>({
    key: "",
    data: null,
    error: null,
  });

  const reload = useCallback(() => {
    setRun((previous) => previous + 1);
  }, []);

  const requestKey = `${packId ?? ""}#${run}`;

  useEffect(() => {
    if (packId === null || packId.length === 0) {
      return;
    }
    let cancelled = false;

    packDetail(packId)
      .then((pack) => {
        if (!cancelled) {
          setResult({ key: requestKey, data: pack, error: null });
        }
      })
      .catch((failure: unknown) => {
        if (!cancelled) {
          setResult({ key: requestKey, data: null, error: readIpcError(failure) });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [packId, requestKey]);

  const settled = result.key === requestKey;

  return {
    data: settled ? result.data : null,
    error: settled ? result.error : null,
    loading: packId !== null && packId.length > 0 && !settled,
    reload,
  };
}
