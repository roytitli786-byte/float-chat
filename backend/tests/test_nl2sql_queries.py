from app.nl2sql.intent_parser import parse_intent


def test_parse_intent_detects_basin_variables_and_chart():
    intent = parse_intent("Show salinity and temperature depth profile in the Arabian Sea")
    assert intent.basin == "Arabian Sea"
    assert intent.bbox == (50.0, 78.0, 5.0, 25.0)
    assert "psal_psu" in intent.variables
    assert "temp_c" in intent.variables
    assert intent.chart_type == "depth_profile"
    assert intent.strict_qc is True


def test_parse_intent_resolves_followup_history():
    history = [
        {"role": "user", "content": "Show floats in the Bay of Bengal"},
        {"role": "assistant", "content": "Found 12 floats in the Bay of Bengal."},
    ]
    intent = parse_intent("Plot their salinity trend over time", history=history)
    assert intent.basin == "Bay Of Bengal"
    assert intent.chart_type == "time_series"
    assert "psal_psu" in intent.variables