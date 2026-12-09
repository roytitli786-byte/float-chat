import { cleanup, render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api/errors";
import ApiErrorNotice from "./ApiErrorNotice";

afterEach(cleanup);

describe("API error notice", () => {
  it("shows a friendly message, keeps raw detail collapsed, and retries on request", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    const error = new ApiError({
      kind: "http",
      status: 422,
      message: "The backend could not run that query.",
      detail: "body > max_rows: Must be at most 2000",
      rawDetail: [{ loc: ["body", "max_rows"], msg: "Must be at most 2000" }],
    });
    render(<ApiErrorNotice error={error} onRetry={onRetry} />);

    expect(screen.getByRole("alert")).toHaveTextContent("The backend could not run that query.");
    const details = screen.getByText("Details").closest("details");
    expect(details).not.toHaveAttribute("open");
    await user.click(screen.getByText("Details"));
    expect(details).toHaveAttribute("open");
    expect(screen.getByText(/"loc"/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });
});
