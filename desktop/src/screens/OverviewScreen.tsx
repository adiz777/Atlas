import type { JSX } from "react";

import type {
  ContentPackStartupVerificationResponse,
  ContentPackStatusResponse,
} from "@atlas/api-contracts";

import { ContentPackPanel } from "../components/ContentPackPanel";
import { StartupVerificationPanel } from "../components/StartupVerificationPanel";

/** The properties of {@link OverviewScreen}. */
export interface OverviewScreenProps {
  /** The result of the start-up integrity sweep. */
  readonly verification: ContentPackStartupVerificationResponse | null;
  /** The failure message, when the sweep could not run. */
  readonly verificationError: string | null;
  /** Whether the sweep is still running. */
  readonly verificationLoading: boolean;
  /** The installed and out-of-date content packs. */
  readonly packs: ContentPackStatusResponse | null;
  /** The failure message, when the packs could not be read. */
  readonly packsError: string | null;
  /** Whether the packs are still being loaded. */
  readonly packsLoading: boolean;
  /** Run the launch sequence again. */
  readonly onRefresh: () => void;
}

/** The engine overview: the integrity sweep and the installed packs. */
export function OverviewScreen({
  verification,
  verificationError,
  verificationLoading,
  packs,
  packsError,
  packsLoading,
  onRefresh,
}: OverviewScreenProps): JSX.Element {
  return (
    <>
      <StartupVerificationPanel
        verification={verification}
        error={verificationError}
        loading={verificationLoading}
        onRun={onRefresh}
      />

      <ContentPackPanel
        packs={packs}
        error={packsError}
        loading={packsLoading}
      />
    </>
  );
}
