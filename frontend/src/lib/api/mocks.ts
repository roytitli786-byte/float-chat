import type {
  ArgoRow,
  ChatHistoryMessage,
  ChatIntent,
  ChatRequest,
  ChatResponse,
  HealthResponse,
  MockScenario,
  SyncResponse,
  SyncStatus,
} from "./types";

const latestProfileTimestamp = "2026-12-06T06:42:00+00:00";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body) ?? "null", {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isChatHistoryMessage(value: unknown): value is ChatHistoryMessage {
  return isRecord(value) &&
    (value.role === "user" || value.role === "assistant") &&
    typeof value.content === "string";
}

function readChatRequest(body: BodyInit | null | undefined): ChatRequest {
  if (typeof body !== "string") {
    return { message: "", history: [] };
  }

  try {
    const parsed: unknown = JSON.parse(body);
    if (isRecord(parsed)) {
      const historyValue: unknown = parsed.history;
      return {
        message: typeof parsed.message === "string" ? parsed.message : "",
        history: Array.isArray(historyValue) ? historyValue.filter(isChatHistoryMessage) : [],
        max_rows: typeof parsed.max_rows === "number" ? parsed.max_rows : undefined,
      };
    }
  } catch {
    return { message: "", history: [] };
  }

  return { message: "", history: [] };
}

function detectIntent(message: string): ChatIntent {
  const lower = message.toLowerCase();
  const basin = ["Arabian Sea", "Bay of Bengal", "Indian Ocean"].find((name) =>
    lower.includes(name.toLowerCase()),
  ) ?? null;
  const variables: string[] = [];

  if (/\b(temp|temperature|therm|heatwave)\w*/.test(lower)) {
    variables.push("temp_c");
  }
  if (/\b(salin|psal|psu)\w*/.test(lower)) {
    variables.push("psal_psu");
  }
  if (/\b(oxygen|doxy|hypoxia)\w*/.test(lower)) {
    variables.push("doxy");
  }
  if (/\b(depth|pressure|dbar)\w*/.test(lower)) {
    variables.push("depth_m");
  }

  let chart_type: ChatIntent["chart_type"] = "auto";
  if (lower.includes("t-s") || lower.includes("ts diagram")) {
    chart_type = "ts_diagram";
  } else if (lower.includes("trend") || lower.includes("over time") || lower.includes("time series")) {
    chart_type = "time_series";
  } else if (lower.includes("profile") || lower.includes("depth") || lower.includes("vertical")) {
    chart_type = "depth_profile";
  } else if (lower.includes("map") || lower.includes("where") || lower.includes("trajectory") || lower.includes("floats")) {
    chart_type = "map_only";
  }

  const wmo_ids = Array.from(lower.matchAll(/\b(?:wmo|float)\s*#?\s*(\d{5,8})\b/g), (match) =>
    Number(match[1]),
  );

  return {
    basin,
    variables,
    chart_type,
    strict_qc: !/\b(unfiltered|raw qc|all qc|include bad)\b/.test(lower),
    wmo_ids,
  };
}

function makeRows(intent: ChatIntent): ArgoRow[] {
  const requestedWmo = intent.wmo_ids[0] ?? 2902201;
  const baseCoordinates = intent.basin === "Bay of Bengal"
    ? { lat: 16.5, lon: 88.1 }
    : intent.basin === "Indian Ocean"
      ? { lat: 2.5, lon: 76.2 }
      : { lat: 15.1, lon: 68.2 };
  const profiles = [
    { cycle: 41, timestamp: "2026-11-18T05:23:00+00:00", offset: 0 },
    { cycle: 42, timestamp: "2026-11-27T06:08:00+00:00", offset: 0.8 },
    { cycle: 43, timestamp: latestProfileTimestamp, offset: 1.5 },
  ];
  const levels = [
    { depth: 0, temp: 28.1, salinity: 35.2 },
    { depth: 20, temp: 27.4, salinity: 35.1 },
    { depth: 50, temp: 24.9, salinity: 35.0 },
    { depth: 100, temp: 19.2, salinity: 34.8 },
    { depth: 200, temp: 14.1, salinity: 34.7 },
  ];

  return profiles.flatMap((profile) =>
    levels.map((level, index) => ({
      profile_id: `${requestedWmo}_${profile.cycle}`,
      wmo_id: requestedWmo,
      cycle_number: profile.cycle,
      profile_timestamp: profile.timestamp,
      latitude: baseCoordinates.lat + profile.offset * 0.12,
      longitude: baseCoordinates.lon + profile.offset * 0.35,
      data_mode: "D",
      level_idx: index,
      pressure_dbar: level.depth,
      depth_m: level.depth,
      temp_c: Number((level.temp - profile.offset * 0.15).toFixed(2)),
      temp_qc: 1,
      psal_psu: Number((level.salinity + profile.offset * 0.02).toFixed(2)),
      psal_qc: 1,
      doxy: Number((230 - level.depth * 0.18 + profile.offset).toFixed(1)),
      doxy_qc: 1,
      cons_temp_c: Number((level.temp - profile.offset * 0.15 - 0.1).toFixed(2)),
      abs_sal_gkg: Number((level.salinity + 0.6).toFixed(2)),
      sigma0_kgm3: Number((24.1 + level.depth * 0.012).toFixed(2)),
    })),
  );
}

function mockChatResponse(request: ChatRequest): ChatResponse {
  const intent = detectIntent(request.message);
  const rows = makeRows(intent).slice(0, request.max_rows ?? 500);
  const columns = Object.keys(rows[0] ?? {});
  const region = intent.basin ? ` in the ${intent.basin}` : "";
  const floatIds = new Set(rows.map((row) => row.wmo_id).filter((id) => id !== null));
  const profileIds = new Set(rows.map((row) => row.profile_id));

  return {
    answer: `Found ${rows.length} ARGO observations across ${profileIds.size} profiles from ${floatIds.size} float${floatIds.size === 1 ? "" : "s"}${region} using ${intent.strict_qc ? "verified QC flags (1, 2)" : "all QC flags"}.`,
    sql: `SELECT p.profile_id, p.wmo_id, p.cycle_number, p.profile_timestamp, p.latitude, p.longitude, p.data_mode, m.level_idx, m.pressure_dbar, m.depth_m, m.temp_c, m.temp_qc, m.psal_psu, m.psal_qc, m.doxy, m.doxy_qc, m.cons_temp_c, m.abs_sal_gkg, m.sigma0_kgm3\nFROM argo_profiles AS p\nJOIN argo_measurements AS m ON m.profile_id = p.profile_id\nWHERE p.wmo_id = ${intent.wmo_ids[0] ?? 2902201}\nORDER BY p.profile_timestamp DESC, m.depth_m ASC\nLIMIT ${request.max_rows ?? 500};`,
    columns,
    rows,
    intent,
    meta: {
      row_count: rows.length,
      strict_qc: intent.strict_qc,
      latest_argo_profile_timestamp: latestProfileTimestamp,
    },
  };
}

function initialSyncStatus(): SyncStatus {
  return {
    is_running: true,
    interval_seconds: 900,
    last_status: "success",
    last_run_started_at: "2026-12-08T22:00:00+00:00",
    last_run_completed_at: "2026-12-08T22:00:18+00:00",
    last_stats: { profiles_upserted: 24, measurements_upserted: 816 },
    last_error: null,
    argo_src: "erddap",
  };
}

function mockHttpFailure(scenario: MockScenario): Response | null {
  if (scenario === "chat-400") {
    return jsonResponse({ detail: "The generated SQL did not pass safety validation." }, 400);
  }
  if (scenario === "chat-422") {
    return jsonResponse({ detail: "The SQL could not be executed against the demo dataset." }, 422);
  }
  if (scenario === "chat-validation-422") {
    return jsonResponse({
      detail: [
        { loc: ["body", "message"], msg: "Field required", type: "missing" },
        { loc: ["body", "max_rows"], msg: "Input should be less than or equal to 2000", type: "less_than_equal" },
      ],
    }, 422);
  }
  if (scenario === "chat-500") {
    return jsonResponse({ detail: "The demo backend encountered an unexpected error." }, 500);
  }
  if (scenario === "sync-500") {
    return jsonResponse({ detail: "The demo ARGO source is temporarily unavailable." }, 500);
  }
  return null;
}

function waitForMockLatency(durationMs: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException("The request was cancelled.", "AbortError"));
      return;
    }

    let timer: ReturnType<typeof setTimeout> | null = null;
    const handleAbort = () => {
      if (timer !== null) {
        clearTimeout(timer);
      }
      signal?.removeEventListener("abort", handleAbort);
      reject(new DOMException("The request was cancelled.", "AbortError"));
    };
    timer = setTimeout(() => {
      signal?.removeEventListener("abort", handleAbort);
      resolve();
    }, durationMs);
    signal?.addEventListener("abort", handleAbort, { once: true });
  });
}

