import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SettingsScreen } from "./SettingsScreen";

const { ipc } = vi.hoisted(() => ({
  ipc: {
    packCatalogue: vi.fn(),
    packDetail: vi.fn(),
    packConfirm: vi.fn(),
    packDefer: vi.fn(),
    packInstall: vi.fn(),
    packRemove: vi.fn(),
    packSetCuisine: vi.fn(),
  },
}));

vi.mock("../lib/ipc", () => ({
  ...ipc,
  readIpcError: (error: unknown) =>
    typeof error === "string"
      ? error
      : "the desktop backend could not complete the request",
  readIpcErrorCode: (error: unknown) => {
    if (typeof error === "object" && error !== null && "code" in error) {
      return String((error as { code: unknown }).code);
    }
    return null;
  },
}));

/** The cuisines the core engine knows about. */
const CUISINES = {
  total: 2,
  cuisines: [
    { cuisine: "italian", enabled: true, pack_count: 3 },
    { cuisine: "thai", enabled: false, pack_count: 1 },
  ],
};

describe("SettingsScreen", () => {
  beforeEach(() => {
    for (const mock of Object.values(ipc)) {
      mock.mockReset();
    }
    ipc.packSetCuisine.mockResolvedValue({
      cuisine: "thai",
      enabled: true,
      pack_count: 1,
    });
  });

  it("shows the enable state of every cuisine", () => {
    render(
      <SettingsScreen
        cuisines={CUISINES}
        error={null}
        loading={false}
        onReload={vi.fn()}
      />,
    );

    expect(screen.getByRole("switch", { name: /italian/i })).toBeChecked();
    expect(screen.getByRole("switch", { name: /thai/i })).not.toBeChecked();
  });

  it("saves the new state of a cuisine to the core engine", async () => {
    const user = userEvent.setup();
    render(
      <SettingsScreen
        cuisines={CUISINES}
        error={null}
        loading={false}
        onReload={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("switch", { name: /thai/i }));

    await waitFor(() => {
      expect(ipc.packSetCuisine).toHaveBeenCalledTimes(1);
    });
    expect(ipc.packSetCuisine).toHaveBeenCalledWith("thai", true);
  });

  it("puts the switch back when the change could not be saved", async () => {
    const user = userEvent.setup();
    ipc.packSetCuisine.mockRejectedValue("the engine refused the change");

    render(
      <SettingsScreen
        cuisines={CUISINES}
        error={null}
        loading={false}
        onReload={vi.fn()}
      />,
    );

    const toggle = screen.getByRole("switch", { name: /thai/i });
    await user.click(toggle);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "the engine refused the change",
    );
    expect(toggle).not.toBeChecked();
  });

  it("reports a failure to read the preferences", () => {
    render(
      <SettingsScreen
        cuisines={null}
        error="no credential"
        loading={false}
        onReload={vi.fn()}
      />,
    );

    expect(screen.getByText("The preferences could not be read")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("no credential");
  });
});
