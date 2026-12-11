import { useState, type JSX } from "react";

import { EngineStatusBar } from "./components/EngineStatusBar";
import { useDesktopBackend } from "./hooks/useDesktopBackend";
import { DiscoveryScreen } from "./screens/DiscoveryScreen";
import { OverviewScreen } from "./screens/OverviewScreen";
import { SettingsScreen } from "./screens/SettingsScreen";

/** The screens the shell can show. */
type View = "overview" | "discover" | "settings";

/** One entry of the navigation. */
interface NavigationEntry {
  /** The identifier of the view. */
  readonly id: View;
  /** The label of the navigation button. */
  readonly label: string;
}

/** The navigation, in the order the screens are shown. */
const NAVIGATION: readonly NavigationEntry[] = [
  { id: "overview", label: "Overview" },
  { id: "discover", label: "Discover packs" },
  { id: "settings", label: "Settings" },
];

/**
 * The ATLAS desktop client.
 *
 * The interface is a thin view over the local core engine: it shows the
 * engine's state, the result of the launch-time integrity sweep, the
 * catalogue of content packs and the cuisine preferences. Every value on the
 * screen comes from the Rust backend, which in turn talks to the engine
 * over the versioned loopback API.
 */
export function App(): JSX.Element {
  const backend = useDesktopBackend();
  const [view, setView] = useState<View>("overview");

  return (
    <div className="shell">
      <EngineStatusBar
        engine={backend.engine.data}
        health={backend.health.data}
        error={backend.engine.error ?? backend.health.error}
        loading={backend.engine.loading}
      />

      <nav className="shell__nav" aria-label="Sections">
        {NAVIGATION.map((entry) => (
          <button
            key={entry.id}
            type="button"
            className={`shell__nav-item${view === entry.id ? " shell__nav-item--active" : ""}`}
            aria-current={view === entry.id ? "page" : undefined}
            onClick={() => {
              setView(entry.id);
            }}
          >
            {entry.label}
          </button>
        ))}
      </nav>

      <main className="shell__content">
        {view === "overview" ? (
          <OverviewScreen
            verification={backend.verification.data}
            verificationError={backend.verification.error}
            verificationLoading={backend.verification.loading}
            packs={backend.packs.data}
            packsError={backend.packs.error}
            packsLoading={backend.packs.loading}
            onRefresh={backend.refresh}
          />
        ) : null}

        {view === "discover" ? (
          <DiscoveryScreen onCatalogueChanged={backend.refresh} />
        ) : null}

        {view === "settings" ? (
          <SettingsScreen
            cuisines={backend.cuisines.data}
            error={backend.cuisines.error}
            loading={backend.cuisines.loading}
            onReload={backend.refresh}
          />
        ) : null}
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
