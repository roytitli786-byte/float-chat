from typing import Any, Callable
from app.mcp.tools import (
    tool_retrieve_argo_context,
    tool_query_argo_nl2sql,
    tool_sync_realtime_argo,
)

MCP_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "retrieve_argo_context",
        "description": "Retrieve database schema, ARGO variable definitions, QC rules, and ocean basin bounds from ChromaDB.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural language query or oceanographic topic."},
                "n_results": {"type": "integer", "default": 4},
                "category": {"type": "string", "nullable": True},
            },
            "required": ["query"],
        },
    },
    {
        "name": "query_argo_nl2sql",
        "description": "Translate an ARGO oceanographic question into validated read-only PostGIS SQL and return matching rows.",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "User question about ARGO floats, profiles, temperature, salinity, or oxygen."},
                "history": {"type": "array", "items": {"type": "object"}, "default": []},
                "max_rows": {"type": "integer", "nullable": True},
            },
            "required": ["question"],
        },
    },
    {
        "name": "sync_realtime_argo",
        "description": "Fetch recent ARGO profiles from real-time sources, apply QC filtering, and upsert into PostgreSQL/PostGIS.",
        "parameters": {
            "type": "object",
            "properties": {
                "lon_min": {"type": "number", "default": 50.0},
                "lon_max": {"type": "number", "default": 100.0},
                "lat_min": {"type": "number", "default": -10.0},
                "lat_max": {"type": "number", "default": 25.0},
                "strict_qc": {"type": "boolean", "default": True},
            },
        },
    },
]

_TOOL_HANDLERS: dict[str, Callable[..., dict[str, Any]]] = {
    "retrieve_argo_context": tool_retrieve_argo_context,
    "query_argo_nl2sql": tool_query_argo_nl2sql,
    "sync_realtime_argo": tool_sync_realtime_argo,
}


def list_mcp_tools() -> list[dict[str, Any]]:
    return MCP_TOOL_DEFINITIONS


def call_mcp_tool(tool_name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    handler = _TOOL_HANDLERS.get(tool_name)
    if handler is None:
        raise KeyError(f"Unknown MCP tool: {tool_name}")
    return handler(**(arguments or {}))