import { describe, expect, it } from "vitest";

import { formatBytes, formatDate } from "./format";

describe("formatBytes", () => {
  it("renders bytes without a decimal part", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(512)).toBe("512 B");
  });

  it("scales to the largest readable unit", () => {
    expect(formatBytes(1024)).toBe("1.0 KB");
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatBytes(1024 * 1024)).toBe("1.0 MB");
    expect(formatBytes(3 * 1024 * 1024 * 1024)).toBe("3.0 GB");
  });

  it("renders an em dash for a missing or nonsensical value", () => {
    expect(formatBytes(null)).toBe("—");
    expect(formatBytes(undefined)).toBe("—");
    expect(formatBytes(-1)).toBe("—");
    expect(formatBytes(Number.NaN)).toBe("—");
  });
});

describe("formatDate", () => {
  it("renders the UTC calendar date of an ISO timestamp", () => {
    expect(formatDate("2026-12-11T09:30:00Z")).toBe("2026-12-11");
  });

  it("renders an em dash for a missing value", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate(undefined)).toBe("—");
    expect(formatDate("   ")).toBe("—");
  });

  it("passes an unparsable value through unchanged", () => {
    expect(formatDate("not-a-date")).toBe("not-a-date");
  });
});
