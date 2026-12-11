import type { JSX, ReactNode } from "react";

/** The properties of {@link EmptyState}. */
export interface EmptyStateProps {
  /** The headline of the empty state. */
  readonly title: string;
  /** The explanation of why there is nothing to show. */
  readonly description?: string;
  /** An optional action, usually a button. */
  readonly action?: ReactNode;
}

/**
 * The state of a view that has nothing to show.
 *
 * An empty result is not an error, so the state is not announced with
 * `role="alert"` — it would interrupt the user for a normal outcome.
 */
export function EmptyState({ title, description, action }: EmptyStateProps): JSX.Element {
  return (
    <div className="state state--empty">
      <p className="state__title">{title}</p>
      {description === undefined ? null : (
        <p className="state__description">{description}</p>
      )}
      {action === undefined ? null : <div className="state__action">{action}</div>}
    </div>
  );
}
