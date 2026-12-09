export type ChatRole = "user" | "assistant";

export interface ChatHistoryMessage {
  role: ChatRole;
  content: string;
}

export interface ChatRequest {
  message: string;
  history: ChatHistoryMessage[];
  max_rows?: number;
}

export type ArgoValue = string | number | null;
export type ArgoRow = Record<string, ArgoValue>;
export type ChartType = "depth_profile" | "time_series" | "ts_diagram" | "map_only" | "auto";

export interface ChatIntent {
  basin: string | null;
  variables: string[];
  chart_type: ChartType;
  strict_qc: boolean;
  wmo_ids: number[];
}

export interface MapMarker {
  profile_id: string;
  wmo_id: number | null;
  cycle_number: number | null;
  timestamp: string | null;
  lat: number;
  lon: number;
  surface_temp_c: number | null;
  surface_psal_psu: number | null;
}

export interface MapData {
  center: [number, number];
  zoom: number;
  markers: MapMarker[];
  trajectories: {
    wmo_id: number;
    coordinates: [number, number][];
  }[];
}

export interface ChartData {
  chart_type: string;
  title: string;
  data: Record<string, unknown>[];
  layout: Record<string, unknown>;
}

export interface ChatResponse {
  answer: string;
  sql: string;
  columns: string[];
  rows: ArgoRow[];
  intent: ChatIntent;
  meta: {
    row_count: number;
    strict_qc: boolean;
    latest_argo_profile_timestamp: string | null;
  };
  map_data?: MapData;
  chart_data?: ChartData | null;
}

export interface HealthResponse {
  status: string;
  latest_argo_profile_timestamp: string | null;
  scheduler: SyncStatus;
}

export type SyncRunStatus = "idle" | "running" | "success" | "error";

export interface SyncStatus {
  is_running: boolean;
  interval_seconds: number;
  last_status: SyncRunStatus;
  last_run_started_at: string | null;
  last_run_completed_at: string | null;
  last_stats: {
    profiles_upserted: number;
    measurements_upserted: number;
  } | null;
  last_error: string | null;
  argo_src: string;
}

export interface SyncRequest {
  lon_min?: number;
  lon_max?: number;
  lat_min?: number;
  lat_max?: number;
  strict_qc?: boolean;
}

export interface SyncResponse {
  status: "synced";
  profiles_upserted: number;
  measurements_upserted: number;
  latest_argo_profile_timestamp: string | null;
}

export interface ApiRequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
}

export type MockScenario =
  | "success"
  | "network-error"
  | "timeout"
  | "chat-400"
  | "chat-422"
  | "chat-validation-422"
  | "chat-500"
  | "sync-500";
