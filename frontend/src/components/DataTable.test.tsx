import { cleanup, render, screen, within } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import DataTable from "./DataTable";

afterEach(cleanup);

describe("observation table", () => {
  it("sorts dynamic columns and paginates large result sets", async () => {
    const user = userEvent.setup();
    const rows = Array.from({ length: 31 }, (_, index) => ({
      profile_id: `profile-${index}`,
      custom_measure: 30 - index,
    }));
    render(<DataTable rows={rows} columns={["profile_id", "custom_measure"]} />);

    expect(screen.getAllByRole("row")).toHaveLength(26);
    const sortButton = screen.getByRole("button", { name: "custom measure" });
    await user.click(sortButton);
    expect(sortButton.closest("th")).toHaveAttribute("aria-sort", "ascending");
    const body = screen.getByRole("table").querySelector("tbody");
    if (!body) throw new Error("Observation table has no body.");
    expect(within(body.rows[0]).getByText("profile-30")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(7);
  });
});
