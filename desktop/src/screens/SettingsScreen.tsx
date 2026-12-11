import { useState, type JSX } from "react";

import type { ContentPackCuisineListResponse, ContentPackCuisineResponse } from "@atlas/api-contracts";

import { Button } from "../components/Button";
import { CuisineToggle } from "../components/CuisineToggle";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { Spinner } from "../components/Spinner";
import { packSetCuisine, readIpcError, readIpcErrorCode } from "../lib/ipc";
import { describePackError } from "../lib/pack";

/** The properties of {@link SettingsScreen}. */
export interface SettingsScreenProps {
  /** The known cuisines and their enable state. */
  readonly cuisines: ContentPackCuisineListResponse | null;
  /** The failure message, when the preferences could not be read. */
  readonly error: string | null;
  /** Whether the preferences are still being loaded. */
  readonly loading: boolean;
  /** Read the preferences again. */
  readonly onReload: () => void;
}

/**
 * The per-cuisine preferences.
 *
 * The switch is the only way a cuisine is enabled or disabled, and every
 * change is sent to the core engine, which persists it and recomputes the
 * enablement of the packs that cover the cuisine.
 *
 * The engine is the source of truth. A change is shown straight away and is
 * rolled back when the engine refuses it.
 */
export function SettingsScreen({
  cuisines,
  error,
  loading,
  onReload,
}: SettingsScreenProps): JSX.Element {
  const [overrides, setOverrides] = useState<Record<string, ContentPackCuisineResponse>>({});
  const [busyCuisine, setBusyCuisine] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const rows: readonly ContentPackCuisineResponse[] | null =
    cuisines === null
      ? null
      : cuisines.cuisines.map((row) => overrides[row.cuisine] ?? row);

  const toggle = async (cuisine: string, enabled: boolean): Promise<void> => {
    const current = rows?.find((row) => row.cuisine === cuisine);
    if (current === undefined) {
      return;
    }
    setBusyCuisine(cuisine);
    setActionError(null);
    setOverrides((previous) => ({
      ...previous,
      [cuisine]: { ...current, enabled },
    }));
    try {
      const updated = await packSetCuisine(cuisine, enabled);
      setOverrides((previous) => ({ ...previous, [updated.cuisine]: updated }));
    } catch (failure: unknown) {
      setActionError(describePackError(readIpcErrorCode(failure), readIpcError(failure)));
      setOverrides((previous) => {
        const next = { ...previous };
        delete next[cuisine];
        return next;
      });
    } finally {
      setBusyCuisine(null);
    }
  };

  return (
    <section className="panel" aria-labelledby="settings-heading">
      <div className="panel__header">
        <div>
          <h2 className="panel__title" id="settings-heading">
            Cuisine preferences
          </h2>
          <p className="panel__subtitle">
            Disabling a cuisine hides every pack that covers it. The choice is
            stored by the core engine and survives a restart.
          </p>
        </div>
        {rows === null ? null : <span className="panel__count">{rows.length} known</span>}
      </div>

      {error === null ? null : (
        <ErrorState
          title="The preferences could not be read"
          message={error}
          action={<Button onClick={onReload}>Try again</Button>}
        />
      )}

      {actionError === null ? null : (
        <p className="panel__error" role="alert">
          {actionError}
        </p>
      )}

      {loading && rows === null ? <Spinner label="Loading the preferences…" /> : null}

      {error === null && !loading && rows !== null && rows.length === 0 ? (
        <EmptyState
          title="No cuisines are known yet"
          description="Cuisines appear here as soon as the core engine knows a content pack that covers one."
        />
      ) : null}

      {rows === null || rows.length === 0 ? null : (
        <ul className="toggles">
          {rows.map((cuisine) => (
            <li className="toggles__item" key={cuisine.cuisine}>
              <CuisineToggle
                cuisine={cuisine}
                busy={busyCuisine === cuisine.cuisine}
                onChange={(name, enabled) => {
                  void toggle(name, enabled);
                }}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
