import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { StartupVerificationPanel } from "./StartupVerificationPanel";

describe("StartupVerificationPanel", () => {
  it("reports the number of verified and failed packs", () => {
    render(
      <StartupVerificationPanel
        verification={{
          checked_at: "2026-12-11T09:30:00Z",
          verified: 3,
          failed: 1,
          results: [
            {
              pack_id: "atlas.good.v1",
              status: "verified",
              checked_at: "2026-12-11T09:30:00Z",
              actual_hash: "sha256:abc",
              expected_hash: "sha256:abc",
              error: null,
            },
            {
              pack_id: "atlas.bad.v1",
              status: "failed",
              checked_at: "2026-12-11T09:30:00Z",
              actual_hash: null,
              expected_hash: "sha256:def",
              error: "the digest does not match",
            },
          ],
        }}
        error={null}
        loading={false}
        onRun={vi.fn()}
      />,
    );

    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("1")).toBeInTheDocument();
    expect(screen.getByText("atlas.good.v1")).toBeInTheDocument();
    expect(screen.getByText("the digest does not match")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run again" })).toBeEnabled();
  });

  it("shows the failure message when the sweep could not run", () => {
    render(
      <StartupVerificationPanel
        verification={null}
        error="no core engine credential is available"
        loading={false}
        onRun={vi.fn()}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      "no core engine credential is available",
    );
  });
});
