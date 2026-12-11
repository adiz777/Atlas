import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { ContentPackResponse } from "@atlas/api-contracts";

import { PackGrid } from "./PackGrid";

/** A pack in the catalogue. */
const PACK: ContentPackResponse = {
  pack_id: "atlas.cuisine-italian.v1",
  name: "Italian cuisine",
  version: "1.0.0",
  description: "Recipes and ingredients for Italian cooking.",
  license: "CC-BY-4.0",
  license_category: "copyleft",
  attribution_required: true,
  size_estimate: 12_582_912,
  state: "discovered",
  cuisines: ["italian", "mediterranean"],
};

describe("PackGrid", () => {
  it("shows the name, the version, the size and the licence of every pack", () => {
    render(<PackGrid packs={[PACK]} />);

    const card = screen.getByRole("article", { name: "Italian cuisine" });
    expect(within(card).getByText("1.0.0")).toBeInTheDocument();
    expect(within(card).getByText("12.0 MB")).toBeInTheDocument();
    expect(within(card).getByText("CC-BY-4.0")).toBeInTheDocument();
    expect(within(card).getByText("Attribution required")).toBeInTheDocument();
    expect(within(card).getByText("discovered")).toBeInTheDocument();
    expect(within(card).getByText("italian")).toBeInTheDocument();
    expect(within(card).getByText("mediterranean")).toBeInTheDocument();
  });

  it("marks a pack whose licence is unknown", () => {
    render(<PackGrid packs={[{ pack_id: "atlas.unknown.v1", name: "Unknown" }]} />);

    expect(screen.getByText("Licence unknown")).toBeInTheDocument();
  });

  it("opens the pack when its name is pressed", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(<PackGrid packs={[PACK]} onSelect={onSelect} />);

    await user.click(screen.getByRole("button", { name: "Italian cuisine" }));

    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenCalledWith("atlas.cuisine-italian.v1");
  });

  it("marks the pack that is open", () => {
    render(
      <PackGrid
        packs={[PACK]}
        selectedId="atlas.cuisine-italian.v1"
        onSelect={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Italian cuisine" })).toHaveAttribute(
      "aria-current",
      "true",
    );
  });
});
