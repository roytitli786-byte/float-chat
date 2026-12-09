import { describe, expect, it } from "vitest";
import { ApiError } from "./errors";
import { createApiClient } from "./client";
import type { ChatResponse } from "./types";

const response: ChatResponse = {
  answer: "Found demo observations.",
  sql: "SELECT 1",
  columns: ["temp_c"],
  rows: [{ temp_c: 20 }],
  intent: {
    basin: null,
    variables: ["temp_c"],
    chart_type: "depth_profile",
    strict_qc: true,
    wmo_ids: [],
  },
  meta: {
    row_count: 1,
    strict_qc: true,
    latest_argo_profile_timestamp: null,
  },
};

describe("API client", () => {
  it("sends the current question separately and only the last six history messages", async () => {
    let capturedRequest: {
      url: string;
      method: string | undefined;
      contentType: string | null;
      body: BodyInit | null | undefined;
    } | undefined;
    const fetcher: typeof fetch = async (input, init) => {
      capturedRequest = {
        url: String(input),
        method: init?.method,
        contentType: new Headers(init?.headers).get("Content-Type"),
        body: init?.body,
      };
      return new Response(JSON.stringify(response), {
        headers: { "Content-Type": "application/json" },
      });
    };
    const client = createApiClient({
      baseUrl: "http://api.example.test/",
      useMocks: false,
      fetcher,
    });
    const history = Array.from({ length: 8 }, (_, index) => ({
      role: index % 2 === 0 ? "user" as const : "assistant" as const,
      content: `turn-${index}`,
    }));

    await client.sendChat({ message: "current question", history, max_rows: 25 });

    expect(capturedRequest).toBeDefined();
    if (!capturedRequest) throw new Error("The client did not call fetch.");
    expect(capturedRequest.url).toBe("http://api.example.test/api/chat");
    expect(capturedRequest.method).toBe("POST");
    expect(capturedRequest.contentType).toBe("application/json");
    expect(JSON.parse(String(capturedRequest.body))).toMatchObject({
      message: "current question",
      history: history.slice(-6),
      max_rows: 25,
    });
  });

  it("rejects empty questions and row limits outside the API contract", async () => {
    const client = createApiClient({ useMocks: true });

    expect(() => client.sendChat({ message: "  ", history: [] })).toThrow("Enter a question");
    expect(() => client.sendChat({ message: "hello", history: [], max_rows: 2001 })).toThrow(
      "between 1 and 2000",
    );
  });

  it("converts HTTP validation details to a structured API error", async () => {
    const fetcher: typeof fetch = async () => new Response(JSON.stringify({
      detail: [{ loc: ["body", "max_rows"], msg: "Input must be at most 2000", type: "less_than_equal" }],
    }), { status: 422, headers: { "Content-Type": "application/json" } });
    const client = createApiClient({ useMocks: false, fetcher });

    await expect(client.sendChat({ message: "hello", history: [] })).rejects.toMatchObject({
      name: "ApiError",
      kind: "http",
      status: 422,
      detail: "body > max_rows: Input must be at most 2000",
    });
  });

  it("distinguishes network errors and timeouts", async () => {
    const networkClient = createApiClient({
      useMocks: false,
      fetcher: async () => { throw new TypeError("offline"); },
    });
    await expect(networkClient.getHealth()).rejects.toMatchObject({
      name: "ApiError",
      kind: "network",
    });

    const hangingFetcher: typeof fetch = (_input, init) => new Promise((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), {
        once: true,
      });
    });
    const timeoutClient = createApiClient({ useMocks: false, fetcher: hangingFetcher });
    await expect(timeoutClient.getHealth({ timeoutMs: 5 })).rejects.toMatchObject({
      name: "ApiError",
      kind: "timeout",
    });
  });

  it("serves the mock health, status, chat, and sync endpoints", async () => {
    const client = createApiClient({ useMocks: true });

    await expect(client.getHealth()).resolves.toMatchObject({ status: "ok" });
    await expect(client.getSyncStatus()).resolves.toMatchObject({ last_status: "success" });
    await expect(client.sendChat({ message: "temperature profile", history: [] })).resolves.toMatchObject({
      meta: { row_count: 15 },
    });
    await expect(client.syncNow()).resolves.toMatchObject({ status: "synced" });
  });

  it("returns a useful validation error for mocked FastAPI 422 responses", async () => {
    const client = createApiClient({ useMocks: true, mockScenario: "chat-validation-422" });

    await expect(client.sendChat({ message: "demo", history: [] })).rejects.toBeInstanceOf(ApiError);
  });
});
