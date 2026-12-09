export type ApiErrorKind = "http" | "network" | "timeout" | "aborted" | "invalid-response";

export interface ApiErrorOptions {
  kind: ApiErrorKind;
  message: string;
  status?: number;
  detail?: string;
  rawDetail?: unknown;
}

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;
  readonly detail?: string;
  readonly rawDetail?: unknown;

  constructor(options: ApiErrorOptions) {
    super(options.message);
    this.name = "ApiError";
    this.kind = options.kind;
    this.status = options.status;
    this.detail = options.detail;
    this.rawDetail = options.rawDetail;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringifyDetail(value: unknown): string | undefined {
  if (typeof value === "string") {
    return value.trim() || undefined;
  }

  if (Array.isArray(value)) {
    const messages = value.flatMap((item) => {
      if (!isRecord(item) || typeof item.msg !== "string") {
        return [];
      }

      const location = Array.isArray(item.loc)
        ? item.loc.filter((part) => typeof part === "string" || typeof part === "number").join(" > ")
        : "";
      return [location ? `${location}: ${item.msg}` : item.msg];
    });
    return messages.length > 0 ? messages.join("; ") : JSON.stringify(value);
  }

  if (value === undefined || value === null) {
    return undefined;
  }

  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function friendlyHttpMessage(status: number): string {
  if (status === 400) {
    return "The request was rejected. Check the question and try again.";
  }
  if (status === 422) {
    return "The backend could not run that query.";
  }
  if (status >= 500) {
    return "The backend encountered an error.";
  }
  return "The request could not be completed.";
}

export async function parseErrorResponse(response: Response): Promise<ApiError> {
  const text = await response.text();
  let body: unknown = text;

  if (text.trim()) {
    try {
      body = JSON.parse(text) as unknown;
    } catch {
      body = text;
    }
  }

  const rawDetail = isRecord(body) && "detail" in body ? body.detail : body;
  const detail = stringifyDetail(rawDetail);

  return new ApiError({
    kind: "http",
    status: response.status,
    message: friendlyHttpMessage(response.status),
    detail: (detail ?? response.statusText) || "The server returned an error.",
    rawDetail,
  });
}