export function createMockFetch(scenario: MockScenario = "success"): typeof fetch {
  let syncStatus = initialSyncStatus();

  return async (input, init) => {
    if (scenario === "network-error") {
      throw new TypeError("Simulated network failure.");
    }
    if (scenario === "timeout") {
      return await new Promise<Response>((_resolve, reject) => {
        const signal = init?.signal;
        if (signal?.aborted) {
          reject(new DOMException("The request was cancelled.", "AbortError"));
          return;
        }
        signal?.addEventListener(
          "abort",
          () => reject(new DOMException("The request was cancelled.", "AbortError")),
          { once: true },
        );
      });
    }

    const url = input instanceof Request ? input.url : String(input);
    const path = new URL(url, "http://localhost").pathname;

    if (path.endsWith("/api/sync") && init?.method === "POST") {
      syncStatus = {
        ...syncStatus,
        last_status: "running",
        last_run_started_at: new Date().toISOString(),
        last_error: null,
      };
    }
    await waitForMockLatency(path.endsWith("/api/sync") ? 650 : 80, init?.signal ?? undefined);

    if (path.endsWith("/api/chat")) {
      const failure = mockHttpFailure(scenario);
      if (failure) {
        return failure;
      }
      const chatRequest = readChatRequest(init?.body);
      return jsonResponse(mockChatResponse(chatRequest));
    }

    if (path.endsWith("/health")) {
      const health: HealthResponse = {
        status: "ok",
        latest_argo_profile_timestamp: latestProfileTimestamp,
        scheduler: syncStatus,
      };
      return jsonResponse(health);
    }

    if (path.endsWith("/api/sync/status")) {
      return jsonResponse(syncStatus);
    }

    if (path.endsWith("/api/sync") && init?.method === "POST") {
      if (scenario === "sync-500") {
        syncStatus = {
          ...syncStatus,
          last_status: "error",
          last_error: "The demo ARGO source is temporarily unavailable.",
        };
        return mockHttpFailure(scenario) ?? jsonResponse({ detail: "Sync failed." }, 500);
      }

      const now = new Date().toISOString();
      syncStatus = {
        ...syncStatus,
        last_status: "success",
        last_run_started_at: now,
        last_run_completed_at: now,
        last_stats: { profiles_upserted: 3, measurements_upserted: 15 },
        last_error: null,
      };
      const response: SyncResponse = {
        status: "synced",
        profiles_upserted: 3,
        measurements_upserted: 15,
        latest_argo_profile_timestamp: latestProfileTimestamp,
      };
      return jsonResponse(response);
    }

    return jsonResponse({ detail: "Mock endpoint not found." }, 404);
  };
}
