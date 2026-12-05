from typing import Any
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.ingestion.argo_fetcher import fetch_recent_argo_dataset
from app.ingestion.qc_processor import extract_qc_records
from app.ingestion.loader import get_latest_profile_timestamp, upsert_argo_records
from app.rag.retriever import retrieve_argo_context
from app.nl2sql.intent_parser import parse_intent
from app.nl2sql.sql_generator import generate_sql
from app.nl2sql.executor import execute_readonly_sql


def tool_retrieve_argo_context(query: str, n_results: int = 4, category: str | None = None) -> dict[str, Any]:
    """
    MCP Tool: Retrieve ARGO schema metadata, QC rules, and basin definitions from ChromaDB.
    """
    chunks = retrieve_argo_context(query=query, n_results=n_results, category=category)
    formatted = "\n".join(f"- [{c['id']}] {c['text']}" for c in chunks)
    return {
        "tool": "retrieve_argo_context",
        "query": query,
        "chunks": chunks,
        "formatted_context": formatted,
    }


def tool_query_argo_nl2sql(
    question: str,
    history: list[dict] | None = None,
    max_rows: int | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    """
    MCP Tool: Parse user intent, fetch RAG context, generate & validate read-only SQL,
    and execute it against PostgreSQL + PostGIS.
    """
    owns_session = db is None
    session = db or SessionLocal()
    try:
        intent = parse_intent(question=question, history=history)
        context_bundle = tool_retrieve_argo_context(query=intent.resolved_question, n_results=4)
        safe_sql = generate_sql(
            intent=intent,
            schema_context=context_bundle["formatted_context"],
            chat_history=history,
            max_rows=max_rows,
        )
        exec_result = execute_readonly_sql(db=session, sql=safe_sql)
        latest_ts = get_latest_profile_timestamp(session)

        return {
            "tool": "query_argo_nl2sql",
            "intent": intent.model_dump(),
            "sql": safe_sql,
            "columns": exec_result["columns"],
            "rows": exec_result["rows"],
            "row_count": exec_result["row_count"],
            "latest_argo_profile_timestamp": latest_ts.isoformat() if latest_ts else None,
        }
    finally:
        if owns_session:
            session.close()


def tool_sync_realtime_argo(
    lon_min: float = 50.0,
    lon_max: float = 100.0,
    lat_min: float = -10.0,
    lat_max: float = 25.0,
    strict_qc: bool = True,
    db: Session | None = None,
) -> dict[str, Any]:
    """
    MCP Tool: Trigger an incremental real-time ARGO sync with QC filtering and PostGIS upsert.
    """
    owns_session = db is None
    session = db or SessionLocal()
    try:
        since_ts = get_latest_profile_timestamp(session)
        ds = fetch_recent_argo_dataset(
            lon_min=lon_min,
            lon_max=lon_max,
            lat_min=lat_min,
            lat_max=lat_max,
            since_ts=since_ts,
        )
        records = extract_qc_records(ds, strict_qc=strict_qc)
        stats = upsert_argo_records(session, records)
        latest_ts = get_latest_profile_timestamp(session)

        return {
            "tool": "sync_realtime_argo",
            "status": "synced",
            **stats,
            "strict_qc": strict_qc,
            "latest_argo_profile_timestamp": latest_ts.isoformat() if latest_ts else None,
        }
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()