import type { ApiError } from "../lib/api/errors";

interface ApiErrorNoticeProps {
  error: ApiError;
  onRetry?: () => void;
  retryLabel?: string;
}

function getRawDetail(error: ApiError): string {
  if (typeof error.rawDetail === "string") return error.rawDetail;
  if (error.rawDetail !== undefined) return JSON.stringify(error.rawDetail, null, 2) ?? String(error.rawDetail);
  return error.detail ?? error.message;
}

export default function ApiErrorNotice({
  error,
  onRetry,
  retryLabel = "Retry",
}: ApiErrorNoticeProps) {
  return (
    <div className="request-error" role="alert">
      <div className="request-error-copy">
        <strong>{error.message}</strong>
        {error.kind === "network" && <span>Check your connection or the API address.</span>}
        {error.kind === "timeout" && <span>The request timed out before it completed.</span>}
        {error.kind === "aborted" && <span>The request was cancelled.</span>}
      </div>
      <div className="request-error-actions">
        {onRetry && (
          <button type="button" className="text-button" onClick={onRetry}>
            {retryLabel}
          </button>
        )}
        <details>
          <summary>Details</summary>
          <pre>{getRawDetail(error)}</pre>
        </details>
      </div>
    </div>
  );
}
