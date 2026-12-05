from collections import defaultdict
from typing import Any


def build_depth_profile_chart(rows: list[dict], variables: list[str] | None = None) -> dict[str, Any] | None:
    """
    Build a Plotly vertical depth/pressure profile chart (y-axis inverted: surface at top).
    """
    y_key = "depth_m" if any(r.get("depth_m") is not None for r in rows) else "pressure_dbar"
    if not any(r.get(y_key) is not None for r in rows):
        return None

    candidate_vars = variables or ["temp_c", "psal_psu", "doxy"]
    active_vars = [v for v in candidate_vars if any(r.get(v) is not None for r in rows)]
    if not active_vars:
        return None

    primary_var = active_vars[0]
    labels = {
        "temp_c": ("Temperature (°C)", "#ef4444"),
        "cons_temp_c": ("Conservative Temp (°C)", "#f97316"),
        "psal_psu": ("Practical Salinity (PSU)", "#3b82f6"),
        "abs_sal_gkg": ("Absolute Salinity (g/kg)", "#0ea5e9"),
        "doxy": ("Dissolved Oxygen (µmol/kg)", "#10b981"),
    }
    x_label, _ = labels.get(primary_var, (primary_var, "#2563eb"))
    y_label = "Depth (m)" if y_key == "depth_m" else "Pressure (dbar)"

    grouped: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r.get(y_key) is not None and r.get(primary_var) is not None:
            pid = str(r.get("profile_id") or r.get("wmo_id") or "profile")
            grouped[pid].append(r)

    if not grouped:
        return None

    traces: list[dict[str, Any]] = []
    for pid, pts in list(grouped.items())[:12]:  # cap trace count for legibility
        pts_sorted = sorted(pts, key=lambda item: item[y_key])
        traces.append({
            "type": "scatter",
            "mode": "lines+markers",
            "name": pid,
            "x": [p[primary_var] for p in pts_sorted],
            "y": [p[y_key] for p in pts_sorted],
            "marker": {"size": 5},
        })

    return {
        "chart_type": "depth_profile",
        "title": f"{x_label} vs. {y_label}",
        "data": traces,
        "layout": {
            "xaxis": {"title": x_label},
            "yaxis": {"title": y_label, "autorange": "reversed"},
            "hovermode": "closest",
        },
    }


def build_time_series_chart(rows: list[dict], variables: list[str] | None = None) -> dict[str, Any] | None:
    """
    Build a Plotly time-series trend chart ordered by profile_timestamp.
    """
    if not any(r.get("profile_timestamp") is not None for r in rows):
        return None

    candidate_vars = variables or ["temp_c", "psal_psu", "doxy"]
    active_vars = [v for v in candidate_vars if any(r.get(v) is not None for r in rows)]
    if not active_vars:
        return None

    primary_var = active_vars[0]
    labels = {
        "temp_c": "Temperature (°C)",
        "psal_psu": "Practical Salinity (PSU)",
        "doxy": "Dissolved Oxygen (µmol/kg)",
    }

    valid = [
        r for r in rows
        if r.get("profile_timestamp") is not None and r.get(primary_var) is not None
    ]
    if not valid:
        return None

    valid.sort(key=lambda r: str(r["profile_timestamp"]))
    return {
        "chart_type": "time_series",
        "title": f"{labels.get(primary_var, primary_var)} Over Time",
        "data": [
            {
                "type": "scatter",
                "mode": "lines+markers",
                "name": labels.get(primary_var, primary_var),
                "x": [str(r["profile_timestamp"]) for r in valid],
                "y": [r[primary_var] for r in valid],
                "text": [f"WMO: {r.get('wmo_id', 'N/A')}" for r in valid],
            }
        ],
        "layout": {
            "xaxis": {"title": "Timestamp (UTC)"},
            "yaxis": {"title": labels.get(primary_var, primary_var)},
            "hovermode": "x unified",
        },
    }


def build_ts_diagram(rows: list[dict]) -> dict[str, Any] | None:
    """
    Build a Plotly Temperature–Salinity (T-S) scatter diagram colored by depth/pressure.
    """
    valid = [
        r for r in rows
        if r.get("temp_c") is not None and r.get("psal_psu") is not None
    ]
    if not valid:
        return None

    depths = [r.get("depth_m") or r.get("pressure_dbar") or 0.0 for r in valid]
    return {
        "chart_type": "ts_diagram",
        "title": "Temperature–Salinity (T–S) Diagram",
        "data": [
            {
                "type": "scatter",
                "mode": "markers",
                "name": "T-S Observations",
                "x": [r["psal_psu"] for r in valid],
                "y": [r["temp_c"] for r in valid],
                "marker": {
                    "size": 7,
                    "color": depths,
                    "colorscale": "Viridis",
                    "reversescale": True,
                    "colorbar": {"title": "Depth (m)"},
                },
                "text": [
                    f"Profile: {r.get('profile_id', 'N/A')}<br>Depth: {r.get('depth_m', 'N/A')} m"
                    for r in valid
                ],
            }
        ],
        "layout": {
            "xaxis": {"title": "Practical Salinity (PSU)"},
            "yaxis": {"title": "Temperature (°C)"},
            "hovermode": "closest",
        },
    }