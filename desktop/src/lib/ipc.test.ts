import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  coreBaseUrl,
  coreEngineStart,
  coreHealth,
  isDesktopErrorPayload,
  packCatalogue,
  packConfirm,
  packCuisines,
  packDefer,
  packDetail,
  packInstall,
  packRemove,
  packSetCuisine,
  packStatus,
  readIpcError,
  readIpcErrorCode,
  startupVerification,
} from "./ipc";

const { invokeMock } = vi.hoisted(() => ({ invokeMock: vi.fn() }));

vi.mock("@tauri-apps/api/core", () => ({ invoke: invokeMock }));

describe("the IPC bridge", () => {
  beforeEach(() => {
    invokeMock.mockReset();
  });

  it("calls the Tauri command that owns each operation", async () => {
    invokeMock.mockResolvedValue({ status: "ok" });

    await coreHealth();
    expect(invokeMock).toHaveBeenLastCalledWith("core_health");

    await coreEngineStart();
    expect(invokeMock).toHaveBeenLastCalledWith("core_engine_start");

    await packStatus();
    expect(invokeMock).toHaveBeenLastCalledWith("pack_status");

    await packCuisines();
    expect(invokeMock).toHaveBeenLastCalledWith("pack_cuisines");

    await startupVerification();
    expect(invokeMock).toHaveBeenLastCalledWith("startup_verification");

    await coreBaseUrl();
    expect(invokeMock).toHaveBeenLastCalledWith("core_base_url");
  });

  it("calls the Tauri command that owns each content-pack operation", async () => {
    invokeMock.mockResolvedValue({ status: "ok" });

    await packCatalogue({ page: 2, perPage: 20, sort: "name", order: "asc" });
    expect(invokeMock).toHaveBeenLastCalledWith("pack_catalogue", {
      query: { page: 2, perPage: 20, sort: "name", order: "asc" },
    });

    await packDetail("atlas.cuisine-italian.v1");
    expect(invokeMock).toHaveBeenLastCalledWith("pack_detail", {
      packId: "atlas.cuisine-italian.v1",
    });

    await packConfirm("atlas.cuisine-italian.v1");
    expect(invokeMock).toHaveBeenLastCalledWith("pack_confirm", {
      packId: "atlas.cuisine-italian.v1",
    });

    await packDefer("atlas.cuisine-italian.v1");
    expect(invokeMock).toHaveBeenLastCalledWith("pack_defer", {
      packId: "atlas.cuisine-italian.v1",
    });

    await packInstall("atlas.cuisine-italian.v1");
    expect(invokeMock).toHaveBeenLastCalledWith("pack_install", {
      packId: "atlas.cuisine-italian.v1",
    });

    await packRemove("atlas.cuisine-italian.v1");
    expect(invokeMock).toHaveBeenLastCalledWith("pack_remove", {
      packId: "atlas.cuisine-italian.v1",
    });

    await packSetCuisine("italian", true);
    expect(invokeMock).toHaveBeenLastCalledWith("pack_set_cuisine", {
      cuisine: "italian",
      enabled: true,
    });
  });

  it("never forwards a route, a URL or a credential to the backend", async () => {
    invokeMock.mockResolvedValue(null);

    await coreHealth();
    await packStatus();
    await packCuisines();
    await startupVerification();

    for (const call of invokeMock.mock.calls) {
      expect(call).toHaveLength(1);
      expect(typeof call[0]).toBe("string");
    }
  });
});

describe("isDesktopErrorPayload", () => {
  it("recognises the backend error shape", () => {
    expect(isDesktopErrorPayload({ code: "DESKTOP_MISSING_CREDENTIAL", message: "no" })).toBe(
      true,
    );
  });

  it("rejects anything else", () => {
    expect(isDesktopErrorPayload(null)).toBe(false);
    expect(isDesktopErrorPayload("boom")).toBe(false);
    expect(isDesktopErrorPayload({ code: 1, message: "no" })).toBe(false);
    expect(isDesktopErrorPayload({ code: "X" })).toBe(false);
  });
});

describe("readIpcErrorCode", () => {
  it("returns the code of a backend error payload", () => {
    expect(readIpcErrorCode({ code: "DESKTOP_MISSING_CREDENTIAL", message: "no" })).toBe(
      "DESKTOP_MISSING_CREDENTIAL",
    );
  });

  it("returns null for anything else", () => {
    expect(readIpcErrorCode("boom")).toBeNull();
    expect(readIpcErrorCode(undefined)).toBeNull();
    expect(readIpcErrorCode({ secret: "value" })).toBeNull();
  });
});

describe("readIpcError", () => {
  it("uses the message of a backend error payload", () => {
    expect(
      readIpcError({ code: "DESKTOP_MISSING_CREDENTIAL", message: "no credential" }),
    ).toBe("no credential");
  });

  it("uses a plain string rejection", () => {
    expect(readIpcError("transport failure")).toBe("transport failure");
  });

  it("falls back to a safe message for an unknown rejection", () => {
    expect(readIpcError(undefined)).toBe("the desktop backend could not complete the request");
    expect(readIpcError({ secret: "value" })).toBe(
      "the desktop backend could not complete the request",
    );
  });
});
