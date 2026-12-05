from collections import defaultdict
from typing import Any
from app.nl2sql.intent_parser import ParsedIntent
from app.viz.charts import (
    build_depth_profile_chart,
    build_time_series_chart,
    build_ts_diagram,
)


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

    if row_count == 0:
        region_note = f" in {intent.basin}" if intent.basin else ""
        answer = (
            f"No matching ARGO records were found{region_note}. "
            "Try widening the date/basin filter or running a real-time sync."
        )
    else:
        parts = [f"Found {row_count} ARGO observation(s)"]
        if profile_ids:
            parts.append(f"across {len(profile_ids)} profile(s)")
        if wmo_ids:
            parts.append(f"from {len(wmo_ids)} float(s)")
        if intent.basin:
            parts.append(f"in the {intent.basin}")
        qc_note = "verified QC flags (1, 2)" if intent.strict_qc else "all QC flags"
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