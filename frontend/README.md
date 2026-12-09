# FloatChat frontend

FloatChat is a responsive scientific dashboard for exploring ARGO float observations with natural-language questions. On wide screens, chat and results sit side by side; on smaller screens they stack. It does not require the unfinished backend to run in demo mode.

## Run locally

```powershell
npm install
npm run dev
```

The default settings are in `.env.example` (`VITE_USE_MOCKS=true`, `VITE_API_BASE_URL=http://localhost:8000`). If needed, copy it to `.env` to make the demo settings explicit. Demo mode includes mock chat, health, sync status, sync responses, and selectable request failure scenarios in the API client.

To connect to a running FastAPI backend, set `VITE_USE_MOCKS=false` and adjust `VITE_API_BASE_URL`. Backend calls use `/health`, `/api/sync/status`, `/api/sync`, and `/api/chat`.

## Features

- Chat history stays in the browser, includes cancel/retry and New chat, and sends up to six earlier messages with each request.
- Settings control the requested result limit (100–2000 rows).
- Results include context chips, truncation notices, dynamic sortable/paginated tables, formula-safe CSV export, and copyable SQL.
- Map and chart data use backend payloads when present; `src/lib/data/derive.ts` derives them from dynamic result rows otherwise.
- Map views use OpenStreetMap tiles via React Leaflet. Tile attribution is visible on the map; tiles require network access, and a fallback notice appears if they fail. Locations are approximate and must not be used for navigation.
- Plotly is loaded on demand, separate from the initial application chunk. Charts support depth profiles, time series, and T–S diagrams.

## Source layout

- `src/App.tsx` owns chat, selection, cancellation/retry, sync polling, and request settings.
- `src/components/` contains the chat, header, error boundary/notice, results tabs, map, chart, table, and SQL views.
- `src/lib/api/` is the single place for API types, request handling, error parsing, and demo transport.
- `src/lib/data/` derives map/chart data and safely serializes CSV exports.

## Checks

```powershell
npm run typecheck
npm run build
npm run test
```

For CI or a shell without a local `.env`, set `VITE_USE_MOCKS=true` before running the build and tests.
