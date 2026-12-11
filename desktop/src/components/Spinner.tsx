import type { JSX } from "react";

/** The properties of {@link Spinner}. */
export interface SpinnerProps {
  /** The message announced while the work is in flight. */
  readonly label?: string;
}

/**
 * A busy indicator.
 *
 * The indicator is `role="status"`, so assistive technology announces the
 * label without stealing the focus.
 */
export function Spinner({ label = "Working…" }: SpinnerProps): JSX.Element {
  return (
    <span className="spinner" role="status">
      <span className="spinner__ring" aria-hidden="true" />
      <span className="spinner__label">{label}</span>
    </span>
  );
}
