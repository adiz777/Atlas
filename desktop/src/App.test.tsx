import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { App } from "./App";

const { ipc } = vi.hoisted(() => ({
  ipc: {
    coreEngineStart: vi.fn(),
    coreEngineStop: vi.fn(),
    coreHealth: vi.fn(),
    packStatus: vi.fn(),
    packCuisines: vi.fn(),
    startupVerification: vi.fn(),
    coreBaseUrl: vi.fn(),
    packCatalogue: vi.fn(),
    packDetail: vi.fn(),
    packConfirm: vi.fn(),
    packDefer: vi.fn(),
    packInstall: vi.fn(),
    packRemove: vi.fn(),
    packSetCuisine: vi.fn(),
  },
}));

vi.mock("./lib/ipc", () => ({
  ...ipc,
  readIpcError: (error: unknown) =>
    typeof error === "string" ? error : "the desktop backend could not complete the request",
  readIpcErrorCode: () => null,
}));

describe("App", () => {
  it("runs the start-up integrity sweep when it mounts", async () => {
    ipc.coreEngineStart.mockResolvedValue({
      state: "ready",
      baseUrl: "http://127.0.0.1:8765",
      managed: true,
      detail: "ready",
    });
    ipc.coreHealth.mockResolvedValue({
      status: "ok",
      service: "atlas-core",
      database: "connected",
    });
    ipc.startupVerification.mockResolvedValue({
      checked_at: "2026-12-11T09:30:00Z",
      verified: 1,
      failed: 0,
      results: [
        {
          pack_id: "atlas.cuisine-type.v1",
          status: "verified",
          checked_at: "2026-12-11T09:30:00Z",
          actual_hash: "sha256:abc",
          expected_hash: "sha256:abc",
          error: null,
        },
      ],
    });
    ipc.packStatus.mockResolvedValue({
      total: 1,
      installed: 1,
      out_of_date: 0,
      installed_packs: [],
      update_candidates: [],
    });
    ipc.packCuisines.mockResolvedValue({ total: 0, cuisines: [] });

    render(<App />);

    await waitFor(() => {
      expect(ipc.startupVerification).toHaveBeenCalledTimes(1);
    });

    expect(
      await screen.findByText("atlas.cuisine-type.v1"),
    ).toBeInTheDocument();
    expect(screen.getByText("Start-up integrity sweep")).toBeInTheDocument();
  });

  it("keeps the sweep result visible when the pack panels fail", async () => {
    ipc.coreEngineStart.mockResolvedValue({
      state: "ready",
      baseUrl: "http://127.0.0.1:8765",
      managed: true,
      detail: "ready",
    });
    ipc.coreHealth.mockResolvedValue({
      status: "ok",
      service: "atlas-core",
      database: "connected",
    });
    ipc.startupVerification.mockResolvedValue({
      checked_at: "2026-12-11T09:30:00Z",
      verified: 2,
      failed: 0,
      results: [],
    });
    ipc.packStatus.mockRejectedValue("no credential");
    ipc.packCuisines.mockRejectedValue("no credential");

    render(<App />);

    await waitFor(() => {
      expect(ipc.packStatus).toHaveBeenCalled();
    });

    expect((await screen.findAllByText("no credential")).length).toBe(1);
    expect(screen.getByText("2")).toBeInTheDocument();
  });

  it("shows the cuisine preferences in the settings view", async () => {
    const user = userEvent.setup();
    ipc.coreEngineStart.mockResolvedValue({
      state: "ready",
      baseUrl: "http://127.0.0.1:8765",
      managed: true,
      detail: "ready",
    });
    ipc.coreHealth.mockResolvedValue({
      status: "ok",
      service: "atlas-core",
      database: "connected",
    });
    ipc.startupVerification.mockResolvedValue({
      checked_at: "2026-12-11T09:30:00Z",
      verified: 0,
      failed: 0,
      results: [],
    });
    ipc.packStatus.mockResolvedValue({
      total: 0,
      installed: 0,
      out_of_date: 0,
      installed_packs: [],
      update_candidates: [],
    });
    ipc.packCuisines.mockResolvedValue({
      total: 1,
      cuisines: [{ cuisine: "italian", enabled: true, pack_count: 2 }],
    });

    render(<App />);

    await waitFor(() => {
      expect(ipc.packCuisines).toHaveBeenCalled();
    });

    await user.click(screen.getByRole("button", { name: "Settings" }));

    expect(await screen.findByRole("switch", { name: /italian/i })).toBeChecked();
  });
});
