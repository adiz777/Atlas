import type { JSX } from "react";

import type { ContentPackResponse } from "@atlas/api-contracts";

import { PackCard } from "./PackCard";

/** The properties of {@link PackGrid}. */
export interface PackGridProps {
  /** The packs on the current page. */
  readonly packs: readonly ContentPackResponse[];
  /** The identifier of the pack that is currently open. */
  readonly selectedId?: string | null | undefined;
  /** What happens when a pack is opened. */
  readonly onSelect?: ((packId: string) => void) | undefined;
}

/** The catalogue grid. */
export function PackGrid({ packs, selectedId = null, onSelect }: PackGridProps): JSX.Element {
  return (
    <ul className="pack-grid">
      {packs.map((pack) => (
        <li className="pack-grid__item" key={pack.pack_id ?? pack.name ?? ""}>
          <PackCard
            pack={pack}
            selected={pack.pack_id !== null && pack.pack_id !== undefined && pack.pack_id === selectedId}
            onSelect={onSelect}
          />
        </li>
      ))}
    </ul>
  );
}
