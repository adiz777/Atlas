import type { JSX, ReactNode } from "react";

/** The properties of {@link ErrorState}. */
export interface ErrorStateProps {
  /** The headline of the failure. */
  readonly title: string;
  /** The failure message reported by the backend. */
  readonly message?: string | null;
  /** An optional action, usually a retry button. */
  readonly action?: ReactNode;
}

/**
 * The state of a view that could not be loaded.
 *
 * The failure is announced with `role="alert"`, because the user asked for
 * data and did not get it.
 */
export function ErrorState({ title, message, action }: ErrorStateProps): JSX.Element {
  return (
    <div className="state state--error" role="alert">
      <p className="state__title">{title}</p>
      {message === undefined || message === null ? null : (
        <p className="state__description">{message}</p>
      )}
      {action === undefined ? null : <div className="state__action">{action}</div>}
    </div>
  );
}
