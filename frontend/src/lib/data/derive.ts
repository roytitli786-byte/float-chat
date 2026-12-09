import type { Data, Layout } from "plotly.js";
import type {
  ArgoRow,
  ChartData,
  ChatResponse,
  MapData,
  MapMarker,
} from "../api/types";

export interface PlotlyChartData {
  chart_type: string;
  title: string;
  data: Data[];
  layout: Partial<Layout>;
}

const DEFAULT_VARIABLES = ["temp_c", "psal_psu", "doxy"];

const VARIABLE_LABELS: Record<string, string> = {
  temp_c: "Temperature (°C)",
  cons_temp_c: "Conservative temperature (°C)",
  psal_psu: "Practical Salinity (PSU)",
  abs_sal_gkg: "Absolute Salinity (g/kg)",
  doxy: "Dissolved Oxygen (µmol/kg)",
};

function numberValue(value: unknown): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string" && value.trim()) {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

function timestampValue(value: unknown): string | null {
  if (typeof value !== "string" || Number.isNaN(Date.parse(value))) return null;
  return value;
}

function rowMarker(row: ArgoRow): MapMarker | null {
  const lat = numberValue(row.latitude);
  const lon = numberValue(row.longitude);
  if (lat === null || lon === null || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
    return null;
  }
  const profileId = typeof row.profile_id === "string" && row.profile_id
    ? row.profile_id
    : `${String(row.wmo_id ?? "float")}_${lat}_${lon}_${String(row.profile_timestamp ?? "")}`;
  return {
    profile_id: profileId,
    wmo_id: numberValue(row.wmo_id),
    cycle_number: numberValue(row.cycle_number),
    timestamp: timestampValue(row.profile_timestamp),
    lat,
    lon,
    surface_temp_c: numberValue(row.temp_c),
    surface_psal_psu: numberValue(row.psal_psu),
  };
}

function mapDataFromRows(rows: ArgoRow[]): MapData | null {
  const markerByProfile = new Map<string, MapMarker>();
  for (const row of rows) {
    const marker = rowMarker(row);
    if (marker && !markerByProfile.has(marker.profile_id)) {
      markerByProfile.set(marker.profile_id, marker);
    }
  }

  const markers = [...markerByProfile.values()];
  if (!markers.length) return null;

  const byWmo = new Map<number, MapMarker[]>();
  for (const marker of markers) {
    if (marker.wmo_id === null) continue;
    byWmo.set(marker.wmo_id, [...(byWmo.get(marker.wmo_id) ?? []), marker]);
  }
  const trajectories = [...byWmo.entries()]
    .map(([wmo_id, points]) => ({
      wmo_id,
      coordinates: points
        .sort((left, right) => (left.timestamp ?? "").localeCompare(right.timestamp ?? ""))
        .map((point) => [point.lat, point.lon] as [number, number]),
    }))
    .filter((trajectory) => trajectory.coordinates.length > 1);

  return {
    center: [markers[0].lat, markers[0].lon],
    zoom: 4,
    markers,
    trajectories,
  };
}

function normalizeMapData(data: MapData): MapData | null {
  const markers = data.markers.flatMap((marker) => {
    const lat = numberValue(marker.lat);
    const lon = numberValue(marker.lon);
    if (lat === null || lon === null || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
      return [];
    }
    return [{
      ...marker,
      profile_id: String(marker.profile_id),
      wmo_id: numberValue(marker.wmo_id),
      cycle_number: numberValue(marker.cycle_number),
      timestamp: timestampValue(marker.timestamp),
      lat,
      lon,
      surface_temp_c: numberValue(marker.surface_temp_c),
      surface_psal_psu: numberValue(marker.surface_psal_psu),
    }];
  });
  if (!markers.length) return null;

  const trajectories = data.trajectories
    .map((trajectory) => ({
      wmo_id: trajectory.wmo_id,
      coordinates: trajectory.coordinates.filter(([lat, lon]) =>
        Number.isFinite(lat) &&
        Number.isFinite(lon) &&
        lat >= -90 &&
        lat <= 90 &&
        lon >= -180 &&
        lon <= 180,
      ),
    }))
    .filter((trajectory) => trajectory.coordinates.length > 1);
  const center: [number, number] = Array.isArray(data.center) &&
    Number.isFinite(data.center[0]) &&
    Number.isFinite(data.center[1])
    ? data.center
    : [markers[0].lat, markers[0].lon];

  return { center, zoom: Number.isFinite(data.zoom) ? data.zoom : 4, markers, trajectories };
}

