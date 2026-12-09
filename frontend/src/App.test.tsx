import { cleanup, render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { MapData } from "./lib/api/types";
import type { PlotlyChartData } from "./lib/data/derive";
import App from "./App";

vi.mock("./components/ChartView", () => ({
  default: ({ chartData }: { chartData: PlotlyChartData }) => (
    <figure role="img" aria-label={chartData.title}>{chartData.title}</figure>
  ),
}));

vi.mock("./components/MapView", () => ({
  default: ({ mapData }: { mapData: MapData }) => (
    <div role="img" aria-label={`Map showing ${mapData.markers.length} ARGO profile locations`} />
  ),
}));

afterEach(cleanup);

describe("FloatChat", () => {
  it("runs a demo query, shows context, and switches to the observation table", async () => {
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText("Backend online");
    expect(screen.getByText("Demo data")).toBeInTheDocument();
    await user.click(screen.getByRole("button", {
      name: "Temperature depth profile in the Bay of Bengal",
    }));

    expect(await screen.findByRole("heading", { name: "Ocean observations" })).toBeInTheDocument();
    expect(screen.getByText("Bay of Bengal")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Temperature.*Depth/ })).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Table" }));
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(16);
  });

  it("renders a mapped query and allows a demo sync", async () => {
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText("Backend online");
    await user.click(screen.getByRole("button", { name: "Show floats in the Arabian Sea" }));

    expect(await screen.findByRole("img", { name: "Map showing 3 ARGO profile locations" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Sync now" }));
    expect(await screen.findByText(/Scheduler on.*Sync complete/)).toBeInTheDocument();
  });

  it("supports cancelling a request and starting a new chat", async () => {
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText("Backend online");
    await user.click(screen.getByRole("button", { name: "T-S diagram for the Indian Ocean" }));
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await user.click(screen.getByRole("button", { name: "New chat" }));

    expect(screen.getByText(/Ask a question to explore ARGO float observations/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Your ocean results will appear here" })).toBeInTheDocument();
  });
});
