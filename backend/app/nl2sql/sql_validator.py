import sqlglot
from sqlglot import exp
from app.config import settings

ALLOWED_TABLES = {"argo_floats", "argo_profiles", "argo_measurements"}
FORBIDDEN_NODES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Truncate,
    exp.Grant,
    exp.Revoke,
)


def validate_and_rewrite_sql(sql: str, max_rows: int | None = None) -> str:
    cleaned = sql.strip()
    if not cleaned:
        raise ValueError("Generated SQL is empty.")

    # Reject multiple statements separated by semicolons
    statements = sqlglot.parse(cleaned, read="postgres")
    non_empty = [stmt for stmt in statements if stmt is not None]
    if len(non_empty) != 1:
        raise ValueError("Expected a single SQL SELECT statement.")

    parsed = non_empty[0]

    is_select = isinstance(parsed, exp.Select)
    is_cte_select = isinstance(parsed, exp.With) and isinstance(parsed.this, exp.Select)
    if not (is_select or is_cte_select):
        raise ValueError("Only read-only SELECT queries are allowed.")

    for forbidden in FORBIDDEN_NODES:
        if parsed.find(forbidden) is not None:
            raise ValueError(f"Disallowed SQL operation: {forbidden.__name__}")

    referenced_tables = {
        table.name.lower()
        for table in parsed.find_all(exp.Table)
        if table.name
    }
    if not referenced_tables:
        raise ValueError("SQL query must reference at least one ARGO table.")
    if not referenced_tables.issubset(ALLOWED_TABLES):
        invalid = sorted(referenced_tables - ALLOWED_TABLES)
        raise ValueError(f"Reference to unauthorized table(s): {', '.join(invalid)}")

    limit_cap = max_rows or settings.default_max_rows
    target_select = parsed.this if is_cte_select else parsed
    existing_limit = target_select.args.get("limit")

    if existing_limit is None:
        target_select.set("limit", exp.Limit(this=exp.Literal.number(limit_cap)))
    else:
        try:
            current_val = int(existing_limit.expression.name)
            if current_val > limit_cap:
                target_select.set("limit", exp.Limit(this=exp.Literal.number(limit_cap)))
        except (AttributeError, TypeError, ValueError):
            target_select.set("limit", exp.Limit(this=exp.Literal.number(limit_cap)))

    return parsed.sql(dialect="postgres", pretty=False)