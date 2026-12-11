import type { JSX } from "react";

import type { ContentPackCuisineListResponse } from "@atlas/api-contracts";

/** The properties of {@link CuisinePanel}. */
export interface CuisinePanelProps {
  /** The known cuisines and their enable state. */
  readonly cuisines: ContentPackCuisineListResponse | null;
  /** The failure message, when the preferences could not be read. */
  readonly error: string | null;
  /** Whether the preferences are still being loaded. */
  readonly loading: boolean;
}

/**
 * The cuisine preferences.
 *
 * The desktop client shows the preferences; editing them is a later task,
 * so every value is rendered as read-only state.
 */
export function CuisinePanel({
  cuisines,
  error,
  loading,
}: CuisinePanelProps): JSX.Element {
  return (
    <section className="panel" aria-labelledby="cuisines-heading">
      <div className="panel__header">
        <div>
          <h2 className="panel__title" id="cuisines-heading">
            Cuisines
          </h2>
          <p className="panel__subtitle">
            The cuisines ATLAS knows about, and whether each one is enabled.
          </p>
        </div>
        {cuisines === null ? null : (
          <span className="panel__count">{cuisines.total} known</span>
        )}
      </div>

      {error !== null ? (
        <p className="panel__error" role="alert">
          {error}
        </p>
      ) : null}

      {loading && cuisines === null ? (
        <p className="panel__empty">Loading the cuisines…</p>
      ) : null}

      {cuisines === null ? null : cuisines.cuisines.length === 0 ? (
        <p className="panel__empty">No cuisines are known yet.</p>
      ) : (
        <ul className="chips">
          {cuisines.cuisines.map((cuisine) => (
            <li
              className={`chip chip--${cuisine.enabled ? "on" : "off"}`}
              key={cuisine.cuisine}
            >
              <span className="chip__name">{cuisine.cuisine}</span>
              <span className="chip__count">{cuisine.pack_count}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
