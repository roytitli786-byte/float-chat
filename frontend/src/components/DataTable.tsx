import { useMemo, useState } from "react";
import type { ArgoRow, ArgoValue } from "../lib/api/types";
import { downloadCsv } from "../lib/data/csv";

const COLUMN_LABELS: Record<string, string> = {
  profile_id: "Profile",
  wmo_id: "WMO",
  cycle_number: "Cycle",
  profile_timestamp: "Timestamp (UTC)",
  latitude: "Latitude",
  longitude: "Longitude",
  data_mode: "Mode",
  level_idx: "Level",
  pressure_dbar: "Pressure (dbar)",
  depth_m: "Depth (m)",
  temp_c: "Temp (°C)",
  temp_qc: "Temp QC",
  psal_psu: "Salinity (PSU)",
  psal_qc: "Salinity QC",
  doxy: "Oxygen",
  doxy_qc: "Oxygen QC",
  cons_temp_c: "Conservative temp",
  abs_sal_gkg: "Absolute salinity",
  sigma0_kgm3: "Density",
};

function formatColumn(column: string): string {
  return COLUMN_LABELS[column] ?? column.replaceAll("_", " ");
}

function formatCell(value: ArgoValue | undefined, column: string): string {
  if (value === null || value === undefined) return "—";
  if (column === "profile_timestamp" && typeof value === "string") {
    const date = new Date(value);
    if (!Number.isNaN(date.getTime())) {
      return date.toLocaleString("en", {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: "UTC",
      });
    }
  }
  return String(value);
}

function compareValues(left: ArgoValue | undefined, right: ArgoValue | undefined): number {
  if (left === null || left === undefined) return 1;
  if (right === null || right === undefined) return -1;
  if (typeof left === "number" && typeof right === "number") return left - right;

  const leftText = String(left);
  const rightText = String(right);
  const leftNumber = leftText.trim() ? Number(leftText) : Number.NaN;
  const rightNumber = rightText.trim() ? Number(rightText) : Number.NaN;
  if (Number.isFinite(leftNumber) && Number.isFinite(rightNumber)) return leftNumber - rightNumber;
  return leftText.localeCompare(rightText, undefined, { numeric: true, sensitivity: "base" });
}

interface DataTableProps {
  rows: ArgoRow[];
  columns: string[];
}

export default function DataTable({ rows, columns }: DataTableProps) {
  const [sortColumn, setSortColumn] = useState<string | null>(null);
  const [sortDirection, setSortDirection] = useState<"ascending" | "descending">("ascending");
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(25);
  const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));

  const sortedRows = useMemo(() => {
    if (!sortColumn) return rows;
    return rows
      .map((row, index) => ({ row, index }))
      .sort((left, right) => {
        const compared = compareValues(left.row[sortColumn], right.row[sortColumn]);
        if (compared === 0) return left.index - right.index;
        if (left.row[sortColumn] === null || left.row[sortColumn] === undefined) return 1;
        if (right.row[sortColumn] === null || right.row[sortColumn] === undefined) return -1;
        return sortDirection === "ascending" ? compared : -compared;
      })
      .map(({ row }) => row);
  }, [rows, sortColumn, sortDirection]);

  const pageRows = sortedRows.slice(page * pageSize, (page + 1) * pageSize);

  function sortBy(column: string) {
    if (sortColumn === column) {
      setSortDirection((current) => current === "ascending" ? "descending" : "ascending");
    } else {
      setSortColumn(column);
      setSortDirection("ascending");
    }
    setPage(0);
  }

  if (!rows.length) {
    return (
      <div className="empty-results">
        <span aria-hidden="true">⌕</span>
        <strong>No matching observations</strong>
        <p>Try a broader region or a different ocean variable.</p>
      </div>
    );
  }

  return (
    <div className="table-view">
      <div className="table-toolbar">
        <p>{rows.length.toLocaleString()} rows · click a column heading to sort</p>
        <button type="button" className="secondary-button" onClick={() => downloadCsv(rows, columns)}>
          Download CSV
        </button>
      </div>
      <div className="table-scroll" role="region" aria-label="Observation data table" tabIndex={0}>
        <table>
          <caption className="sr-only">ARGO observation rows</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th
                  key={column}
                  scope="col"
                  aria-sort={sortColumn === column ? sortDirection : "none"}
                >
                  <button type="button" onClick={() => sortBy(column)}>
                    {formatColumn(column)}
                    {sortColumn === column && (
                      <span aria-hidden="true">{sortDirection === "ascending" ? " ↑" : " ↓"}</span>
                    )}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {pageRows.map((row, rowIndex) => (
              <tr key={`${String(row.profile_id ?? rowIndex)}-${String(row.level_idx ?? rowIndex)}-${page}`}>
                {columns.map((column) => (
                  <td key={column}>{formatCell(row[column], column)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <nav className="table-pagination" aria-label="Observation table pages">
        <label>
          Rows per page
          <select
            value={pageSize}
            onChange={(event) => {
              setPageSize(Number(event.target.value));
              setPage(0);
            }}
          >
            {[10, 25, 50, 100].map((size) => <option value={size} key={size}>{size}</option>)}
          </select>
        </label>
        <span aria-live="polite">Page {page + 1} of {pageCount}</span>
        <div>
          <button type="button" onClick={() => setPage((current) => Math.max(0, current - 1))} disabled={page === 0}>
            Previous
          </button>
          <button type="button" onClick={() => setPage((current) => Math.min(pageCount - 1, current + 1))} disabled={page + 1 >= pageCount}>
            Next
          </button>
        </div>
      </nav>
    </div>
  );
}
