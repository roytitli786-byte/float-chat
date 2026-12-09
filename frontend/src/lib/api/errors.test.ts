import { describe, expect, it } from "vitest";
import { ApiError, parseErrorResponse } from "./errors";

describe("API error parsing", () => {
  it("preserves string details and maps common HTTP statuses", async () => {
    const error = await parseErrorResponse(new Response(JSON.stringify({
      detail: "SQL validation failed",
    }), { status: 400 }));

    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toMatch(/request was rejected/i);
    expect(error.detail).toBe("SQL validation failed");
    expect(error.rawDetail).toBe("SQL validation failed");
  });

  it("formats FastAPI validation arrays while keeping their raw payload", async () => {
    const rawDetail = [
      { loc: ["body", "message"], msg: "Field required", type: "missing" },
      { loc: ["body", "max_rows"], msg: "Must be at most 2000", type: "less_than_equal" },
    ];
    const error = await parseErrorResponse(new Response(JSON.stringify({ detail: rawDetail }), {
      status: 422,
    }));

    expect(error.detail).toContain("body > message: Field required");
    expect(error.detail).toContain("body > max_rows: Must be at most 2000");
    expect(error.rawDetail).toEqual(rawDetail);
  });

  it("handles non-JSON and empty error bodies", async () => {
    const plainError = await parseErrorResponse(new Response("upstream unavailable", {
      status: 500,
    }));
    const emptyError = await parseErrorResponse(new Response("", {
      status: 503,
      statusText: "Service Unavailable",
    }));

    expect(plainError.detail).toBe("upstream unavailable");
    expect(emptyError.detail).toBe("Service Unavailable");
  });
});
