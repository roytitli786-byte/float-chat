from groq import Groq
from app.config import settings
from app.nl2sql.intent_parser import ParsedIntent
from app.nl2sql.sql_validator import validate_and_rewrite_sql

_groq_client: Groq | None = None


def _get_groq_client() -> Groq:
    global _groq_client
    if _groq_client is None:
        _groq_client = Groq(api_key=settings.groq_api_key)
    return _groq_client


def _strip_sql_fences(raw: str) -> str:
    text_out = raw.strip()
    if text_out.startswith("```"):
        lines = text_out.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text_out = "\n".join(lines).strip()
    return text_out.rstrip(";").strip()


def generate_sql(
    intent: ParsedIntent,
    schema_context: str,
    chat_history: list[dict] | None = None,
    max_rows: int | None = None,
) -> str:
    client = _get_groq_client()

    hints: list[str] = []
    if intent.basin and intent.bbox:
        lon_min, lon_max, lat_min, lat_max = intent.bbox
        hints.append(
            f"Target region: {intent.basin} (longitude BETWEEN {lon_min} AND {lon_max}, latitude BETWEEN {lat_min} AND {lat_max})."
        )
    if intent.wmo_ids:
        hints.append(f"Target float WMO IDs: {', '.join(map(str, intent.wmo_ids))}.")
    if intent.strict_qc:
        hints.append("Include quality control filters: temp_qc IN (1, 2) and/or psal_qc IN (1, 2) when querying temperature/salinity.")
    else:
        hints.append("User requested unfiltered/all QC data; do not restrict QC flags unless needed.")

    hints_block = "\n".join(f"- {h}" for h in hints) if hints else "- No extra constraints."

    system_prompt = (
        "You are a precision PostgreSQL + PostGIS SQL generator for FloatChat, an ARGO oceanography system.\n"
        "Rules:\n"
        "1. Output ONLY a single valid PostgreSQL SELECT query. No markdown, no explanations.\n"
        "2. Use ONLY tables and columns defined in the provided schema context.\n"
        "3. Always include profile_id, latitude, longitude, and profile_timestamp when returning profile/measurement rows so map & time visuals work.\n"
        "4. Prefer explicit JOINs between argo_profiles and argo_measurements on profile_id.\n\n"
        f"Schema & Domain Context:\n{schema_context}\n\n"
        f"Intent Hints:\n{hints_block}"
    )

    messages: list[dict] = [{"role": "system", "content": system_prompt}]
    if chat_history:
        for turn in chat_history[-4:]:
            role = turn.get("role")
            content = turn.get("content")
            if role in {"user", "assistant"} and isinstance(content, str) and content.strip():
                messages.append({"role": role, "content": content.strip()})

    messages.append({"role": "user", "content": intent.resolved_question})

    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        temperature=0.0,
    )
    candidate_sql = _strip_sql_fences(response.choices[0].message.content or "")

    try:
        return validate_and_rewrite_sql(candidate_sql, max_rows=max_rows)
    except ValueError as first_err:
        # One-shot self-correction retry using the validator error message
        repair_messages = messages + [
            {"role": "assistant", "content": candidate_sql},
            {
                "role": "user",
                "content": (
                    f"That SQL failed validation ({first_err}). "
                    "Return a corrected, single read-only PostgreSQL SELECT query using only allowed tables."
                ),
            },
        ]
        retry_resp = client.chat.completions.create(
            model=settings.llm_model,
            messages=repair_messages,
            temperature=0.0,
        )
        repaired_sql = _strip_sql_fences(retry_resp.choices[0].message.content or "")
        return validate_and_rewrite_sql(repaired_sql, max_rows=max_rows)