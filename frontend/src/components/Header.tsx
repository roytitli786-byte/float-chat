import type { ApiError } from "../lib/api/errors";
import type { SyncStatus } from "../lib/api/types";
import ApiErrorNotice from "./ApiErrorNotice";

interface HeaderProps {
  demoMode: boolean;
  online: boolean | null;
  latestObservation: string | null;
  syncStatus: SyncStatus | null;
  statusError: ApiError | null;
  syncError: ApiError | null;
  isSyncing: boolean;
  maxRows: number;
  onSync: () => void;
  onRetryStatus: () => void;
  onMaxRowsChange: (maxRows: number) => void;
}

function formatFreshness(value: string | null): string {
  if (!value) return "Freshness unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Freshness unavailable";
  return `Data through ${date.toLocaleDateString("en", {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  })} UTC`;
}

function getSyncLabel(status: SyncStatus | null, isSyncing: boolean): string {
  if (isSyncing || status?.last_status === "running") return "Sync in progress";
  const scheduler = status?.is_running ? "Scheduler on" : "Scheduler off";
  if (status?.last_status === "error") return `${scheduler} · Last sync failed`;
  if (status?.last_status === "success") return `${scheduler} · Sync complete`;
  return `${scheduler} · Waiting for first sync`;
}

export default function Header({
  demoMode,
  online,
  latestObservation,
  syncStatus,
  statusError,
  syncError,
  isSyncing,
  maxRows,
  onSync,
  onRetryStatus,
  onMaxRowsChange,
}: HeaderProps) {
  return (
    <>
      <header className="topbar">
        <a className="brand" href="#" aria-label="FloatChat home">
          <span className="brand-mark" aria-hidden="true">F</span>
          <span>Float<span className="brand-light">Chat</span></span>
        </a>
        <div className="header-status">
          {demoMode && <span className="demo-badge"><span aria-hidden="true" /> Demo data</span>}
          <span className={`connection-status ${online === true ? "connection-online" : online === false ? "connection-offline" : ""}`} role="status">
            <span aria-hidden="true" />
            {online === null ? "Checking backend" : online ? "Backend online" : "Backend offline"}
          </span>
          <span className="freshness-status">{formatFreshness(latestObservation)}</span>
          <span className="header-sync-status" aria-live="polite">
            {getSyncLabel(syncStatus, isSyncing)}
            {syncStatus?.last_status === "running" && <span className="loading-dots" aria-hidden="true"><i /><i /><i /></span>}
          </span>
          {syncStatus?.last_status === "error" && syncStatus.last_error && (
            <details className="sync-error-details">
              <summary>Sync error</summary>
              <span>{syncStatus.last_error}</span>
            </details>
          )}
          <details className="settings-menu">
            <summary aria-label="Settings">Settings</summary>
            <div className="settings-popover">
              <label htmlFor="max-rows">Maximum result rows</label>
              <select
                id="max-rows"
                value={maxRows}
                onChange={(event) => onMaxRowsChange(Number(event.target.value))}
              >
                {[100, 500, 1000, 2000].map((value) => <option value={value} key={value}>{value.toLocaleString()}</option>)}
              </select>
            </div>
          </details>
          <button type="button" className="sync-button" onClick={onSync} disabled={isSyncing}>
            <span aria-hidden="true">{isSyncing ? "…" : "↻"}</span>
            {isSyncing ? "Syncing…" : "Sync now"}
          </button>
        </div>
      </header>
      {statusError && <div className="header-error"><ApiErrorNotice error={statusError} onRetry={onRetryStatus} retryLabel="Retry status" /></div>}
      {syncError && <div className="header-error"><ApiErrorNotice error={syncError} onRetry={onSync} retryLabel="Retry sync" /></div>}
    </>
  );
}
