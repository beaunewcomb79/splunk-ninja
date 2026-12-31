"""Plain descriptions of tool calls, for the live view and the logs."""

from __future__ import annotations

import pathlib
from typing import Any

SEARCH_TOOL = "mcp__splunk__splunk_run_query"
UPDATE_TOOL = "mcp__splunk__update_dashboard"


def describe_tool(tool: str, tool_input: dict[str, Any]) -> str:
    """One short sentence saying what a tool call does."""
    path = tool_input.get("file_path") or tool_input.get("path") or ""
    name = pathlib.PurePath(path).name
    if tool == SEARCH_TOOL:
        return "Running a search"
    if tool == UPDATE_TOOL:
        n = len(tool_input.get("changes") or [])
        return f"Changing the dashboard ({n} {'change' if n == 1 else 'changes'})"
    if tool == "Read":
        return f"Reading {name}"
    if tool == "Write":
        return f"Writing {name}"
    if tool in ("Edit", "MultiEdit"):
        return f"Editing {name}"
    if tool in ("Grep", "Glob"):
        return f"Looking in {name or 'the project'} for {str(tool_input.get('pattern', ''))[:60]}"
    if tool == "Agent":
        return f"Starting {tool_input.get('subagent_type') or 'a helper agent'}"
    if tool == "Bash":
        return tool_input.get("description") or "Running a command"
    if tool == "StructuredOutput":
        return "Writing the hand-off notes"
    if tool == "AskUserQuestion":
        return "Asking you a question"
    if tool.startswith("mcp__"):
        return tool.rsplit("__", 1)[-1].removeprefix("splunk_").replace("_", " ").capitalize()
    return tool


def tool_detail(tool: str, tool_input: dict[str, Any]) -> str | None:
    """The part worth expanding: the search, the command, or the path."""
    for key in ("query", "command", "file_path", "path", "pattern"):
        if tool_input.get(key):
            return str(tool_input[key])[:2000]
    return None
