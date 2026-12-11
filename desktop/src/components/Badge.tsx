import type { JSX, ReactNode } from "react";

/** The semantic tone of a badge. */
export type BadgeTone = "ok" | "warn" | "bad" | "neutral" | "info";

/** The properties of {@link Badge}. */
export interface BadgeProps {
  /** The text inside the badge. */
  readonly children: ReactNode;
  /** The semantic tone. */
  readonly tone?: BadgeTone;
  /** An optional longer description for assistive technology. */
  readonly title?: string | undefined;
}

/** A small, colour-coded label. */
export function Badge({ children, tone = "neutral", title }: BadgeProps): JSX.Element {
  return (
    <span className={`badge badge--${tone}`} title={title}>
      {children}
    </span>
  );
}
