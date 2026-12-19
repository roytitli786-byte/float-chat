from collections import defaultdict
from typing import Any
from app.nl2sql.intent_parser import ParsedIntent
from app.viz.charts import (
    build_depth_profile_chart,
    build_time_series_chart,
    build_ts_diagram,
)

_METADATA_KEYS = {
    "profile_id",
    "wmo_id",
    "cycle_number",
    "latitude",
    "longitude",
    "profile_timestamp",
}


def _format_metric_label(key: str) -> tuple[str, str]:
    k = key.lower()
    is_avg = k.startswith("avg_") or k.startswith("mean_")
    if "temp" in k:
        return ("Average temperature" if is_avg else "Temperature", "°C")
    if "psal" in k or "sal" in k:
        return ("Average salinity" if is_avg else "Salinity", "PSU")
    if "depth" in k:
        return ("Average depth" if is_avg else "Depth", "m")
    if "pressure" in k or "pres" in k:
        return ("Average pressure" if is_avg else "Pressure", "dbar")
    if "oxygen" in k or "doxy" in k:
        return ("Dissolved oxygen", "µmol/kg")
    if "count" in k or k.startswith("n_"):
        return (key.replace("_", " ").capitalize(), "")
    return (key.replace("_", " ").capitalize(), "")


def _summarize_rows(rows: list[dict[str, Any]], intent: ParsedIntent) -> str | None:
    if not rows:
        return None

    # 1. Single aggregate / summary row (e.g., AVG(temp_c), AVG(psal_psu), COUNT(*))
    if len(rows) == 1:
        row = rows[0]
        metric_parts: list[str] = []
        for key, val in row.items():
            if val is None or key in _METADATA_KEYS:
                continue
            label, unit = _format_metric_label(key)
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                formatted = f"{val:.2f}" if isinstance(val, float) else f"{val}"
                suffix = f" {unit}" if unit else ""
                metric_parts.append(f"{label}: {formatted}{suffix}")
            else:
                metric_parts.append(f"{label}: {val}")
        if metric_parts:
            basin_note = f" in {intent.basin}" if intent.basin else ""
            return f"{', '.join(metric_parts)}{basin_note}."

    # 2. Small tabular result (e.g., top 2–5 floats or profiles)
    if len(rows) <= 5:
        preview_lines: list[str] = []
        for idx, row in enumerate(rows, start=1):
            bits: list[str] = []
            for k, v in list(row.items())[:4]:
                if v is None:
                    continue
                val_str = f"{v:.2f}" if isinstance(v, float) else str(v)
                bits.append(f"{k}={val_str}")
            if bits:
                preview_lines.append(f"{idx}. " + ", ".join(bits))
        if preview_lines:
            return "Top results:\n" + "\n".join(preview_lines)

    return None


def build_leaflet_payload(rows: list[dict]) -> dict[str, Any]:
    """
    Deduplicate profile coordinates into Leaflet map markers and group points by wmo_id
    to render float drift trajectories.
    """
    seen_profiles: dict[str, dict] = {}
    for r in rows:
        lat = r.get("latitude")
        lon = r.get("longitude")
        if lat is None or lon is None:
            continue

        pid = str(r.get("profile_id") or f"{r.get('wmo_id')}_{lat}_{lon}_{r.get('profile_timestamp')}")
        if pid not in seen_profiles:
            seen_profiles[pid] = {
                "profile_id": pid,
                "wmo_id": r.get("wmo_id"),
                "cycle_number": r.get("cycle_number"),
                "timestamp": str(r.get("profile_timestamp")) if r.get("profile_timestamp") else None,
                "lat": float(lat),
                "lon": float(lon),
                "surface_temp_c": r.get("temp_c"),
                "surface_psal_psu": r.get("psal_psu"),
            }

    markers = list(seen_profiles.values())

    by_wmo: dict[Any, list[dict]] = defaultdict(list)
    for m in markers:
        if m.get("wmo_id") is not None:
            by_wmo[m["wmo_id"]].append(m)

    trajectories: list[dict[str, Any]] = []
    for wmo_id, pts in by_wmo.items():
        pts.sort(key=lambda item: item.get("timestamp") or "")
        if len(pts) >= 2:
            trajectories.append({
                "wmo_id": wmo_id,
                "coordinates": [[p["lat"], p["lon"]] for p in pts],
            })

    center = [markers[0]["lat"], markers[0]["lon"]] if markers else [12.0, 75.0]
    return {
        "center": center,
        "zoom": 4 if markers else 3,
        "markers": markers,
        "trajectories": trajectories,
    }


def select_plotly_chart(rows: list[dict], intent: ParsedIntent) -> dict[str, Any] | None:
    if not rows:
        return None

    if intent.chart_type == "ts_diagram":
        return build_ts_diagram(rows) or build_depth_profile_chart(rows, intent.variables)
    if intent.chart_type == "time_series":
        return build_time_series_chart(rows, intent.variables) or build_depth_profile_chart(rows, intent.variables)
    if intent.chart_type == "depth_profile":
        return build_depth_profile_chart(rows, intent.variables)
    if intent.chart_type == "map_only":
        return None

    # Auto selection based on returned columns
    return (
        build_depth_profile_chart(rows, intent.variables)
        or build_time_series_chart(rows, intent.variables)
        or build_ts_diagram(rows)
    )


def build_chat_response_payload(
    intent: ParsedIntent,
    sql: str,
    columns: list[str],
    rows: list[dict],
    latest_profile_timestamp: str | None,
) -> dict[str, Any]:
    row_count = len(rows)
    wmo_ids = {r["wmo_id"] for r in rows if r.get("wmo_id") is not None}
    profile_ids = {r["profile_id"] for r in rows if r.get("profile_id") is not None}

    qc_note = "verified QC flags (1, 2)" if intent.strict_qc else "all QC flags"
    summary = _summarize_rows(rows, intent)

    if row_count == 0:
        region_note = f" in {intent.basin}" if intent.basin else ""
        answer = (
            f"No matching ARGO records were found{region_note}. "
            "Try widening the date/basin filter or running a real-time sync."
        )
    elif summary:
        answer = f"{summary} (based on {qc_note})"
    else:
        parts = [f"Found {row_count} ARGO observation(s)"]
        if profile_ids:
            parts.append(f"across {len(profile_ids)} profile(s)")
        if wmo_ids:
            parts.append(f"from {len(wmo_ids)} float(s)")
        if intent.basin:
            parts.append(f"in the {intent.basin}")
        answer = f"{' '.join(parts)} using {qc_note}."

    return {
        "answer": answer,
        "sql": sql,
        "columns": columns,
        "rows": rows,
        "map_data": build_leaflet_payload(rows),
        "chart_data": select_plotly_chart(rows, intent),
        "intent": intent.model_dump(),
        "meta": {
            "row_count": row_count,
            "strict_qc": intent.strict_qc,
            "latest_argo_profile_timestamp": latest_profile_timestamp,
        },
    }