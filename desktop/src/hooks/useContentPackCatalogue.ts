/**
 * The catalogue loader.
 *
 * The hook owns one request at a time and reports every outcome the view
 * needs: the page, the failure message, whether a request is in flight and a
 * way to run the request again.
 *
 * The request is keyed by the query and by the run counter, so a result that
 * belongs to an older request is never shown as the current one.
 */

import { useCallback, useEffect, useState } from "react";

import type { ContentPackListQuery, ContentPackPageResponse } from "@atlas/api-contracts";

import { packCatalogue, readIpcError } from "../lib/ipc";

/** The state of the catalogue loader. */
export interface ContentPackCatalogue {
  /** The loaded page, or `null` while loading or after a failure. */
  readonly data: ContentPackPageResponse | null;
  /** The failure message, or `null` when the catalogue is healthy. */
  readonly error: string | null;
  /** Whether a request is in flight. */
  readonly loading: boolean;
  /** Run the request again. */
  readonly reload: () => void;
}

/** The result of one catalogue request. */
interface CatalogueResult {
  /** The key of the request the result belongs to. */
  readonly key: string;
  /** The loaded page. */
  readonly data: ContentPackPageResponse | null;
  /** The failure message. */
  readonly error: string | null;
}

/** Load one page of the content-pack catalogue. */
export function useContentPackCatalogue(query: ContentPackListQuery): ContentPackCatalogue {
  const [run, setRun] = useState(0);
  const [result, setResult] = useState<CatalogueResult>({
    key: "",
    data: null,
    error: null,
  });

  const reload = useCallback(() => {
    setRun((previous) => previous + 1);
  }, []);

  // The query is serialised so that a caller may build it inline without
  // restarting the request on every render.
  const queryKey = JSON.stringify(query);
  const requestKey = `${queryKey}#${run}`;

  useEffect(() => {
    let cancelled = false;
    const request = JSON.parse(queryKey) as ContentPackListQuery;

    packCatalogue(request)
      .then((page) => {
        if (!cancelled) {
          setResult({ key: requestKey, data: page, error: null });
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
  }, [queryKey, requestKey]);

  const settled = result.key === requestKey;

  return {
    data: settled ? result.data : null,
    error: settled ? result.error : null,
    loading: !settled,
    reload,
  };
}
