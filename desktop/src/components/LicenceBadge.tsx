import type { JSX } from "react";

import { Badge, type BadgeTone } from "./Badge";

/** The properties of {@link LicenceBadge}. */
export interface LicenceBadgeProps {
  /** The canonical SPDX licence identifier. */
  readonly license: string | null | undefined;
  /** The licence assessment category reported by the engine. */
  readonly category?: string | null | undefined;
  /** Whether the licence requires the attribution to be displayed. */
  readonly attributionRequired?: boolean | null | undefined;
}

/** The tone that matches a licence assessment category. */
function toneForCategory(category: string | null | undefined): BadgeTone {
  switch (category) {
    case "permissive":
      return "ok";
    case "copyleft":
      return "warn";
    case "restricted":
    case "proprietary":
      return "bad";
    default:
      return "neutral";
  }
}

/**
 * The licence of a content pack.
 *
 * A pack whose licence requires attribution carries an explicit marker, so
 * the obligation is visible in the catalogue and not only on the detail
 * screen.
 */
export function LicenceBadge({
  license,
  category,
  attributionRequired = false,
}: LicenceBadgeProps): JSX.Element {
  if (license === null || license === undefined || license.trim().length === 0) {
    return <Badge tone="bad">Licence unknown</Badge>;
  }

  return (
    <span className="licence">
      <Badge
        tone={toneForCategory(category)}
        title={category === null || category === undefined ? undefined : category}
      >
        {license}
      </Badge>
      {attributionRequired ? (
        <span className="licence__attribution">Attribution required</span>
      ) : null}
    </span>
  );
}
