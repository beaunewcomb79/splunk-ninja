"""The tools agents get, running inside the gateway.

They keep the names the agent instructions already use (``mcp__splunk__…``), so
the terminal commands and the gateway share one set of instructions.
"""

from __future__ import annotations

import json
import pathlib
from collections.abc import Callable
from typing import Any

from claude_agent_sdk import create_sdk_mcp_server, tool

from src.pipeline import dashboards, discovery
from src.pipeline.activity import SEARCH_TOOL, UPDATE_TOOL
from src.pipeline.spl import NotAllowed, check_read_only
from src.splunk.client import SearchError, SplunkClient

SEARCH_TOOLS = [
    SEARCH_TOOL,
    "mcp__splunk__splunk_get_indexes",
    "mcp__splunk__splunk_get_metadata",
    "mcp__splunk__splunk_get_knowledge_objects",
]
_MAX_TEXT = 12_000


def _text(text: str, *, error: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text[:_MAX_TEXT]}], "is_error": error}


def _compact(row: dict[str, Any]) -> dict[str, Any]:
    keep = {k: v for k, v in row.items() if not k.startswith("_") or k in ("_time", "_raw")}
    return {k: v[:300] if isinstance(v, str) else v for k, v in keep.items()}


def splunk_server(splunk: SplunkClient, dashboard_path: Callable[[], pathlib.Path] | None = None):
    """Build the in-process ``splunk`` server.

    With ``dashboard_path`` it also offers ``update_dashboard``, which edits that file.
    """

    async def run(query: str, earliest: str, latest: str, limit: int) -> dict[str, Any]:
        try:
            await check_read_only(splunk, query)
            found = await splunk.search(query, earliest=earliest, latest=latest, max_rows=limit)
        except (SearchError, NotAllowed) as exc:
            return _text(f"ERROR: {exc}", error=True)
        rows = [_compact(r) for r in found.rows]
        more = " (more rows exist)" if found.truncated else ""
        return _text(f"rows={len(rows)} run_ms={found.run_ms}{more}\n{json.dumps(rows, ensure_ascii=False)}")

    @tool("splunk_run_query", "Run a read-only SPL search and return its rows as JSON.", {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The SPL search."},
            "earliest_time": {"type": "string", "description": "Default -24h."},
            "latest_time": {"type": "string", "description": "Default now."},
            "row_limit": {"type": "integer", "description": "Default 20, at most 200."},
        },
        "required": ["query"],
    })
    async def run_query(args: dict[str, Any]) -> dict[str, Any]:
        limit = min(max(int(args.get("row_limit") or 20), 1), 200)
        return await run(args["query"], args.get("earliest_time") or "-24h", args.get("latest_time") or "now", limit)

    @tool("splunk_get_indexes", "List indexes and sourcetypes with recent events.", {"type": "object", "properties": {}})
    async def get_indexes(args: dict[str, Any]) -> dict[str, Any]:
        try:
            return _text(discovery.inventory_text(await discovery.inventory(splunk)))
        except SearchError as exc:
            return _text(f"ERROR: {exc}", error=True)

    @tool("splunk_get_metadata", "List the hosts, sources or sourcetypes of an index.", {
        "type": "object",
        "properties": {
            "type": {"type": "string", "enum": ["hosts", "sources", "sourcetypes"]},
            "index": {"type": "string"},
        },
        "required": ["type"],
    })
    async def get_metadata(args: dict[str, Any]) -> dict[str, Any]:
        field = args["type"].removesuffix("s")
        index = "".join(c for c in args.get("index") or "*" if c.isalnum() or c in "_-*")
        return await run(f"| tstats count where index={index} by {field} | sort - count", "-7d", "now", 100)

    @tool("splunk_get_knowledge_objects", "List saved searches that could be reused.", {
        "type": "object", "properties": {"type": {"type": "string", "enum": ["saved_searches"]}},
    })
    async def get_knowledge_objects(args: dict[str, Any]) -> dict[str, Any]:
        return await run(
            "| rest /servicesNS/-/-/saved/searches splunk_server=local | where disabled=0"
            " | table title eai:acl.app search", "-24h", "now", 40)

    tools = [run_query, get_indexes, get_metadata, get_knowledge_objects]
    if dashboard_path:
        tools.append(_update_tool(dashboard_path))
    return create_sdk_mcp_server("splunk", tools=tools)


def _update_tool(dashboard_path: Callable[[], pathlib.Path]):
    @tool("update_dashboard", (
        "Change the dashboard JSON file in place. Send every change you want in ONE call. "
        "All of them are applied, or none. The result includes the validator's findings."
    ), {
        "type": "object",
        "properties": {"changes": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "op": {"type": "string", "enum": ["set", "remove", "rename"],
                       "description": "set creates or replaces; rename changes the id of a data source, visualization or input and every reference to it."},
                "path": {"type": "string", "description": "JSON pointer, e.g. /visualizations/viz_errors/options/majorColor"},
                "value": {"description": "For set: the new JSON value (not a JSON string)."},
                "to": {"type": "string", "description": "For rename: the new id."},
            },
            "required": ["op", "path"],
        }}},
        "required": ["changes"],
    })
    async def update_dashboard(args: dict[str, Any]) -> dict[str, Any]:
        path = dashboard_path()
        changes = args.get("changes") or []
        if isinstance(changes, str):
            try:
                changes = json.loads(changes)
            except ValueError:
                return _text("ERROR: changes must be a JSON array", error=True)
        try:
            before = dashboards.load(path)
            after = dashboards.apply_changes(before, changes)
        except (dashboards.EditError, OSError, ValueError, AttributeError) as exc:
            return _text(f"ERROR: nothing was changed. {exc}", error=True)
        dashboards.save(path, after)
        found = dashboards.validate(path)
        lines = [f"Applied {len(changes)} changes. Now: {json.dumps(dashboards.describe(after))}"]
        lines += [f"VALIDATION ERROR: {e}" for e in found.errors]
        lines += [f"warning: {w}" for w in found.warnings]
        return _text("\n".join(lines if found.errors or found.warnings else [*lines, "Validation passed."]))

    return update_dashboard


__all__ = ["SEARCH_TOOLS", "UPDATE_TOOL", "splunk_server"]
