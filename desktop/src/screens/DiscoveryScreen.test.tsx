import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ContentPackResponse } from "@atlas/api-contracts";

import { DiscoveryScreen } from "./DiscoveryScreen";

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

/** A pack in the catalogue. */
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

/** Let the catalogue and the detail resolve. */
async function openPack(): Promise<void> {
  await waitFor(() => {
    expect(ipc.packCatalogue).toHaveBeenCalled();
  });
  const link = await screen.findByRole("button", { name: "Italian cuisine" });
  await userEvent.setup().click(link);
  await screen.findByRole("button", { name: "Download" });
}

describe("DiscoveryScreen", () => {
  beforeEach(() => {
    for (const mock of Object.values(ipc)) {
      mock.mockReset();
    }
    ipc.packCatalogue.mockResolvedValue({
      page: 1,
      per_page: 20,
      total: 1,
      items: [PACK],
    });
    ipc.packDetail.mockResolvedValue(PACK);
    ipc.packConfirm.mockResolvedValue({ ...PACK, state: "confirmed" });
    ipc.packInstall.mockResolvedValue({ ...PACK, state: "installed" });
    ipc.packDefer.mockResolvedValue({ ...PACK, state: "deferred" });
    ipc.packRemove.mockResolvedValue({ ...PACK, state: "removed" });
  });

  it("lists the catalogue the core engine reports", async () => {
    render(<DiscoveryScreen />);

    expect(await screen.findByText("1 known")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Italian cuisine" })).toBeInTheDocument();
    expect(screen.getByText("Content pack catalogue")).toBeInTheDocument();
  });

  it("reports an empty catalogue", async () => {
    ipc.packCatalogue.mockResolvedValue({
      page: 1,
      per_page: 20,
      total: 0,
      items: [],
    });
    render(<DiscoveryScreen />);

    expect(await screen.findByText("No content packs match these filters")).toBeInTheDocument();
  });

  it("reports a failure to read the catalogue", async () => {
    ipc.packCatalogue.mockRejectedValue("no credential");
    render(<DiscoveryScreen />);

    expect(await screen.findByText("The catalogue could not be read")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("no credential");
  });

  it("does not download anything before the confirmation is accepted", async () => {
    const user = userEvent.setup();
    render(<DiscoveryScreen />);
    await openPack();

    await user.click(screen.getByRole("button", { name: "Download" }));

    // The dialog is open, and nothing was requested from the engine.
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(ipc.packConfirm).not.toHaveBeenCalled();
    expect(ipc.packInstall).not.toHaveBeenCalled();
  });

  it("records the confirmation before it starts the download", async () => {
    const user = userEvent.setup();
    const order: string[] = [];
    ipc.packConfirm.mockImplementation(() => {
      order.push("confirm");
      return Promise.resolve({ ...PACK, state: "confirmed" });
    });
    ipc.packInstall.mockImplementation(() => {
      order.push("install");
      return Promise.resolve({ ...PACK, state: "installed" });
    });

    render(<DiscoveryScreen />);
    await openPack();

    await user.click(screen.getByRole("button", { name: "Download" }));
    await user.click(screen.getByRole("button", { name: "Confirm and download" }));

    await waitFor(() => {
      expect(ipc.packInstall).toHaveBeenCalledTimes(1);
    });

    expect(ipc.packConfirm).toHaveBeenCalledTimes(1);
    expect(ipc.packConfirm).toHaveBeenCalledWith("atlas.cuisine-italian.v1");
    expect(ipc.packInstall).toHaveBeenCalledWith("atlas.cuisine-italian.v1");
    expect(order).toEqual(["confirm", "install"]);
  });

  it("explains that no content-pack source is configured", async () => {
    const user = userEvent.setup();
    ipc.packInstall.mockRejectedValue({
      code: "ERR_PACK_SOURCE_UNAVAILABLE",
      message: "No content-pack source is configured for this installation",
    });

    render(<DiscoveryScreen />);
    await openPack();

    await user.click(screen.getByRole("button", { name: "Download" }));
    await user.click(screen.getByRole("button", { name: "Confirm and download" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("No content-pack source is configured");
    expect(alert).toHaveTextContent("ATLAS_CONTENT_PACK_SOURCE");
    // The dialog stays open, so the user can read the failure.
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("postpones the decision without downloading", async () => {
    const user = userEvent.setup();
    render(<DiscoveryScreen />);
    await openPack();

    await user.click(screen.getByRole("button", { name: "Decide later" }));

    await waitFor(() => {
      expect(ipc.packDefer).toHaveBeenCalledWith("atlas.cuisine-italian.v1");
    });
    expect(ipc.packInstall).not.toHaveBeenCalled();
  });
});
