import type { JSX } from "react";

import type { ContentPackResponse } from "@atlas/api-contracts";

import { toneForPackState } from "../lib/pack";
import { Badge } from "./Badge";
import { LicenceBadge } from "./LicenceBadge";
import { SizeLabel } from "./SizeLabel";

/** The properties of {@link PackCard}. */
export interface PackCardProps {
  /** The pack as the core engine reports it. */
  readonly pack: ContentPackResponse;
  /** Whether this pack is the one currently open in the detail view. */
  readonly selected?: boolean | undefined;
  /** What happens when the pack is opened. */
  readonly onSelect?: ((packId: string) => void) | undefined;
}

/**
 * One content pack in the catalogue grid.
 *
 * The pack name is the control that opens the detail view, so the grid has
 * exactly one tab stop per pack and the name is the accessible name of that
 * control.
 */
export function PackCard({ pack, selected = false, onSelect }: PackCardProps): JSX.Element {
  const packId = pack.pack_id ?? "";
  const name = pack.name ?? packId;

  return (
    <article
      className={`pack-card${selected ? " pack-card--selected" : ""}`}
      aria-label={name}
    >
      <header className="pack-card__header">
        <h3 className="pack-card__title">
          {onSelect === undefined ? (
            name
          ) : (
            <button
              type="button"
              className="pack-card__link"
              onClick={() => {
                onSelect(packId);
              }}
              aria-current={selected ? "true" : undefined}
            >
              {name}
            </button>
          )}
        </h3>
        <Badge tone={toneForPackState(pack.state)}>{pack.state ?? "unknown"}</Badge>
      </header>

      {packId.length === 0 ? null : <code className="pack-card__id">{packId}</code>}

      {pack.description === null || pack.description === undefined ? null : (
        <p className="pack-card__description">{pack.description}</p>
      )}

      <dl className="pack-card__facts">
        <div className="pack-card__fact">
          <dt>Version</dt>
          <dd>{pack.version ?? "—"}</dd>
        </div>
        <div className="pack-card__fact">
          <dt>Size</dt>
          <dd>
            <SizeLabel bytes={pack.size_estimate} label="Estimated" />
          </dd>
        </div>
        <div className="pack-card__fact">
          <dt>Licence</dt>
          <dd>
            <LicenceBadge
              license={pack.license}
              category={pack.license_category}
              attributionRequired={pack.attribution_required}
            />
          </dd>
        </div>
      </dl>

      {pack.cuisines === null || pack.cuisines === undefined || pack.cuisines.length === 0 ? null : (
        <ul className="pack-card__cuisines" aria-label={`Cuisines of ${name}`}>
          {pack.cuisines.map((cuisine) => (
            <li className="tag" key={cuisine}>
              {cuisine}
            </li>
          ))}
        </ul>
      )}
    </article>
  );
}
