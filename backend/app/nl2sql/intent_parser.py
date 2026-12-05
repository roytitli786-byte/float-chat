import re
from pydantic import BaseModel, Field


class ParsedIntent(BaseModel):
    raw_question: str
    resolved_question: str
    basin: str | None = None
    bbox: tuple[float, float, float, float] | None = None  # (lon_min, lon_max, lat_min, lat_max)
    variables: list[str] = Field(default_factory=list)
    chart_type: str = "auto"  # "depth_profile", "time_series", "ts_diagram", "map_only", "auto"
    strict_qc: bool = True
    wmo_ids: list[int] = Field(default_factory=list)


BASIN_BOXES: dict[str, tuple[float, float, float, float]] = {
    "arabian sea": (50.0, 78.0, 5.0, 25.0),
    "bay of bengal": (78.0, 98.0, 5.0, 23.0),
    "indian ocean": (40.0, 110.0, -20.0, 25.0),
}


def _resolve_followup(question: str, history: list[dict] | None) -> str:
    if not history:
        return question.strip()

    q = question.strip()
    pronoun_pattern = re.compile(r"\b(it|its|they|them|those|same float|same area|that region|there)\b", re.I)
    if len(q.split()) <= 10 or pronoun_pattern.search(q):
        recent_user_msgs = [
            m.get("content", "").strip()
            for m in history[-6:]
            if m.get("role") == "user" and m.get("content")
        ]
        if recent_user_msgs:
            return f"{recent_user_msgs[-1]} | Follow-up refinement: {q}"
    return q


def parse_intent(question: str, history: list[dict] | None = None) -> ParsedIntent:
    resolved = _resolve_followup(question, history)
    lower = resolved.lower()

    matched_basin = None
    matched_bbox = None
    for basin_name, box in BASIN_BOXES.items():
        if basin_name in lower:
            matched_basin = basin_name.title()
            matched_bbox = box
            break

    variables: list[str] = []
    if any(k in lower for k in ("temp", "temperature", "therm", "heatwave")):
        variables.append("temp_c")
    if any(k in lower for k in ("salin", "psal", "psu")):
        variables.append("psal_psu")
    if any(k in lower for k in ("oxygen", "doxy", "hypoxia")):
        variables.append("doxy")
    if any(k in lower for k in ("depth", "pressure", "dbar")):
        variables.append("depth_m")

    chart_type = "auto"
    if "t-s" in lower or "ts diagram" in lower or ("salinity" in lower and "temperature" in lower and "depth" not in lower):
        chart_type = "ts_diagram"
    elif "trend" in lower or "over time" in lower or "time series" in lower:
        chart_type = "time_series"
    elif "profile" in lower or "depth" in lower or "vertical" in lower:
        chart_type = "depth_profile"
    elif "map" in lower or "where" in lower or "trajectory" in lower or "floats" in lower:
        chart_type = "map_only"

    strict_qc = not any(k in lower for k in ("unfiltered", "raw qc", "all qc", "include bad"))
    wmo_ids = [int(w) for w in re.findall(r"\b(?:wmo|float)\s*#?\s*(\d{5,8})\b", lower)]

    return ParsedIntent(
        raw_question=question,
        resolved_question=resolved,
        basin=matched_basin,
        bbox=matched_bbox,
        variables=variables,
        chart_type=chart_type,
        strict_qc=strict_qc,
        wmo_ids=wmo_ids,
    )