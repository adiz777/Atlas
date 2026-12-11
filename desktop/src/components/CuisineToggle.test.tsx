import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { CuisineToggle } from "./CuisineToggle";

describe("CuisineToggle", () => {
  it("reports the enable state of the cuisine", () => {
    render(
      <CuisineToggle
        cuisine={{ cuisine: "italian", enabled: true, pack_count: 3 }}
        onChange={vi.fn()}
      />,
    );

    const toggle = screen.getByRole("switch", { name: /italian/i });
    expect(toggle).toBeChecked();
    expect(screen.getByText("3 packs")).toBeInTheDocument();
  });

  it("reports the new state when the user flips the switch", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(
      <CuisineToggle
        cuisine={{ cuisine: "italian", enabled: false, pack_count: 1 }}
        onChange={onChange}
      />,
    );

    const toggle = screen.getByRole("switch", { name: /italian/i });
    expect(toggle).not.toBeChecked();

    await user.click(toggle);

    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange).toHaveBeenCalledWith("italian", true);
  });

  it("refuses input while the change is being saved", () => {
    render(
      <CuisineToggle
        cuisine={{ cuisine: "italian", enabled: true, pack_count: 2 }}
        busy
        onChange={vi.fn()}
      />,
    );

    expect(screen.getByRole("switch", { name: /italian/i })).toBeDisabled();
  });
});
