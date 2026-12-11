import type { JSX } from "react";

import type { DesktopCoreEngineStatus, DesktopCoreHealth } from "../lib/ipc";

/** The properties of {@link EngineStatusBar}. */
export interface EngineStatusBarProps {
  /** The state of the core engine process. */
  readonly engine: DesktopCoreEngineStatus | null;
  /** The health payload of the core engine. */
  readonly health: DesktopCoreHealth | null;
  /** The failure message, when the core engine could not be reached. */
  readonly error: string | null;
  /** Whether the core engine state is still being loaded. */
  readonly loading: boolean;
}

/** The badge colour for a core-engine state. */
function toneFor(state: string): "ok" | "warn" | "bad" {
  if (state === "ready") {
    return "ok";
  }
  if (state === "starting") {
    return "warn";
  }
  return "bad";
}

/**
 * The header of the desktop client.
 *
 * It reports the only three facts an operator needs at a glance: whether
 * the core engine is reachable, where it is listening, and whether the
 * database is connected.
 */
export function EngineStatusBar({
  engine,
  health,
  error,
  loading,
}: EngineStatusBarProps): JSX.Element {
  const state = engine?.state ?? (loading ? "starting" : "stopped");
  const tone = error !== null ? "bad" : toneFor(state);

  return (
    <header className="engine-bar">
      <div className="engine-bar__identity">
        <span className="engine-bar__mark" aria-hidden="true" />
        <div>
          <h1 className="engine-bar__title">ATLAS</h1>
          <p className="engine-bar__subtitle">Offline-first content platform</p>
        </div>
      </div>

      <dl className="engine-bar__facts">
        <div className="engine-bar__fact">
          <dt>Core engine</dt>
          <dd>
            <span className={`badge badge--${tone}`} role="status">
              {error !== null ? "unreachable" : state}
            </span>
          </dd>
        </div>
        <div className="engine-bar__fact">
          <dt>Address</dt>
          <dd>
            <code>{engine?.baseUrl ?? "—"}</code>
          </dd>
        </div>
        <div className="engine-bar__fact">
          <dt>Database</dt>
          <dd>
            <code>{health?.database ?? "—"}</code>
          </dd>
        </div>
        <div className="engine-bar__fact">
          <dt>Service</dt>
          <dd>
            <code>{health?.service ?? "—"}</code>
          </dd>
        </div>
      </dl>

      {error !== null ? (
        <p className="engine-bar__error" role="alert">
          {error}
        </p>
      ) : null}
    </header>
  );
}
