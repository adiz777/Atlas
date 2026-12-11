import { useCallback, useMemo, useState, type JSX } from "react";

import {
  CONTENT_PACK_SORT_FIELDS,
  CONTENT_PACK_STATES,
  type ContentPackListQuery,
  type ContentPackResponse,
  type ContentPackSortField,
  type ContentPackSortOrder,
  type ContentPackState,
} from "@atlas/api-contracts";

import { Button } from "../components/Button";
import { ConfirmationDialog } from "../components/ConfirmationDialog";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { PackGrid } from "../components/PackGrid";
import { Spinner } from "../components/Spinner";
import { useContentPackCatalogue } from "../hooks/useContentPackCatalogue";
import { usePackDetail } from "../hooks/usePackDetail";
import {
  packConfirm,
  packDefer,
  packInstall,
  packRemove,
  readIpcError,
  readIpcErrorCode,
} from "../lib/ipc";
import { describePackError } from "../lib/pack";
import { PackDetailScreen } from "./PackDetailScreen";

/** The properties of {@link DiscoveryScreen}. */
export interface DiscoveryScreenProps {
  /** Called after a pack was installed or removed. */
  readonly onCatalogueChanged?: () => void;
}

/** The number of packs a catalogue page holds. */
const PAGE_SIZE = 20;

/**
 * The content-pack catalogue.
 *
 * This screen is the only path to a download: it lists what the core engine
 * offers, and the detail pane opens a confirmation that shows the sizes
 * before anything is requested from the engine.
 */