function activeVariables(rows: ArgoRow[], requested: string[]): string[] {
  const requestedVariables = requested.filter((variable) =>
    variable !== "depth_m" &&
    variable !== "pressure_dbar" &&
    rows.some((row) => numberValue(row[variable]) !== null),
  );
  return requestedVariables.length
    ? requestedVariables
    : DEFAULT_VARIABLES.filter((variable) =>
      rows.some((row) => numberValue(row[variable]) !== null),
    );
}

function buildDepthProfile(rows: ArgoRow[], variables: string[]): PlotlyChartData | null {
  const depthKey = rows.some((row) => numberValue(row.depth_m) !== null)
    ? "depth_m"
    : "pressure_dbar";
  if (!rows.some((row) => numberValue(row[depthKey]) !== null)) return null;
  const variable = activeVariables(rows, variables)[0];
  if (!variable) return null;

  const grouped = new Map<string, ArgoRow[]>();
  for (const row of rows) {
    if (numberValue(row[depthKey]) === null || numberValue(row[variable]) === null) continue;
    const profileId = String(row.profile_id ?? row.wmo_id ?? "profile");
    grouped.set(profileId, [...(grouped.get(profileId) ?? []), row]);
  }
  const traces: Data[] = [...grouped.entries()].slice(0, 12).map(([profileId, points]) => {
    const sorted = points.sort((left, right) =>
      (numberValue(left[depthKey]) ?? 0) - (numberValue(right[depthKey]) ?? 0),
    );
    return {
      type: "scatter",
      mode: "lines+markers",
      name: profileId,
      x: sorted.map((point) => numberValue(point[variable]) ?? 0),
      y: sorted.map((point) => numberValue(point[depthKey]) ?? 0),
      marker: { size: 5 },
    };
  });
  const xTitle = VARIABLE_LABELS[variable] ?? variable;
  const yTitle = depthKey === "depth_m" ? "Depth (m)" : "Pressure (dbar)";
  const layout: Partial<Layout> = {
    title: { text: `${xTitle} vs. ${yTitle}` },
    xaxis: { title: { text: xTitle } },
    yaxis: { title: { text: yTitle }, autorange: "reversed" },
    hovermode: "closest",
    margin: { l: 65, r: 25, t: 45, b: 55 },
  };
  return { chart_type: "depth_profile", title: `${xTitle} vs. ${yTitle}`, data: traces, layout };
}

function buildTimeSeries(rows: ArgoRow[], variables: string[]): PlotlyChartData | null {
  const variable = activeVariables(rows, variables)[0];
  if (!variable || !rows.some((row) => timestampValue(row.profile_timestamp) !== null)) return null;

  const byProfile = new Map<string, ArgoRow>();
  const depthKey = rows.some((row) => numberValue(row.depth_m) !== null) ? "depth_m" : "pressure_dbar";
  for (const row of rows) {
    const timestamp = timestampValue(row.profile_timestamp);
    if (!timestamp || numberValue(row[variable]) === null) continue;
    const profileId = String(row.profile_id ?? `${row.wmo_id ?? "profile"}_${timestamp}`);
    const current = byProfile.get(profileId);
    if (!current || (numberValue(row[depthKey]) ?? 0) < (numberValue(current[depthKey]) ?? 0)) {
      byProfile.set(profileId, row);
    }
  }
  const points = [...byProfile.values()]
    .filter((row) => timestampValue(row.profile_timestamp) !== null)
    .sort((left, right) =>
      Date.parse(String(left.profile_timestamp)) - Date.parse(String(right.profile_timestamp)),
    );
  if (!points.length) return null;

  const label = VARIABLE_LABELS[variable] ?? variable;
  const data: Data[] = [{
    type: "scatter",
    mode: "lines+markers",
    name: label,
    x: points.map((point) => String(point.profile_timestamp)),
    y: points.map((point) => numberValue(point[variable]) ?? 0),
    text: points.map((point) => `WMO: ${String(point.wmo_id ?? "N/A")}`),
  }];
  const layout: Partial<Layout> = {
    title: { text: `${label} Over Time` },
    xaxis: { title: { text: "Timestamp (UTC)" } },
    yaxis: { title: { text: label } },
    hovermode: "x unified",
    margin: { l: 65, r: 25, t: 45, b: 55 },
  };
  return { chart_type: "time_series", title: `${label} Over Time`, data, layout };
}

