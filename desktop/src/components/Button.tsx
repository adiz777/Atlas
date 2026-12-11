import type { JSX, ReactNode } from "react";

/** The visual weight of a button. */
export type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";

/** The properties of {@link Button}. */
export interface ButtonProps {
  /** The button label. */
  readonly children: ReactNode;
  /** What happens when the button is pressed. */
  readonly onClick?: () => void;
  /** The visual weight of the button. */
  readonly variant?: ButtonVariant;
  /** Whether the button refuses input. */
  readonly disabled?: boolean;
  /** Whether the button reports a pending operation. */
  readonly busy?: boolean;
  /**
   * The accessible name.
   *
   * Only needed when the visible label is not the name the user should hear
   * — for example a row of icon buttons.
   */
  readonly ariaLabel?: string;
  /** The element type to render. */
  readonly type?: "button" | "submit";
}

/**
 * The one button in the ATLAS interface.
 *
 * A busy button stays focusable but refuses further clicks, so the keyboard
 * user is not thrown out of the tab order while a request is in flight.
 */
export function Button({
  children,
  onClick,
  variant = "secondary",
  disabled = false,
  busy = false,
  ariaLabel,
  type = "button",
}: ButtonProps): JSX.Element {
  return (
    <button
      type={type}
      className={`button button--${variant}`}
      onClick={onClick}
      disabled={disabled || busy}
      aria-busy={busy ? true : undefined}
      aria-label={ariaLabel}
    >
      {busy ? <span className="button__spinner" aria-hidden="true" /> : null}
      {children}
    </button>
  );
}
