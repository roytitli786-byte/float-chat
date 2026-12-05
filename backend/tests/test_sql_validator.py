import pytest
from app.nl2sql.sql_validator import validate_and_rewrite_sql


def test_valid_select_gets_default_limit():
    raw = "SELECT profile_id, temp_c FROM argo_measurements WHERE temp_qc IN (1, 2)"
    safe = validate_and_rewrite_sql(raw, max_rows=250)
    assert safe.upper().startswith("SELECT")
    assert "LIMIT 250" in safe.upper()


def test_excessive_limit_is_clamped():
    raw = "SELECT * FROM argo_profiles LIMIT 50000"
    safe = validate_and_rewrite_sql(raw, max_rows=500)
    assert "LIMIT 500" in safe.upper()
    assert "50000" not in safe


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DROP TABLE argo_profiles",
        "DELETE FROM argo_measurements WHERE id = 1",
        "UPDATE argo_floats SET project_name = 'x'",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM argo_profiles; SELECT * FROM argo_floats",
    ],
)
def test_forbidden_sql_raises_value_error(bad_sql: str):
    with pytest.raises(ValueError):
        validate_and_rewrite_sql(bad_sql)