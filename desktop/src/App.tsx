import type { JSX } from "react";

import { ContentPackPanel } from "./components/ContentPackPanel";
import { CuisinePanel } from "./components/CuisinePanel";
import { EngineStatusBar } from "./components/EngineStatusBar";
import { StartupVerificationPanel } from "./components/StartupVerificationPanel";
import { useDesktopBackend } from "./hooks/useDesktopBackend";

/**
 * The ATLAS desktop client.
 *
 * The interface is a thin view over the local core engine: it shows the
 * engine's state, the result of the launch-time integrity sweep, the
 * installed content packs and the cuisine preferences. Every value on the
 * screen comes from the Rust backend, which in turn talks to the engine
 * over the versioned loopback API.
 */
export function App(): JSX.Element {
  const backend = useDesktopBackend();

  return (
    <div className="shell">
      <EngineStatusBar
        engine={backend.engine.data}
        health={backend.health.data}
        error={backend.engine.error ?? backend.health.error}
        loading={backend.engine.loading}
      />

      <main className="shell__content">
        <StartupVerificationPanel
          verification={backend.verification.data}
          error={backend.verification.error}
          loading={backend.verification.loading}
          onRun={backend.refresh}
        />

        <ContentPackPanel
          packs={backend.packs.data}
          error={backend.packs.error}
          loading={backend.packs.loading}
        />

        <CuisinePanel
          cuisines={backend.cuisines.data}
          error={backend.cuisines.error}
          loading={backend.cuisines.loading}
        />
      </main>

      <footer className="shell__footer">
        <p>
          The core engine runs on this machine. No content pack, credential or
          personal data leaves it.
        </p>
      </footer>
    </div>
  );
}
