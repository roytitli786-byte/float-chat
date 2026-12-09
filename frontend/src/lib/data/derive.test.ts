import { describe, expect, it } from "vitest";
import { deriveChartData, deriveMapData } from "./derive";
import type { ArgoRow, ChatResponse, ChartType } from "../api/types";

function response(
  rows: ArgoRow[],
  chart_type: ChartType = "auto",
  variables: string[] = [],
): ChatResponse {
  return {
    answer: "demo",
    sql: "SELECT demo",
    columns: Object.keys(rows[0] ?? {}),
    rows,
    intent: { basin: null, variables, chart_type, strict_qc: true, wmo_ids: [] },
    meta: {
      row_count: rows.length,
      strict_qc: true,
      latest_argo_profile_timestamp: null,
    },
  };
}

describe("response data mapping", () => {
  it("deduplicates row coordinates into profile markers and orders float trajectories", () => {
    const result = response([
      {
        profile_id: "profile-later",
        wmo_id: "2902201",
        cycle_number: 2,
        profile_timestamp: "2026-02-02T00:00:00Z",
        latitude: "12.5",
        longitude: "70.5",
        depth_m: 0,
      },
      {
        profile_id: "profile-earlier",
        wmo_id: 2902201,
        cycle_number: 1,
        profile_timestamp: "2026-01-02T00:00:00Z",
        latitude: 11,
        longitude: 69,
        depth_m: 0,
      },
      {
        profile_id: "profile-earlier",
        wmo_id: 2902201,
        cycle_number: 1,
        profile_timestamp: "2026-01-02T00:00:00Z",
        latitude: 11,
        longitude: 69,
        depth_m: 50,
      },
    ]);

    const map = deriveMapData(result);
    expect(map?.markers).toHaveLength(2);
    expect(map?.trajectories).toEqual([{
      wmo_id: 2902201,
      coordinates: [[11, 69], [12.5, 70.5]],
    }]);
  });

  it("builds a reversed depth profile and caps profiles at twelve traces", () => {
    const rows = Array.from({ length: 14 }, (_, profile) => [
      { profile_id: `profile-${profile}`, depth_m: 0, temp_c: 20 + profile },
      { profile_id: `profile-${profile}`, depth_m: 100, temp_c: 10 + profile },
    ]).flat();
    const chart = deriveChartData(response(rows, "depth_profile", ["temp_c"]));

    expect(chart?.chart_type).toBe("depth_profile");
    expect(chart?.data).toHaveLength(12);
    expect(chart?.layout.yaxis).toMatchObject({ autorange: "reversed" });
  });

  it("reduces time series to the shallowest level per profile", () => {
    const chart = deriveChartData(response([
      { profile_id: "p1", profile_timestamp: "2026-01-01T00:00:00Z", depth_m: 50, temp_c: 10 },
      { profile_id: "p1", profile_timestamp: "2026-01-01T00:00:00Z", depth_m: 0, temp_c: 20 },
      { profile_id: "p2", profile_timestamp: "2026-02-01T00:00:00Z", depth_m: 0, temp_c: 22 },
    ], "time_series", ["temp_c"]));

    expect(chart?.chart_type).toBe("time_series");
    expect(chart?.data[0]).toMatchObject({ y: [20, 22] });
  });

  it("normalizes API chart axis and colorbar titles for Plotly", () => {
    const result = response([{ temp_c: 20, psal_psu: 35, depth_m: 5 }], "auto");
    result.chart_data = {
      chart_type: "ts_diagram",
      title: "T-S",
      data: [{
        type: "scatter",
        mode: "markers",
        x: [35],
        y: [20],
        marker: { colorbar: { title: "Depth (m)" } },
      }],
      layout: { xaxis: { title: "Salinity" }, yaxis: { title: "Temperature" } },
    };

    const chart = deriveChartData(result);
    expect(chart?.layout.xaxis).toMatchObject({ title: { text: "Salinity" } });
    expect(chart?.layout.yaxis).toMatchObject({ title: { text: "Temperature" } });
    expect(chart?.data[0]).toMatchObject({
      marker: { colorbar: { title: { text: "Depth (m)" } } },
    });
  });

  it("hides views when their required columns are absent", () => {
    const result = response([{ wmo_id: 2902201, temp_c: 20 }], "map_only");

    expect(deriveMapData(result)).toBeNull();
    expect(deriveChartData(result)).toBeNull();
  });
});