export function DiscoveryScreen({ onCatalogueChanged }: DiscoveryScreenProps): JSX.Element {
  const [page, setPage] = useState(1);
  const [cuisine, setCuisine] = useState("");
  const [state, setState] = useState<ContentPackState | "">("");
  const [sort, setSort] = useState<ContentPackSortField>("name");
  const [order, setOrder] = useState<ContentPackSortOrder>("asc");
  const [enabledOnly, setEnabledOnly] = useState(false);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [dialogError, setDialogError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const query = useMemo<ContentPackListQuery>(
    () => ({
      page,
      perPage: PAGE_SIZE,
      sort,
      order,
      enabledOnly,
      ...(state === "" ? {} : { state }),
      ...(cuisine.trim() === "" ? {} : { cuisine: cuisine.trim() }),
    }),
    [cuisine, enabledOnly, order, page, sort, state],
  );

  const catalogue = useContentPackCatalogue(query);
  const detail = usePackDetail(selectedId);

  const refresh = useCallback(() => {
    catalogue.reload();
    detail.reload();
    onCatalogueChanged?.();
  }, [catalogue, detail, onCatalogueChanged]);

  const openPack = useCallback((packId: string) => {
    setSelectedId(packId);
    setActionError(null);
    setDialogError(null);
  }, []);

  const closePack = useCallback(() => {
    setSelectedId(null);
    setActionError(null);
    setDialogError(null);
  }, []);

  /** Record the confirmation and run the download. */
  const confirmDownload = useCallback(async (): Promise<void> => {
    const packId = detail.data?.pack_id ?? selectedId;
    if (packId === null || packId === undefined || packId.length === 0) {
      return;
    }
    setBusy(true);
    setDialogError(null);
    try {
      // The confirmation is recorded first: the core engine refuses to
      // install a pack that the requesting user has not confirmed.
      await packConfirm(packId);
      await packInstall(packId);
      setConfirming(false);
      refresh();
    } catch (failure: unknown) {
      setDialogError(describePackError(readIpcErrorCode(failure), readIpcError(failure)));
    } finally {
      setBusy(false);
    }
  }, [detail.data?.pack_id, refresh, selectedId]);

  /** Postpone the decision to download. */
  const deferDownload = useCallback(async (): Promise<void> => {
    const packId = detail.data?.pack_id ?? selectedId;
    if (packId === null || packId === undefined || packId.length === 0) {
      return;
    }
    setBusy(true);
    setActionError(null);
    try {
      await packDefer(packId);
      refresh();
    } catch (failure: unknown) {
      setActionError(describePackError(readIpcErrorCode(failure), readIpcError(failure)));
    } finally {
      setBusy(false);
    }
  }, [detail.data?.pack_id, refresh, selectedId]);

  /** Remove an installed pack. */
  const removePack = useCallback(async (): Promise<void> => {
    const packId = detail.data?.pack_id ?? selectedId;
    if (packId === null || packId === undefined || packId.length === 0) {
      return;
    }
    setBusy(true);
    setActionError(null);
    try {
      await packRemove(packId);
      refresh();
    } catch (failure: unknown) {
      setActionError(describePackError(readIpcErrorCode(failure), readIpcError(failure)));
    } finally {
      setBusy(false);
    }
  }, [detail.data?.pack_id, refresh, selectedId]);

  const resetFilters = useCallback(() => {
    setCuisine("");
    setState("");
    setSort("name");
    setOrder("asc");
    setEnabledOnly(false);
    setPage(1);
  }, []);

  const items: readonly ContentPackResponse[] = catalogue.data?.items ?? [];
  const total = catalogue.data?.total ?? 0;
  const lastPage = catalogue.data === null ? 1 : Math.max(1, Math.ceil(total / PAGE_SIZE));

  const dialogPack: ContentPackResponse | null = confirming ? (detail.data ?? null) : null;

  return (
    <div className="discovery">
      <section className="panel" aria-labelledby="catalogue-heading">
        <div className="panel__header">
          <div>
            <h2 className="panel__title" id="catalogue-heading">
              Content pack catalogue
            </h2>
            <p className="panel__subtitle">
              Everything the core engine offers. A download only starts after
              you confirm it.
            </p>
          </div>
          <span className="panel__count">{total} known</span>
        </div>

        <div className="filters" role="group" aria-label="Catalogue filters">
          <label className="filters__field">
            <span className="filters__label">Cuisine</span>
            <input
              className="filters__input"
              type="search"
              value={cuisine}
              placeholder="italian"
              onChange={(event) => {
                setCuisine(event.currentTarget.value);
                setPage(1);
              }}
            />
          </label>

          <label className="filters__field">
            <span className="filters__label">State</span>
            <select
              className="filters__input"
              value={state}
              onChange={(event) => {
                setState(event.currentTarget.value as ContentPackState | "");
                setPage(1);
              }}
            >
              <option value="">All states</option>
              {CONTENT_PACK_STATES.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>

          <label className="filters__field">
            <span className="filters__label">Sort by</span>
            <select
              className="filters__input"
              value={sort}
              onChange={(event) => {
                setSort(event.currentTarget.value as ContentPackSortField);
                setPage(1);
              }}
            >
              {CONTENT_PACK_SORT_FIELDS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>

          <label className="filters__field">
            <span className="filters__label">Order</span>
            <select
              className="filters__input"
              value={order}
              onChange={(event) => {
                setOrder(event.currentTarget.value as ContentPackSortOrder);
                setPage(1);
              }}
            >
              <option value="asc">ascending</option>
              <option value="desc">descending</option>
            </select>
          </label>

          <label className="filters__toggle">
            <input
              type="checkbox"
              checked={enabledOnly}
              onChange={(event) => {
                setEnabledOnly(event.currentTarget.checked);
                setPage(1);
              }}
            />
            <span>Only enabled packs</span>
          </label>

          <Button variant="ghost" onClick={resetFilters}>
            Reset filters
          </Button>
        </div>

        {catalogue.error === null ? null : (
          <ErrorState
            title="The catalogue could not be read"
            message={catalogue.error}
            action={<Button onClick={catalogue.reload}>Try again</Button>}
          />
        )}

        {catalogue.loading && catalogue.data === null ? <Spinner label="Loading the catalogue…" /> : null}

        {catalogue.error === null && !catalogue.loading && items.length === 0 ? (
          <EmptyState
            title="No content packs match these filters"
            description="Clear the filters to see everything the core engine offers."
            action={<Button onClick={resetFilters}>Reset filters</Button>}
          />
        ) : null}

        {items.length === 0 ? null : (
          <PackGrid packs={items} selectedId={selectedId} onSelect={openPack} />
        )}

        <nav className="pagination" aria-label="Catalogue pages">
          <Button
            onClick={() => {
              setPage((previous) => Math.max(1, previous - 1));
            }}
            disabled={page <= 1}
          >
            Previous
          </Button>
          <span className="pagination__status">
            Page {page} of {lastPage}
          </span>
          <Button
            onClick={() => {
              setPage((previous) => previous + 1);
            }}
            disabled={page >= lastPage}
          >
            Next
          </Button>
        </nav>
      </section>

      <section className="panel" aria-labelledby="detail-heading">
        <h2 className="visually-hidden" id="detail-heading">
          Selected content pack
        </h2>
        <PackDetailScreen
          pack={detail.data}
          loading={detail.loading}
          error={detail.error}
          actionError={actionError}
          busy={busy}
          onDownload={() => {
            setDialogError(null);
            setConfirming(true);
          }}
          onDefer={() => {
            void deferDownload();
          }}
          onRemove={() => {
            void removePack();
          }}
          onClose={closePack}
        />
      </section>

      {dialogPack === null ? null : (
        <ConfirmationDialog
          pack={dialogPack}
          open
          busy={busy}
          error={dialogError}
          onConfirm={() => {
            void confirmDownload();
          }}
          onCancel={() => {
            setConfirming(false);
            setDialogError(null);
          }}
        />
      )}
    </div>
  );
}
