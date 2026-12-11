import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { ContentPackResponse } from "@atlas/api-contracts";

import { ConfirmationDialog } from "./ConfirmationDialog";

/** A pack with both a declared and a measured size. */
const PACK: ContentPackResponse = {
  pack_id: "atlas.cuisine-italian.v1",
  name: "Italian cuisine",
  version: "1.0.0",
  description: "Recipes and ingredients for Italian cooking.",
  license: "CC-BY-4.0",
  license_category: "copyleft",
  attribution_required: true,
  attribution: "© The ATLAS contributors",
  size_estimate: 12_582_912,
  size_actual: 13_631_488,
  cuisines: ["italian"],
  state: "discovered",
};

/** Render the dialog with sensible defaults. */
function renderDialog(overrides: Partial<Parameters<typeof ConfirmationDialog>[0]> = {}) {
  const onConfirm = vi.fn();
  const onCancel = vi.fn();
  render(
    <ConfirmationDialog
      pack={PACK}
      open
      onConfirm={onConfirm}
      onCancel={onCancel}
      {...overrides}
    />,
  );
  return { onConfirm, onCancel };
}

describe("ConfirmationDialog", () => {
  it("has an accessible name and a description", () => {
    renderDialog();

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAccessibleName("Download Italian cuisine?");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAccessibleDescription(
      "The download starts only after you confirm. Check the size and the licence before you continue.",
    );
  });

  it("shows the estimated and the actual size", () => {
    renderDialog();

    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("12.0 MB")).toBeInTheDocument();
    expect(within(dialog).getByText("13.0 MB")).toBeInTheDocument();
    expect(within(dialog).getByText("Estimated download size")).toBeInTheDocument();
    expect(within(dialog).getByText("Actual installed size")).toBeInTheDocument();
  });

  it("shows the licence and the attribution of the pack", () => {
    renderDialog();

    expect(screen.getByText("CC-BY-4.0")).toBeInTheDocument();
    expect(screen.getByText("Attribution required")).toBeInTheDocument();
    expect(screen.getByText("© The ATLAS contributors")).toBeInTheDocument();
  });

  it("does not download anything until the user confirms", async () => {
    const user = userEvent.setup();
    const { onConfirm, onCancel } = renderDialog();

    expect(onConfirm).not.toHaveBeenCalled();
    expect(onCancel).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onConfirm).not.toHaveBeenCalled();
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("confirms only when the confirm button is pressed", async () => {
    const user = userEvent.setup();
    const { onConfirm, onCancel } = renderDialog();

    await user.click(screen.getByRole("button", { name: "Confirm and download" }));

    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(onCancel).not.toHaveBeenCalled();
  });

  it("closes on Escape", async () => {
    const user = userEvent.setup();
    const { onConfirm, onCancel } = renderDialog();

    await user.keyboard("{Escape}");

    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onConfirm).not.toHaveBeenCalled();
  });

  it("keeps the keyboard focus inside the dialog", async () => {
    const user = userEvent.setup();
    renderDialog();

    const dialog = screen.getByRole("dialog");
    const cancel = screen.getByRole("button", { name: "Cancel" });
    const confirm = screen.getByRole("button", { name: "Confirm and download" });

    // The focus starts on the confirm button, so the user can act without
    // hunting for it.
    expect(document.activeElement).toBe(confirm);

    // Tab on the last control wraps to the first one.
    await user.tab();
    expect(document.activeElement).toBe(cancel);
    expect(dialog.contains(document.activeElement)).toBe(true);

    // Shift+Tab on the first control wraps to the last one.
    await user.tab({ shift: true });
    expect(document.activeElement).toBe(confirm);
    expect(dialog.contains(document.activeElement)).toBe(true);
  });

  it("gives the keyboard focus back when it closes", async () => {
    const { rerender } = render(<button type="button">Open</button>);

    const opener = screen.getByRole("button", { name: "Open" });
    opener.focus();

    rerender(
      <>
        <button type="button">Open</button>
        <ConfirmationDialog pack={PACK} open onConfirm={vi.fn()} onCancel={vi.fn()} />
      </>,
    );

    expect(document.activeElement).not.toBe(opener);

    rerender(
      <>
        <button type="button">Open</button>
        <ConfirmationDialog pack={PACK} open={false} onConfirm={vi.fn()} onCancel={vi.fn()} />
      </>,
    );

    expect(document.activeElement).toBe(opener);
  });

  it("reports a failure inside the dialog", () => {
    renderDialog({ error: "No content-pack source is configured." });

    expect(screen.getByRole("alert")).toHaveTextContent(
      "No content-pack source is configured.",
    );
  });

  it("refuses to confirm while the request is in flight", async () => {
    const user = userEvent.setup();
    const { onConfirm } = renderDialog({ busy: true });

    expect(screen.getByRole("button", { name: "Downloading…" })).toBeDisabled();

    await user.keyboard("{Escape}");
    expect(onConfirm).not.toHaveBeenCalled();
  });
});
