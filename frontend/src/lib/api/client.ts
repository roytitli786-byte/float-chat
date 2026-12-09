import { ApiError, parseErrorResponse } from "./errors";
import { createMockFetch } from "./mocks";
import type {
  ApiRequestOptions,
  ChatRequest,
  ChatResponse,
  HealthResponse,
  MockScenario,
  SyncRequest,
  SyncResponse,
  SyncStatus,
} from "./types";

const DEFAULT_API_BASE_URL = "http://localhost:8000";
const DEFAULT_CHAT_TIMEOUT_MS = 60_000;
const DEFAULT_SHORT_TIMEOUT_MS = 15_000;
const DEFAULT_SYNC_TIMEOUT_MS = 10 * 60_000;

export interface ApiClientConfig {
  baseUrl?: string;
  useMocks?: boolean;
  mockScenario?: MockScenario;
  fetcher?: typeof fetch;
}

export interface ApiClient {
  sendChat(request: ChatRequest, options?: ApiRequestOptions): Promise<ChatResponse>;
  getHealth(options?: ApiRequestOptions): Promise<HealthResponse>;
  getSyncStatus(options?: ApiRequestOptions): Promise<SyncStatus>;
  syncNow(request?: SyncRequest, options?: ApiRequestOptions): Promise<SyncResponse>;
}

function defaultConfig(): Required<Omit<ApiClientConfig, "fetcher">> {
  return {
    baseUrl: import.meta.env.VITE_API_BASE_URL?.trim() || DEFAULT_API_BASE_URL,
    useMocks: import.meta.env.VITE_USE_MOCKS?.toLowerCase() === "true",
    mockScenario: "success",
  };
}

function getFriendlyDetail(error: unknown): string {
  return error instanceof Error ? error.message : "The request could not be completed.";
}

async function withRequestControl<T>(
  options: ApiRequestOptions,
  operation: (signal: AbortSignal) => Promise<T>,
): Promise<T> {
  if (options.signal?.aborted) {
    throw new ApiError({ kind: "aborted", message: "The request was cancelled." });
  }

  const controller = new AbortController();
  let timedOut = false;
  const forwardAbort = () => controller.abort();
  options.signal?.addEventListener("abort", forwardAbort, { once: true });
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, options.timeoutMs ?? DEFAULT_CHAT_TIMEOUT_MS);

  try {
    return await operation(controller.signal);
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    if (timedOut) {
      throw new ApiError({
        kind: "timeout",
        message: "The request took too long. Please try again.",
        detail: getFriendlyDetail(error),
      });
    }
    if (options.signal?.aborted || controller.signal.aborted) {
      throw new ApiError({ kind: "aborted", message: "The request was cancelled." });
    }
    throw new ApiError({
      kind: "network",
      message: "Unable to reach the FloatChat backend.",
      detail: getFriendlyDetail(error),
    });
  } finally {
    clearTimeout(timeout);
    options.signal?.removeEventListener("abort", forwardAbort);
  }
}

async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  const text = await response.text();
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new ApiError({
      kind: "invalid-response",
      message: "The backend returned a response the app could not read.",
      detail: text || "The response body was empty or invalid JSON.",
    });
  }
}

function buildUrl(baseUrl: string, path: string): string {
  const normalizedBaseUrl = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  return new URL(path, normalizedBaseUrl).toString();
}

function validateChatRequest(request: ChatRequest): void {
  if (!request.message.trim()) {
    throw new Error("Enter a question before sending it.");
  }
  if (
    request.max_rows !== undefined &&
    (!Number.isInteger(request.max_rows) || request.max_rows < 1 || request.max_rows > 2000)
  ) {
    throw new Error("Maximum rows must be an integer between 1 and 2000.");
  }
}

export function createApiClient(config: ApiClientConfig = {}): ApiClient {
  const defaults = defaultConfig();
  const baseUrl = config.baseUrl ?? defaults.baseUrl;
  const useMocks = config.useMocks ?? defaults.useMocks;
  const mockScenario = config.mockScenario ?? defaults.mockScenario;
  const transport: typeof fetch = useMocks
    ? createMockFetch(mockScenario)
    : config.fetcher ?? fetch;

  async function getJson<T>(
    path: string,
    options: ApiRequestOptions,
    init?: RequestInit,
  ): Promise<T> {
    return withRequestControl(options, async (signal) => {
      const headers = new Headers(init?.headers);
      if (!headers.has("Accept")) {
        headers.set("Accept", "application/json");
      }
      const response = await transport(buildUrl(baseUrl, path), {
        ...init,
        signal,
        headers,
      });
      return readJson<T>(response);
    });
  }

  return {
    sendChat(request, options = {}) {
      validateChatRequest(request);
      const body: ChatRequest = {
        ...request,
        history: request.history.slice(-6),
      };
      return getJson<ChatResponse>(
        "api/chat",
        { timeoutMs: DEFAULT_CHAT_TIMEOUT_MS, ...options },
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
      );
    },
    getHealth(options = {}) {
      return getJson<HealthResponse>(
        "health",
        { timeoutMs: DEFAULT_SHORT_TIMEOUT_MS, ...options },
      );
    },
    getSyncStatus(options = {}) {
      return getJson<SyncStatus>(
        "api/sync/status",
        { timeoutMs: DEFAULT_SHORT_TIMEOUT_MS, ...options },
      );
    },
    syncNow(request = {}, options = {}) {
      return getJson<SyncResponse>(
        "api/sync",
        { timeoutMs: DEFAULT_SYNC_TIMEOUT_MS, ...options },
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(request),
        },
      );
    },
  };
}

export const api = createApiClient();
