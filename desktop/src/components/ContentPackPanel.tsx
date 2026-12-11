import type { JSX } from "react";

import type { ContentPackStatusResponse } from "@atlas/api-contracts";

import { formatBytes, formatDate } from "../lib/format";

/** The properties of {@link ContentPackPanel}. */
export interface ContentPackPanelProps {
  /** The installed and out-of-date content packs. */
  readonly packs: ContentPackStatusResponse | null;
  /** The failure message, when the packs could not be read. */
  readonly error: string | null;
  /** Whether the packs are still being loaded. */
  readonly loading: boolean;
}

/** The badge colour for a pack lifecycle state. */
function toneForState(state: string): "ok" | "warn" | "bad" | "neutral" {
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
    default:
      return "neutral";
  }
}

/**
 * The installed content packs and the updates on offer.
 *
 * The update list is advisory: the core engine reports what is newer, but
 * the install path does not enforce the dependency order yet.
 */
export function ContentPackPanel({
  packs,
  error,
  loading,
}: ContentPackPanelProps): JSX.Element {
  return (
    <section className="panel" aria-labelledby="content-packs-heading">
      <div className="panel__header">
        <div>
          <h2 className="panel__title" id="content-packs-heading">
            Content packs
          </h2>
          <p className="panel__subtitle">
            What is installed locally, and what has a newer version on offer.
          </p>
        </div>
        {packs === null ? null : (
          <ul className="summary summary--compact" aria-label="Pack summary">
            <li className="summary__item">
              <span className="summary__value">{packs.total}</span>
              <span className="summary__label">known</span>
            </li>
            <li className="summary__item summary__item--ok">
              <span className="summary__value">{packs.installed}</span>
              <span className="summary__label">installed</span>
            </li>
            <li
              className={`summary__item ${
                packs.out_of_date > 0 ? "summary__item--warn" : ""
              }`}
            >
              <span className="summary__value">{packs.out_of_date}</span>
              <span className="summary__label">out of date</span>
            </li>
          </ul>
        )}
      </div>

      {error !== null ? (
        <p className="panel__error" role="alert">
          {error}
        </p>
      ) : null}

      {loading && packs === null ? (
        <p className="panel__empty">Loading the content packs…</p>
      ) : null}

      {packs === null ? null : (
        <>
          <h3 className="panel__section-title">Installed</h3>
          {packs.installed_packs.length === 0 ? (
            <p className="panel__empty">No content packs are installed yet.</p>
          ) : (
            <table className="table">
              <caption className="visually-hidden">Installed content packs</caption>
              <thead>
                <tr>
                  <th scope="col">Pack</th>
                  <th scope="col">Version</th>
                  <th scope="col">State</th>
                  <th scope="col">Size</th>
                  <th scope="col">Installed</th>
                </tr>
              </thead>
              <tbody>
                {packs.installed_packs.map((pack) => (
                  <tr key={pack.pack_id}>
                    <th scope="row">
                      <span className="table__name">{pack.name}</span>
                      <code className="table__id">{pack.pack_id}</code>
                    </th>
                    <td>
                      {pack.installed_version}
                      {pack.offered_version !== pack.installed_version ? (
                        <span className="table__offered"> → {pack.offered_version}</span>
                      ) : null}
                    </td>
                    <td>
                      <span className={`badge badge--${toneForState(pack.state)}`}>
                        {pack.state}
                      </span>
                    </td>
                    <td>{formatBytes(pack.size_actual)}</td>
                    <td>{formatDate(pack.installed_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <h3 className="panel__section-title">Updates on offer</h3>
          {packs.update_candidates.length === 0 ? (
            <p className="panel__empty">Every installed pack is up to date.</p>
          ) : (
            <table className="table">
              <caption className="visually-hidden">Content pack updates on offer</caption>
              <thead>
                <tr>
                  <th scope="col">Pack</th>
                  <th scope="col">From</th>
                  <th scope="col">To</th>
                  <th scope="col">Size</th>
                  <th scope="col">Licence</th>
                  <th scope="col">Cuisines</th>
                </tr>
              </thead>
              <tbody>
                {packs.update_candidates.map((candidate) => (
                  <tr key={candidate.pack_id}>
                    <th scope="row">
                      <span className="table__name">{candidate.name}</span>
                      <code className="table__id">{candidate.pack_id}</code>
                    </th>
                    <td>{candidate.current_version}</td>
                    <td>{candidate.target_version}</td>
                    <td>{formatBytes(candidate.size_estimate)}</td>
                    <td>
                      <code>{candidate.license}</code>
                    </td>
                    <td>
                      {candidate.cuisines.length === 0
                        ? "—"
                        : candidate.cuisines.join(", ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </section>
  );
}