function buildTsDiagram(rows: ArgoRow[]): PlotlyChartData | null {
  const points = rows.filter((row) =>
    numberValue(row.temp_c) !== null && numberValue(row.psal_psu) !== null,
  );
  if (!points.length) return null;

  const trace: Data = {
    type: "scatter",
    mode: "markers",
    name: "T-S Observations",
    x: points.map((point) => numberValue(point.psal_psu) ?? 0),
    y: points.map((point) => numberValue(point.temp_c) ?? 0),
    marker: {
      size: 7,
      color: points.map((point) => numberValue(point.depth_m ?? point.pressure_dbar) ?? 0),
      colorscale: "Viridis",
      reversescale: true,
      colorbar: { title: { text: "Depth (m)" } },
    },
    text: points.map((point) =>
      `Profile: ${String(point.profile_id ?? "N/A")}<br>Depth: ${String(point.depth_m ?? "N/A")} m`,
    ),
  };
  const title = "Temperature–Salinity (T–S) Diagram";
  const layout: Partial<Layout> = {
    title: { text: title },
    xaxis: { title: { text: "Practical Salinity (PSU)" } },
    yaxis: { title: { text: "Temperature (°C)" } },
    hovermode: "closest",
    margin: { l: 65, r: 25, t: 45, b: 55 },
  };
  return { chart_type: "ts_diagram", title, data: [trace], layout };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function normalizePlotlyTitles(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(normalizePlotlyTitles);
  if (!isRecord(value)) return value;

  return Object.fromEntries(
    Object.entries(value).map(([key, nestedValue]) => [
      key,
      key === "title" && typeof nestedValue === "string"
        ? { text: nestedValue }
        : normalizePlotlyTitles(nestedValue),
    ]),
  );
}

function isPlotlyScatter(value: unknown): value is Data {
  if (!isRecord(value) || value.type !== "scatter") return false;
  return (value.x === undefined || Array.isArray(value.x)) &&
    (value.y === undefined || Array.isArray(value.y)) &&
    (value.mode === undefined || typeof value.mode === "string");
}

function normalizeChartData(chartData: ChartData): PlotlyChartData | null {
  const normalized = normalizePlotlyTitles(chartData);
  if (!isRecord(normalized) || !Array.isArray(normalized.data) || !isRecord(normalized.layout)) {
    return null;
  }
  const data = normalized.data.filter(isPlotlyScatter);
  if (!data.length) return null;
  return {
    chart_type: chartData.chart_type,
    title: chartData.title,
    data,
    layout: normalized.layout as Partial<Layout>,
  };
}

function buildChartData(response: ChatResponse): PlotlyChartData | null {
  if (response.chart_data !== undefined) {
    return response.chart_data ? normalizeChartData(response.chart_data) : null;
  }
  if (!response.rows.length || response.intent.chart_type === "map_only") return null;

  const requestedVariables = response.intent.variables;
  switch (response.intent.chart_type) {
    case "ts_diagram":
      return buildTsDiagram(response.rows) ?? buildDepthProfile(response.rows, requestedVariables);
    case "time_series":
      return buildTimeSeries(response.rows, requestedVariables) ??
        buildDepthProfile(response.rows, requestedVariables);
    case "depth_profile":
      return buildDepthProfile(response.rows, requestedVariables);
    case "auto":
      return buildDepthProfile(response.rows, requestedVariables) ??
        buildTimeSeries(response.rows, requestedVariables) ??
        buildTsDiagram(response.rows);
  }
}

export function deriveMapData(response: ChatResponse): MapData | null {
  return response.map_data === undefined
    ? mapDataFromRows(response.rows)
    : normalizeMapData(response.map_data);
}

export function deriveChartData(response: ChatResponse): PlotlyChartData | null {
  return buildChartData(response);
}

export function deriveResultViews(response: ChatResponse): {
  mapData: MapData | null;
  chartData: PlotlyChartData | null;
} {
  return {
    mapData: deriveMapData(response),
    chartData: deriveChartData(response),
  };
}
