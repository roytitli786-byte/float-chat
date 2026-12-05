from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import text
from sqlalchemy.orm import Session


def _serialize_value(val):
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    return val


def execute_readonly_sql(db: Session, sql: str, timeout_ms: int = 10000) -> dict:
    """
    Execute a validated read-only SELECT query with a per-transaction statement timeout.
    """
    try:
        db.execute(text(f"SET LOCAL statement_timeout = {int(timeout_ms)}"))
        result = db.execute(text(sql))
        columns = list(result.keys())
        raw_rows = result.mappings().all()

        rows = [
            {col: _serialize_value(row[col]) for col in columns}
            for row in raw_rows
        ]
        db.rollback()  # Keeps session clean after read-only SET LOCAL
        return {
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
        }
    except Exception as exc:
        db.rollback()
        raise RuntimeError(f"SQL execution failed: {exc}") from exc