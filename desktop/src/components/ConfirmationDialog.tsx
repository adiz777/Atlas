import { useCallback, useEffect, useId, useRef, type JSX } from "react";

import type { ContentPackResponse } from "@atlas/api-contracts";

import { Button } from "./Button";
import { LicenceBadge } from "./LicenceBadge";
import { SizeLabel } from "./SizeLabel";

/** The properties of {@link ConfirmationDialog}. */
export interface ConfirmationDialogProps {
  /** The pack the user is about to download. */
  readonly pack: ContentPackResponse;
  /** Whether the dialog is open. */
  readonly open: boolean;
  /** Whether the confirmation request is in flight. */
  readonly busy?: boolean;
  /** The failure message of the last attempt. */
  readonly error?: string | null;
  /** The user confirmed the download. */
  readonly onConfirm: () => void;
  /** The user closed the dialog without confirming. */
  readonly onCancel: () => void;
}

/** The elements that can hold the keyboard focus inside the dialog. */
const FOCUSABLE =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * The explicit download confirmation.
 *
 * The dialog is the only path to a download: it states the estimated and the
 * actual size, it keeps the keyboard focus inside itself, and it closes on
 * Escape. Nothing is requested from the core engine until the user presses
 * the confirm button.
 */
export function ConfirmationDialog({
  pack,
  open,
  busy = false,
  error = null,
  onConfirm,
  onCancel,
}: ConfirmationDialogProps): JSX.Element | null {
  const titleId = useId();
  const descriptionId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const restoreFocusRef = useRef<Element | null>(null);

  const name = pack.name ?? pack.pack_id ?? "this content pack";

  const focusable = useCallback((): HTMLElement[] => {
    const dialog = dialogRef.current;
    if (dialog === null) {
      return [];
    }
    // The selector already leaves out disabled controls. The remaining check
    // hides elements that are inside a collapsed subtree, without relying on
    // a layout engine — the dialog must trap focus the same way in every
    // rendering environment.
    return Array.from(dialog.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
      (element) => element.closest("[hidden]") === null,
    );
  }, []);

  // Remember where the focus came from, move it into the dialog and give it
  // back when the dialog closes.
  useEffect(() => {
    if (!open) {
      return;
    }
    restoreFocusRef.current = document.activeElement;
    const target = dialogRef.current?.querySelector<HTMLElement>(
      ".dialog__actions .button--primary",
    );
    target?.focus();
    return () => {
      const previous = restoreFocusRef.current;
      if (previous instanceof HTMLElement && document.contains(previous)) {
        previous.focus();
      }
    };
  }, [open]);

  // Keep Tab and Shift+Tab inside the dialog.
  useEffect(() => {
    if (!open) {
      return;
    }
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") {
        event.preventDefault();
        if (!busy) {
          onCancel();
        }
        return;
      }
      if (event.key !== "Tab") {
        return;
      }
      const elements = focusable();
      const first = elements[0];
      const last = elements[elements.length - 1];
      if (first === undefined || last === undefined) {
        return;
      }
      const active = document.activeElement;
      if (event.shiftKey) {
        if (active === first || !dialogRef.current?.contains(active)) {
          event.preventDefault();
          last.focus();
        }
        return;
      }
      if (active === last || !dialogRef.current?.contains(active)) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [busy, focusable, onCancel, open]);

  if (!open) {
    return null;
  }

  return (
    <div
      className="dialog__overlay"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busy) {
          onCancel();
        }
      }}
    >
      <div
        className="dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        ref={dialogRef}
      >
        <h2 className="dialog__title" id={titleId}>
          Download {name}?
        </h2>
        <p className="dialog__description" id={descriptionId}>
          The download starts only after you confirm. Check the size and the
          licence before you continue.
        </p>

        <dl className="dialog__facts">
          <div className="dialog__fact">
            <dt>Estimated download size</dt>
            <dd>
              <SizeLabel bytes={pack.size_estimate} label="Estimated" />
            </dd>
          </div>
          <div className="dialog__fact">
            <dt>Actual installed size</dt>
            <dd>
              <SizeLabel bytes={pack.size_actual} label="Actual" tone="muted" />
            </dd>
          </div>
          <div className="dialog__fact">
            <dt>Licence</dt>
            <dd>
              <LicenceBadge
                license={pack.license}
                category={pack.license_category}
                attributionRequired={pack.attribution_required}
              />
            </dd>
          </div>
          <div className="dialog__fact">
            <dt>Version</dt>
            <dd>{pack.version ?? "—"}</dd>
          </div>
        </dl>

        {pack.attribution_required === true && pack.attribution !== null && pack.attribution !== undefined ? (
          <p className="dialog__attribution">{pack.attribution}</p>
        ) : null}

        {error === null ? null : (
          <p className="dialog__error" role="alert">
            {error}
          </p>
        )}

        <div className="dialog__actions">
          <Button variant="ghost" onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
          <Button variant="primary" onClick={onConfirm} busy={busy}>
            {busy ? "Downloading…" : "Confirm and download"}
          </Button>
        </div>
      </div>
    </div>
  );
}
