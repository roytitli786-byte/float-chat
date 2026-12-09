import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { ChatResponse } from "../lib/api/types";
import { deriveResultViews } from "../lib/data/derive";
import ChartView from "./ChartView";
import DataTable from "./DataTable";
import MapView from "./MapView";
import SqlView from "./SqlView";

type ResultTab = "map" | "chart" | "table" | "sql";

interface ResultsPanelProps {
  result: ChatResponse | null;
  maxRows: number;
}

function getDefaultTab(result: ChatResponse, mapAvailable: boolean, chartAvailable: boolean): ResultTab {
  if (result.intent.chart_type === "map_only" && mapAvailable) return "map";
  if (chartAvailable) return "chart";
  if (mapAvailable) return "map";
  return "table";
}

export default function ResultsPanel({ result, maxRows }: ResultsPanelProps) {
  if (!result) {
    return (
      <section className="results-column results-empty" aria-labelledby="results-title">
        <div className="empty-workspace">
          <span className="empty-mark" aria-hidden="true">⌖</span>
          <h2 id="results-title">Your ocean results will appear here</h2>
          <p>Ask a question to see ARGO observations, visualizations, and the query behind them.</p>
        </div>
      </section>
    );
  }
  return <LoadedResults key={result.meta.latest_argo_profile_timestamp + result.sql} result={result} maxRows={maxRows} />;
}

function LoadedResults({ result, maxRows }: Omit<ResultsPanelProps, "result"> & { result: ChatResponse }) {
  const views = useMemo(() => deriveResultViews(result), [result]);
  const profileCount = new Set(result.rows.map((row) => row.profile_id).filter(Boolean)).size;
  const floatCount = new Set(result.rows.map((row) => row.wmo_id).filter((value) => value !== null)).size;
  const columns = result.columns.length
    ? result.columns
    : [...new Set(result.rows.flatMap((row) => Object.keys(row)))];
  const initialTab = getDefaultTab(result, views.mapData !== null, views.chartData !== null);
  const [activeTab, setActiveTab] = useState<ResultTab>(initialTab);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const tabs: { id: ResultTab; label: string }[] = [
    ...(views.mapData ? [{ id: "map" as const, label: "Map" }] : []),
    ...(views.chartData ? [{ id: "chart" as const, label: "Chart" }] : []),
    { id: "table", label: "Table" },
    { id: "sql", label: "SQL" },
  ];
  const truncated = result.meta.row_count >= maxRows;

  function onTabKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const currentIndex = tabs.findIndex((tab) => tab.id === activeTab);
    let nextIndex = currentIndex;
    if (event.key === "ArrowRight") nextIndex = (currentIndex + 1) % tabs.length;
    else if (event.key === "ArrowLeft") nextIndex = (currentIndex - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = tabs.length - 1;
    else return;
    event.preventDefault();
    const nextTab = tabs[nextIndex];
    setActiveTab(nextTab.id);
    tabRefs.current[nextIndex]?.focus();
  }

  return (
    <section className="results-column" aria-labelledby="results-title">
      <header className="results-heading">
        <div>
          <p className="eyebrow">QUERY RESULTS</p>
          <h2 id="results-title">Ocean observations</h2>
        </div>
        <span className="result-count">{result.meta.row_count.toLocaleString()} rows</span>
      </header>

      <div className="context-chips" aria-label="Query context">
        {result.intent.basin && <span className="context-chip">{result.intent.basin}</span>}
        {result.intent.variables.map((variable) => (
          <span className="context-chip" key={variable}>{variable.replaceAll("_", " ")}</span>
        ))}
        {result.intent.wmo_ids.map((wmoId) => (
          <span className="context-chip" key={wmoId}>Float {wmoId}</span>
        ))}
        <span className="context-chip">{result.meta.row_count.toLocaleString()} rows</span>
        <span className={result.meta.strict_qc ? "context-chip context-chip-qc" : "context-chip context-chip-coral"}>
          {result.meta.strict_qc ? "QC verified" : "All QC flags"}
        </span>
      </div>

      {truncated && (
        <p className="truncation-warning" role="status">
          Showing the {maxRows.toLocaleString()} row limit. Results may be truncated; increase the limit in settings or narrow the question.
        </p>
      )}

      <div className="result-metrics">
        <div className="metric-card">
          <span className="metric-label">Observations</span>
          <strong>{result.meta.row_count.toLocaleString()}</strong>
        </div>
        <div className="metric-card">
          <span className="metric-label">Profiles</span>
          <strong>{profileCount.toLocaleString()}</strong>
        </div>
        <div className="metric-card">
          <span className="metric-label">Floats</span>
          <strong>{floatCount.toLocaleString()}</strong>
        </div>
        <div className="metric-card">
          <span className="metric-label">Latest observation</span>
          <strong className="metric-date">
            {result.meta.latest_argo_profile_timestamp
              ? new Date(result.meta.latest_argo_profile_timestamp).toLocaleDateString()
              : "—"}
          </strong>
        </div>
      </div>

      <div className="result-view">
        <div className="result-tabs" role="tablist" aria-label="Result views" onKeyDown={onTabKeyDown}>
          {tabs.map((tab, index) => (
            <button
              id={`${tab.id}-tab`}
              key={tab.id}
              ref={(element) => { tabRefs.current[index] = element; }}
              type="button"
              role="tab"
              aria-selected={activeTab === tab.id}
              aria-controls={`${tab.id}-panel`}
              tabIndex={activeTab === tab.id ? 0 : -1}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>
        {views.mapData && (
          <section
            id="map-panel"
            className="result-tab-panel"
            role="tabpanel"
            aria-labelledby="map-tab"
            hidden={activeTab !== "map"}
            tabIndex={activeTab === "map" ? 0 : -1}
          >
            {activeTab === "map" && <MapView mapData={views.mapData} />}
          </section>
        )}
        {views.chartData && (
          <section
            id="chart-panel"
            className="result-tab-panel"
            role="tabpanel"
            aria-labelledby="chart-tab"
            hidden={activeTab !== "chart"}
            tabIndex={activeTab === "chart" ? 0 : -1}
          >
            {activeTab === "chart" && <ChartView chartData={views.chartData} />}
          </section>
        )}
        <section
          id="table-panel"
          className="result-tab-panel"
          role="tabpanel"
          aria-labelledby="table-tab"
          hidden={activeTab !== "table"}
          tabIndex={activeTab === "table" ? 0 : -1}
        >
          {activeTab === "table" && <DataTable rows={result.rows} columns={columns} />}
        </section>
        <section
          id="sql-panel"
          className="result-tab-panel"
          role="tabpanel"
          aria-labelledby="sql-tab"
          hidden={activeTab !== "sql"}
          tabIndex={activeTab === "sql" ? 0 : -1}
        >
          {activeTab === "sql" && <SqlView sql={result.sql} />}
        </section>
      </div>
    </section>
  );
}
