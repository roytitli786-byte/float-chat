import sqlglot
from sqlglot import exp


ALLOWED_TABLES = {
    "argo_floats",
    "argo_profiles",
    "argo_measurements",
}


def validate_and_rewrite_sql(raw_sql: str, max_rows: int = 500) -> str:
    """Validate a single read-only SELECT and enforce a maximum row limit."""
    if not isinstance(raw_sql, str) or not raw_sql.strip():
        raise ValueError("SQL must be a non-empty string")
    if not isinstance(max_rows, int) or isinstance(max_rows, bool) or max_rows < 1:
        raise ValueError("max_rows must be a positive integer")

    try:
        statements = sqlglot.parse(raw_sql, read="postgres")
    except sqlglot.errors.ParseError as exc:
        raise ValueError("Invalid PostgreSQL SQL") from exc

    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("Only a single read-only SELECT statement is allowed")

    statement = statements[0]
    cte_names = {
        cte.alias_or_name.lower()
        for cte in statement.find_all(exp.CTE)
        if cte.alias_or_name
    }

    for table in statement.find_all(exp.Table):
        table_name = (table.name or "").lower()
        if not table_name:
            continue
        if table_name in cte_names:
            continue
        if table_name not in ALLOWED_TABLES:
            raise ValueError(f"Table is not allowed: {table_name}")

    return statement.limit(max_rows).sql(dialect="postgres")