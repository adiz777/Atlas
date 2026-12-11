import type { JSX } from "react";

import type { ContentPackCuisineResponse } from "@atlas/api-contracts";

/** The properties of {@link CuisineToggle}. */
export interface CuisineToggleProps {
  /** The cuisine and its current state. */
  readonly cuisine: ContentPackCuisineResponse;
  /** Whether the toggle refuses input. */
  readonly disabled?: boolean;
  /** Whether the change is being saved. */
  readonly busy?: boolean;
  /** What happens when the user flips the switch. */
  readonly onChange: (cuisine: string, enabled: boolean) => void;
}

/**
 * The enable switch of one cuisine.
 *
 * The switch is a real checkbox with `role="switch"`, so it is reachable by
 * keyboard, reports its state, and is labelled by the cuisine it controls.
 */
export function CuisineToggle({
  cuisine,
  disabled = false,
  busy = false,
  onChange,
}: CuisineToggleProps): JSX.Element {
  return (
    <label className="toggle" htmlFor={`cuisine-${cuisine.cuisine}`}>
      <input
        id={`cuisine-${cuisine.cuisine}`}
        className="toggle__input"
        type="checkbox"
        role="switch"
        checked={cuisine.enabled}
        disabled={disabled || busy}
        aria-busy={busy ? true : undefined}
        onChange={(event) => {
          onChange(cuisine.cuisine, event.currentTarget.checked);
        }}
      />
      <span className="toggle__track" aria-hidden="true">
        <span className="toggle__thumb" />
      </span>
      <span className="toggle__label">
        <span className="toggle__name">{cuisine.cuisine}</span>
        <span className="toggle__count">
          {cuisine.pack_count} {cuisine.pack_count === 1 ? "pack" : "packs"}
        </span>
      </span>
    </label>
  );
}
