import type { JSX } from "react";

import type { ContentPackStartupVerificationResponse } from "@atlas/api-contracts";

import { formatDate } from "../lib/format";

/** The properties of {@link StartupVerificationPanel}. */
export interface StartupVerificationPanelProps {
  /** The result of the start-up integrity sweep. */
  readonly verification: ContentPackStartupVerificationResponse | null;
  /** The failure message, when the sweep could not run. */
  readonly error: string | null;
  /** Whether the sweep is still running. */
  readonly loading: boolean;
  /** Run the sweep again. */
  readonly onRun: () => void;
}

/**
 * The launch-time integrity sweep.
 *
 * The core engine never verifies packs on import — the desktop client is
 * what triggers the sweep — so this panel is the visible proof that the
 * check actually happened.
 */
export function StartupVerificationPanel({
  verification,
  error,
  loading,
  onRun,
}: StartupVerificationPanelProps): JSX.Element {
  const verified = verification?.verified ?? 0;
  const failed = verification?.failed ?? 0;
  const healthy = failed === 0 && verification !== null;

  return (
    <section className="panel" aria-labelledby="startup-verification-heading">
      <div className="panel__header">
        <div>
          <h2 className="panel__title" id="startup-verification-heading">
            Start-up integrity sweep
          </h2>
          <p className="panel__subtitle">
            Every installed content pack is checked against its recorded digest
            when the desktop client starts.
          </p>
        </div>
        <button className="button" type="button" onClick={onRun} disabled={loading}>
          {loading ? "Checking…" : "Run again"}
        </button>
      </div>

      {error !== null ? (
        <p className="panel__error" role="alert">
          {error}
        </p>
      ) : null}

      {verification === null ? null : (
        <>
          <ul className="summary" aria-label="Sweep summary">
            <li className={`summary__item summary__item--${healthy ? "ok" : "bad"}`}>
              <span className="summary__value">{verified}</span>
              <span className="summary__label">verified</span>
            </li>
            <li className={`summary__item summary__item--${failed > 0 ? "bad" : "ok"}`}>
              <span className="summary__value">{failed}</span>
              <span className="summary__label">failed</span>
            </li>
            <li className="summary__item">
              <span className="summary__value">{formatDate(verification.checked_at)}</span>
              <span className="summary__label">checked at</span>
            </li>
          </ul>

          {verification.results.length === 0 ? (
            <p className="panel__empty">No content packs are installed yet.</p>
          ) : (
            <table className="table">
              <caption className="visually-hidden">Per-pack integrity results</caption>
              <thead>
                <tr>
                  <th scope="col">Pack</th>
                  <th scope="col">Status</th>
                  <th scope="col">Checked</th>
                  <th scope="col">Detail</th>
                </tr>
              </thead>
              <tbody>
                {verification.results.map((result) => (
                  <tr key={result.pack_id}>
                    <th scope="row">
                      <code>{result.pack_id}</code>
                    </th>
                    <td>
                      <span
                        className={`badge badge--${
                          result.status === "verified" ? "ok" : "bad"
                        }`}
                      >
                        {result.status}
                      </span>
                    </td>
                    <td>{formatDate(result.checked_at)}</td>
                    <td>{result.error ?? "—"}</td>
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
