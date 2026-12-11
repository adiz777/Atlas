import type { JSX, ReactNode } from "react";

/** The properties of {@link Card}. */
export interface CardProps {
  /** The card content. */
  readonly children: ReactNode;
  /** An optional heading rendered above the content. */
  readonly title?: string | undefined;
  /** An optional supporting line under the heading. */
  readonly subtitle?: string | undefined;
  /** Extra class names for the card element. */
  readonly className?: string | undefined;
  /** The accessible name of the card region. */
  readonly ariaLabel?: string | undefined;
}

/**
 * A titled region.
 *
 * The card is a plain section with a heading, so a screen reader announces
 * it as a landmark with a name instead of as an anonymous group of boxes.
 */
export function Card({
  children,
  title,
  subtitle,
  className,
  ariaLabel,
}: CardProps): JSX.Element {
  return (
    <section
      className={className === undefined ? "card" : `card ${className}`}
      aria-label={title === undefined ? ariaLabel : undefined}
    >
      {title === undefined ? null : (
        <header className="card__header">
          <h3 className="card__title">{title}</h3>
          {subtitle === undefined ? null : (
            <p className="card__subtitle">{subtitle}</p>
          )}
        </header>
      )}
      <div className="card__body">{children}</div>
    </section>
  );
}
