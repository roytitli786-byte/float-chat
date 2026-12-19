from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db.sessions import get_db
from app.ingestion.argo_fetcher import fetch_recent_argo_dataset
from app.ingestion.qc_processor import extract_qc_records
from app.ingestion.loader import get_latest_profile_timestamp, upsert_argo_records
from app.ingestion.scheduler import scheduler
from app.rag.knowledge_base import seed_knowledge_base
from app.rag.retriever import format_context_for_prompt
from app.nl2sql.intent_parser import parse_intent
from app.nl2sql.sql_generator import generate_sql
from app.nl2sql.executor import execute_readonly_sql


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_knowledge_base()
    scheduler.start()
    try:
        yield
    finally:
        scheduler.stop()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    history: list[dict] = Field(default_factory=list)
    max_rows: int | None = Field(default=None, ge=1, le=2000)


class SyncRequest(BaseModel):
    lon_min: float = 50.0
    lon_max: float = 100.0
    lat_min: float = -10.0
    lat_max: float = 25.0
    strict_qc: bool = True


def _build_answer_summary(intent, row_count: int, rows: list[dict]) -> str:
    if row_count == 0:
        region_note = f" in {intent.basin}" if intent.basin else ""
        return (
            f"No matching ARGO records were found{region_note} for your query. "
            "Try widening the region/time window or triggering a real-time sync."
        )

    qc_note = "verified QC flags (1, 2)" if intent.strict_qc else "all QC flags"

    # Compute overall means if aggregate/measurement metric columns exist
    metric_specs = [
        ("avg_temp_c", "Average temperature", "°C"),
        ("temp_c", "Average temperature", "°C"),
        ("avg_psal_psu", "Average salinity", "PSU"),
        ("psal_psu", "Average salinity", "PSU"),
        ("avg_depth_m", "Average depth", "m"),
        ("depth_m", "Average depth", "m"),
    ]
    summary_bits: list[str] = []
    seen_labels: set[str] = set()

    for col, label, unit in metric_specs:
        if label in seen_labels:
            continue
        vals = [r[col] for r in rows if isinstance(r.get(col), (int, float)) and not isinstance(r.get(col), bool)]
        if vals:
            mean_val = sum(vals) / len(vals)
            summary_bits.append(f"{label}: {mean_val:.2f} {unit}")
            seen_labels.add(label)

    wmo_ids = {r["wmo_id"] for r in rows if r.get("wmo_id") is not None}
    profile_ids = {r["profile_id"] for r in rows if r.get("profile_id") is not None}

    if summary_bits:
        scope = []
        if intent.basin:
            scope.append(f"in the {intent.basin}")
        if profile_ids:
            scope.append(f"across {len(profile_ids)} profile(s)")
        elif row_count > 1:
            scope.append(f"across {row_count} row(s)")
        scope_str = f" {' '.join(scope)}" if scope else ""
        return f"{', '.join(summary_bits)}{scope_str} using {qc_note}."

    parts = [f"Retrieved {row_count} ARGO measurement row(s)"]
    if profile_ids:
        parts.append(f"across {len(profile_ids)} profile(s)")
    if wmo_ids:
        parts.append(f"from {len(wmo_ids)} float(s)")
    if intent.basin:
        parts.append(f"in the {intent.basin}")

    return f"{' '.join(parts)} using {qc_note}."

@app.get("/health")
def health(db: Session = Depends(get_db)):
    latest_ts = get_latest_profile_timestamp(db)
    return {
        "status": "ok",
        "latest_argo_profile_timestamp": latest_ts.isoformat() if latest_ts else None,
        "scheduler": scheduler.status_snapshot(),
    }


@app.get("/api/sync/status")
def sync_status():
    return scheduler.status_snapshot()


@app.post("/api/sync")
def sync_realtime_argo(req: SyncRequest, db: Session = Depends(get_db)):
    try:
        since_ts = get_latest_profile_timestamp(db)
        ds = fetch_recent_argo_dataset(
            lon_min=req.lon_min,
            lon_max=req.lon_max,
            lat_min=req.lat_min,
            lat_max=req.lat_max,
            since_ts=since_ts,
        )
        records = extract_qc_records(ds, strict_qc=req.strict_qc)
        stats = upsert_argo_records(db, records)
        latest_ts = get_latest_profile_timestamp(db)
        return {
            "status": "synced",
            **stats,
            "latest_argo_profile_timestamp": latest_ts.isoformat() if latest_ts else None,
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/chat")
def chat_query(req: ChatRequest, db: Session = Depends(get_db)):
    try:
        # 1. Parse intent & resolve follow-up context
        intent = parse_intent(req.message, req.history)

        # 2. Retrieve schema + domain rules from ChromaDB
        schema_context = format_context_for_prompt(intent.resolved_question, n_results=4)

        # 3. Generate & AST-validate read-only PostgreSQL/PostGIS SQL
        safe_sql = generate_sql(
            intent=intent,
            schema_context=schema_context,
            chat_history=req.history,
            max_rows=req.max_rows,
        )

        # 4. Execute safely with statement timeout
        exec_result = execute_readonly_sql(db, safe_sql)
        rows = exec_result["rows"]
        row_count = exec_result["row_count"]
        latest_ts = get_latest_profile_timestamp(db)

        return {
            "answer": _build_answer_summary(intent, row_count, rows),
            "sql": safe_sql,
            "columns": exec_result["columns"],
            "rows": rows,
            "intent": {
                "basin": intent.basin,
                "variables": intent.variables,
                "chart_type": intent.chart_type,
                "strict_qc": intent.strict_qc,
                "wmo_ids": intent.wmo_ids,
            },
            "meta": {
                "row_count": row_count,
                "strict_qc": intent.strict_qc,
                "latest_argo_profile_timestamp": latest_ts.isoformat() if latest_ts else None,
            },
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re_err:
        raise HTTPException(status_code=422, detail=str(re_err))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))