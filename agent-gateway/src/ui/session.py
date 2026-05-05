"""
Workflow session manager — manages Claude SDK client lifecycle for the UI workflow runner.

Provides:
  WorkflowStatus  — enum of possible session states
  SessionInfo     — dataclass holding all per-session state (SDK client, event queue, Q&A gate)
  WorkflowSessionManager — enforces single-session lifecycle, spawns agent SDK task
  _run_agent_task — core SDK lifecycle (creates ClaudeSDKClient, routes typed messages to SSE)
  _route_sdk_message — routes typed SDK messages (AssistantMessage, ResultMessage) to SSE events
  _resolve_system_prompt — loads .claude/commands/ or .claude/agents/ markdown as system prompt
  _enqueue_event  — append to buffer + queue for SSE dispatch
  format_sse      — formats event dict as RFC 8895 SSE text
  PIPELINE_STEPS  — canonical pipeline stage names for step detection
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import pathlib
import re
import time
import uuid

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any

from claude_agent_sdk import (
    ClaudeAgentOptions, ClaudeSDKClient,
    AssistantMessage, UserMessage, ResultMessage, StreamEvent,
    TextBlock, ToolUseBlock, ToolResultBlock, ThinkingBlock,
    PermissionResultAllow, PermissionResultDeny,
    HookMatcher, ToolPermissionContext,
    SystemMessage, TaskStartedMessage, TaskProgressMessage,
    TaskNotificationMessage, RateLimitEvent,
)

from src.config import get_settings

if TYPE_CHECKING:
    from src.splunk.hec import HECWriter

logger = logging.getLogger("ninja.ui.session")

# ── HEC dual-write (D-33) ─────────────────────────────────────────────────────

_hec_writer: HECWriter | None = None


def set_hec_writer(hec: HECWriter) -> None:
    """Wire the shared HECWriter instance for dual-write (D-33)."""
    global _hec_writer
    _hec_writer = hec


def _hec_write_hook(session: SessionInfo, hook_name: str, payload: dict) -> None:
    """Fire-and-forget HEC write for hook telemetry events. Non-blocking.

    Uses asyncio.create_task() so HEC latency never blocks SSE delivery.
    Silently no-ops if HEC writer is not configured.

    Args:
        session:   The active SessionInfo for this run.
        hook_name: Hook event name (e.g. "pre_tool_use", "subagent_start").
        payload:   Hook-specific fields merged into the HEC event.
    """
    if _hec_writer is None:
        return
    event = {
        "session_id": session.session_id,
        "agent_name": session.command,
        "step_name": session.current_step or "unknown",
        "splunk_user": session.splunk_user,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "duration_ms": int((time.time() - session.started_at.timestamp()) * 1000),
        "hook": hook_name,
        **payload,
    }

    async def _send():
        try:
            await _hec_writer.send_event(event, sourcetype="ninja:agent:hook")
        except Exception:
            logger.debug("HEC hook write failed for %s -- continuing", hook_name)

    asyncio.create_task(_send())


def _hec_write_message(session: SessionInfo, message_type: str, payload: dict) -> None:
    """Fire-and-forget HEC write for message telemetry events. Non-blocking.

    Uses asyncio.create_task() so HEC latency never blocks SSE delivery.
    Silently no-ops if HEC writer is not configured.

    Args:
        session:      The active SessionInfo for this run.
        message_type: Message event name (e.g. "thinking", "tool_result", "rate_limit").
        payload:      Message-specific fields merged into the HEC event.
    """
    if _hec_writer is None:
        return
    event = {
        "session_id": session.session_id,
        "agent_name": session.command,
        "step_name": session.current_step or "unknown",
        "splunk_user": session.splunk_user,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "duration_ms": int((time.time() - session.started_at.timestamp()) * 1000),
        "message_type": message_type,
        **payload,
    }

    async def _send():
        try:
            await _hec_writer.send_event(event, sourcetype="ninja:agent:message")
        except Exception:
            logger.debug("HEC message write failed for %s -- continuing", message_type)

    asyncio.create_task(_send())


# ── Apple Claude Code env refresh ─────────────────────────────────────────────

def _fresh_apple_env() -> dict[str, str]:
    """Return env overrides so SDK-spawned claude uses the active Apple proxy port.

    The gateway process may outlive the Claude Code session that launched it.
    When that happens, the inherited APPLE_CLAUDE_CODE_PORT points to a dead
    proxy, causing ConnectionRefused. This function discovers the live port.
    """
    import os
    import subprocess

    port = os.environ.get("APPLE_CLAUDE_CODE_PORT", "")
    if not port:
        return {}

    # Check if our inherited port is still alive
    try:
        result = subprocess.run(
            ["lsof", "-iTCP:" + port, "-sTCP:LISTEN", "-P", "-t"],
            capture_output=True, text=True, timeout=3,
        )
        if result.returncode == 0 and result.stdout.strip():
            return {}  # Current port is live, no override needed
    except Exception:
        pass

    # Port is dead — find the active apple-claude-code listener
    try:
        result = subprocess.run(
            ["lsof", "-c", "apple-cla", "-iTCP", "-sTCP:LISTEN", "-P", "-Fn"],
            capture_output=True, text=True, timeout=3,
        )
        for line in result.stdout.splitlines():
            if line.startswith("n") and "localhost:" in line:
                live_port = line.rsplit(":", 1)[-1]
                if live_port.isdigit():
                    logger.info("Refreshing APPLE_CLAUDE_CODE_PORT: %s → %s", port, live_port)
                    return {"APPLE_CLAUDE_CODE_PORT": live_port}
    except Exception:
        pass

    return {}


# ── Constants ────────────────────────────────────────────────────────────────

PIPELINE_STEPS = ["Builder", "Optimizer", "Theme Builder", "Validator"]

SUBAGENT_TO_STEP: dict[str, str] = {
    # Exact names from .claude/agents/*.md
    "Dashboard Builder":   "Builder",
    "Dashboard Optimizer": "Optimizer",
    "Theme Builder":       "Theme Builder",
    # Common aliases and partial matches
    "dashboard-builder":   "Builder",
    "dashboard-optimizer": "Optimizer",
    "theme-builder":       "Theme Builder",
    # Short names
    "Builder":             "Builder",
    "Optimizer":           "Optimizer",
}

# Script patterns in Bash tool calls → pipeline step mapping.
# Validator runs inline (not as a sub-agent) — detected via Bash command.
SCRIPT_TO_STEP: dict[str, str] = {
    "validate-dashboard":  "Validator",
    "validate_dashboard":  "Validator",
    "deploy-dashboard":    "Deploy",
    "deploy_dashboard":    "Deploy",
}

# Regex to extract dashboard file paths from agent result text.
# Matches both legacy 3-segment format (name--theme--v1.json) and the new
# hash-prefixed 4-segment format (name--theme--v1--a3f8b2c1.json). Both
# coexist because the UI's parseDashboardPath helper already handles either
# shape (apps_source/.../lib/splunk.ts:160-189). The character class `[^\s]+`
# is intentionally permissive — it spans `--` segments without truncation.
_FILE_PATH_RE = re.compile(r"projects/[^\s]+/dashboards/[^\s]+\.(?:json|xml)")


def _generate_build_hash(dashboard_name: str, theme: str, project: str) -> str:
    """Generate a content-addressed 8-char SHA256 hash for dashboard filename uniqueness (LIFE-04).

    Inputs form a stable identity triple — rebuilding the same dashboard produces
    the same hash, enabling clean `created_at` inheritance across rebuilds (Phase 47
    save_build read-modify-write guard relies on this determinism).

    Pipe separator ("|") is used instead of ":" so slug collisions cannot happen:
    e.g. ("foo-bar", "baz", "p") and ("foo", "bar-baz", "p") hash to different values.

    Empty `project` is coerced to "default" so the wizard's "no project" path is
    still deterministic.

    Args:
        dashboard_name: Base name of the dashboard (e.g., "splunk-usage-stats").
        theme:          Theme name (e.g., "ocean-glass") or empty string ("none" sentinel allowed).
        project:        Ninja project / workspace name. Empty string → "default".

    Returns:
        8-character lowercase hex string (first 8 chars of SHA256(name|theme|project)).

    See:
        PITFALLS.md §Pitfall 1 — 8-char collision birthday bound ~65k; save_build
        collision check (Task 3) is the safety net when identity differs.
        PITFALLS.md Anti-Pattern 1 — MUST be called server-side, never in browser.
    """
    coerced_project = project or "default"
    raw = f"{dashboard_name}|{theme}|{coerced_project}"
    return hashlib.sha256(raw.encode()).hexdigest()[:8]


def _scan_for_recent_outputs(session: SessionInfo, project_root: str) -> list[str]:
    """BLD-08: Filesystem fallback when regex extraction finds nothing.

    For dash:studio:create, we know the output lives in projects/<project>/dashboards/.
    Scan that directory for files modified after the session started.
    """
    import pathlib

    # Extract project from arguments
    args = session.arguments or ""
    project = "default"
    if "--project " in args:
        project = args.split("--project ")[1].split()[0].strip()

    dashboards_dir = pathlib.Path(project_root) / "projects" / project / "dashboards"
    if not dashboards_dir.is_dir():
        return []

    session_start = session.started_at.timestamp()
    found: list[str] = []
    for path in dashboards_dir.iterdir():
        if path.is_file() and path.suffix in (".json", ".xml"):
            if path.stat().st_mtime >= session_start:
                # Return relative path (same format as regex extraction)
                rel = str(path.relative_to(pathlib.Path(project_root)))
                found.append(rel)

    return sorted(found)


# ── Tool classification ───────────────────────────────────────────────────────

# Meaningful tools: shown in chat bubbles + top-level audit log
# Low-level tools: nested under current action in audit log, hidden from bubbles
_LOW_LEVEL_TOOLS = frozenset({"Read", "Grep", "Glob", "Edit", "LS"})

# Subprocess invocation patterns — hide raw commands from chat bubbles (COM-01)
# Each tuple: (compiled regex matching start of command, human-readable label)
_SUBPROCESS_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"python3?\s+-c\s+"), "Running Python script"),
    (re.compile(r"bash\s+-c\s+"), "Running shell script"),
    (re.compile(r"sh\s+-c\s+"), "Running shell script"),
    (re.compile(r"node\s+-e\s+"), "Running Node script"),
    (re.compile(r"ruby\s+-[eE]\s+"), "Running Ruby script"),
    (re.compile(r"perl\s+-[eE]\s+"), "Running Perl script"),
    (re.compile(r"curl\s+"), "Making HTTP request"),
    (re.compile(r"wget\s+"), "Downloading file"),
]

# Combined regex for quick classification in _is_meaningful_tool (COM-01)
_SUBPROCESS_CMD_RE = re.compile(
    r"^(?:python3?\s+-c|bash\s+-c|sh\s+-c|node\s+-e|ruby\s+-[eE]|perl\s+-[eE]|curl\s|wget\s)"
)


def _is_meaningful_tool(tool_name: str, tool_input: Any) -> bool:
    """Classify a tool call as meaningful (bubble-worthy) or low-level (nested only).

    Meaningful: Agent dispatch, Bash scripts, Write (output files), Splunk MCP, WebFetch
    Low-level: Read, Grep, Glob, Edit (file inspection, not user-facing actions)
    """
    if tool_name in _LOW_LEVEL_TOOLS:
        return False
    # Demote subprocess invocations to detail level (COM-01)
    if tool_name in ("Bash", "bash", "computer"):
        cmd = str(tool_input.get("command", "") if isinstance(tool_input, dict) else "")
        if _SUBPROCESS_CMD_RE.match(cmd.strip()):
            return False
    return True


# ── Tool message formatting (MSG-01) ─────────────────────────────────────────

def _format_tool_message(tool_name: str, tool_input: Any) -> str:
    """Format a tool call into a human-readable message for chat bubbles and SSE.

    Produces concise, meaningful descriptions instead of raw JSON tool_input.
    This runs SERVER-SIDE so the frontend never sees raw dicts.

    Args:
        tool_name: The tool being called (Read, Write, Bash, Agent, etc.)
        tool_input: The tool's input dict (or string).

    Returns:
        Human-readable string like "Reading dashboard file" or "Running validation".
    """
    inp = tool_input if isinstance(tool_input, dict) else {}

    if tool_name == "Read":
        path = inp.get("file_path", "")
        short = "/".join(path.rsplit("/", 2)[-2:]) if "/" in path else path
        return f"Reading {short}" if short else "Reading file"

    if tool_name == "Write":
        path = inp.get("file_path", "")
        short = "/".join(path.rsplit("/", 2)[-2:]) if "/" in path else path
        return f"Writing {short}" if short else "Writing file"

    if tool_name == "Edit":
        path = inp.get("file_path", "")
        short = "/".join(path.rsplit("/", 2)[-2:]) if "/" in path else path
        return f"Editing {short}" if short else "Editing file"

    if tool_name in ("Bash", "bash", "computer"):
        cmd = str(inp.get("command", "") or inp.get("input", ""))
        # Identify known scripts
        if "validate-dashboard" in cmd or "validate_dashboard" in cmd:
            return "Running dashboard validation"
        if "deploy-dashboard" in cmd or "deploy_dashboard" in cmd:
            return "Deploying dashboard to Splunk"
        if "npm run build" in cmd:
            return "Building production assets"
        if "apply-theme" in cmd:
            return "Applying theme"
        # Subprocess patterns — hide raw invocations (COM-01)
        stripped = cmd.strip()
        for pattern, label in _SUBPROCESS_PATTERNS:
            if pattern.match(stripped):
                return label
        # Generic: show first meaningful part of command
        clean = cmd.strip().split("\n")[0][:80]
        return f"Running: {clean}" if clean else "Running command"

    if tool_name == "Agent":
        agent_type = inp.get("subagent_type", inp.get("description", ""))
        return f"Launching {agent_type}" if agent_type else "Launching sub-agent"

    if tool_name in ("Grep", "Glob"):
        pattern = inp.get("pattern", "")
        return f"Searching: {pattern[:60]}" if pattern else "Searching files"

    if tool_name == "WebFetch":
        url = inp.get("url", "")
        return f"Fetching {url[:60]}" if url else "Fetching URL"

    # MCP tools (Splunk queries etc.)
    if tool_name.startswith("mcp__splunk"):
        query_str = inp.get("query", "")
        if query_str:
            return f"Splunk query: {query_str[:70]}"
        return f"Splunk: {tool_name.split('__')[-1]}"

    # Fallback — tool name only
    return tool_name


# ── Enums ────────────────────────────────────────────────────────────────────

class WorkflowStatus(str, Enum):
    """Status of a workflow session."""

    RUNNING = "running"
    PAUSED_FOR_QUESTION = "paused"
    COMPLETE = "complete"
    ERROR = "error"
    CANCELLED = "cancelled"


# ── SessionInfo ──────────────────────────────────────────────────────────────

@dataclass
class SessionInfo:
    """Holds all per-session state for one running workflow.

    Created on POST /ui/run, destroyed on completion / abort / error.
    """

    session_id: str
    command: str            # e.g. "dash:studio:create"
    arguments: str          # raw argument string from user
    started_at: datetime
    status: WorkflowStatus = WorkflowStatus.RUNNING
    sdk_task: asyncio.Task | None = None          # replaces process
    client: ClaudeSDKClient | None = None         # SDK client for interrupt
    event_queue: asyncio.Queue = field(default_factory=asyncio.Queue)  # type: ignore[type-arg]
    event_buffer: deque = field(default_factory=lambda: deque(maxlen=500))
    event_counter: int = 0
    # Q&A gate — cleared by session, set when answer arrives
    qa_event: asyncio.Event = field(default_factory=asyncio.Event)
    qa_future: asyncio.Future | None = None       # for canUseTool Q&A gate (Plan 02 uses this)
    pending_question: dict | None = None          # AskUserQuestion payload awaiting answer
    finished_at: datetime | None = None
    output_files: list[str] = field(default_factory=list)
    error_message: str | None = None
    current_step: str | None = None               # current pipeline stage name
    splunk_user: str = ""                         # D-36: Splunk user identity for audit trail


# ── SSE helpers ──────────────────────────────────────────────────────────────

def format_sse(event: dict) -> str:
    """Format an event dict as an RFC 8895 Server-Sent Event string.

    Args:
        event: Dict with at minimum ``id``, ``type``, and additional payload keys.

    Returns:
        Multi-line string ending with double newline for SSE framing.

    Example::

        format_sse({"id": 1, "type": "heartbeat", "ts": 0})
        # -> "id: 1\\nevent: heartbeat\\ndata: {json}\\n\\n"
    """
    event_id = event.get("id", "")
    event_type = event.get("type", "message")
    data = json.dumps(event)
    return f"id: {event_id}\nevent: {event_type}\ndata: {data}\n\n"


# ── Event queue helpers ──────────────────────────────────────────────────────

async def _enqueue_event(session: SessionInfo, event_type: str, payload: dict) -> None:
    """Increment counter, build event dict, append to buffer and put in queue.

    Args:
        session:    The active SessionInfo.
        event_type: One of: progress, question, tool_use, heartbeat, complete, error.
        payload:    Type-specific fields merged into the event dict.
    """
    session.event_counter += 1
    event = {
        "id": session.event_counter,
        "type": event_type,
        "session_id": session.session_id,
        "ts": time.time(),
        **payload,
    }
    session.event_buffer.append(event)
    await session.event_queue.put(event)

    # D-33: Dual-write to HEC alongside SSE queue (VERB-01: configurable)
    if _hec_writer is not None and get_settings().gateway.hec_verbose:
        now = datetime.now(timezone.utc)
        duration_ms = int((now - session.started_at).total_seconds() * 1000)
        hec_event = {
            "event": {
                "session_id": session.session_id,
                "agent_name": session.command,
                "step_name": session.current_step or "unknown",
                "status": session.status.value,
                "timestamp": now.isoformat(),
                "duration_ms": duration_ms,
                "event_type": event_type,
                "splunk_user": session.splunk_user,
                **payload,
            },
            "source": "ninja:gateway",
            "sourcetype": "ninja:activity",
        }
        try:
            await _hec_writer._post(json.dumps(hec_event))
        except Exception:
            logger.debug("HEC dual-write failed for event %d — continuing", event["id"])


# ── Build output SSE emission (D-04, Phase 53) ──────────────────────────────

async def _emit_build_output(
    session: SessionInfo,
    xml_path_relative: str,
    project_root: str,
) -> None:
    """Emit build output XML via SSE for React to deploy (D-04).

    Reads the XML file from the gateway filesystem and sends its content
    as a build_output SSE event. The React app receives this event and
    deploys the XML to Splunk via direct REST call using session auth.

    Replaces _auto_deploy_to_splunk (D-05) — the gateway no longer calls
    Splunk REST API directly.

    Args:
        session:           The active SessionInfo.
        xml_path_relative: Relative path like "projects/Ninja_Lab/dashboards/my-dash--theme--v1.xml".
        project_root:      Absolute path to the project root.
    """
    try:
        full_path = pathlib.Path(project_root) / xml_path_relative
        if not full_path.exists():
            logger.warning("Build output: XML file not found: %s", full_path)
            return

        xml_content = full_path.read_text(encoding="utf-8")
        view_name = full_path.stem

        # Also read JSON companion if it exists (React may need it for metadata)
        json_path = full_path.with_suffix(".json")
        json_content: str | None = None
        if json_path.exists():
            try:
                json_content = json_path.read_text(encoding="utf-8")
            except Exception:
                pass

        await _enqueue_event(session, "build_output", {
            "file_path": xml_path_relative,
            "file_type": "xml",
            "content": xml_content,
            "view_name": view_name,
            "app": "Splunk_Ninja",
            "json_content": json_content,
        })
    except Exception:
        logger.warning("Build output emission failed for %s", xml_path_relative, exc_info=True)


# ── System prompt resolver ────────────────────────────────────────────────────

def _resolve_system_prompt(command: str, project_root: str) -> str:
    """Load the agent/command markdown file as a system prompt.

    Maps command names like 'dash:studio:create' to
    '.claude/commands/dash/studio/create.md'. Falls back to agent files
    in '.claude/agents/' if command file not found.

    Returns the file content as a string, or empty string if not found.
    """
    root = pathlib.Path(project_root)
    # Try command file first: dash:studio:create -> .claude/commands/dash/studio/create.md
    parts = command.replace(":", "/")
    cmd_path = root / ".claude" / "commands" / f"{parts}.md"
    if cmd_path.is_file():
        logger.debug("System prompt from command: %s", cmd_path)
        return cmd_path.read_text(encoding="utf-8")

    # Fallback: try agents directory for matching name
    agents_dir = root / ".claude" / "agents"
    if agents_dir.is_dir():
        for md_file in agents_dir.glob("*.md"):
            if command.split(":")[-1] in md_file.stem:
                logger.debug("System prompt from agent: %s", md_file)
                return md_file.read_text(encoding="utf-8")

    logger.warning("No system prompt found for command: %s", command)
    return ""


# ── SDK message router ────────────────────────────────────────────────────────

async def _route_sdk_message(message: Any, session: SessionInfo, project_root: str = "") -> None:
    """Route one typed SDK message to the appropriate SSE event.

    Handles:
      - AssistantMessage → iterate content blocks (TextBlock, ToolUseBlock)
      - UserMessage → skip (tool results flowing back)
      - ResultMessage → complete or error event + auto-deploy XML files
      - StreamEvent → skip (low-level transport events)
    """
    if isinstance(message, AssistantMessage):
        for block in message.content:
            if isinstance(block, TextBlock):
                text_content = block.text
                # Detect pipeline stage keywords
                text_lower = text_content.lower()
                for step in PIPELINE_STEPS:
                    if step.lower() in text_lower:
                        session.current_step = step
                        break
                for display_name, canonical in SUBAGENT_TO_STEP.items():
                    if display_name.lower() in text_lower:
                        session.current_step = canonical
                        break
                await _enqueue_event(
                    session,
                    "progress",
                    {"step": session.current_step, "message": text_content},
                )

            elif isinstance(block, ToolUseBlock):
                tool_name = block.name
                tool_id = block.id
                tool_input = block.input if hasattr(block, "input") else {}

                # Step detection from tool input fields (case-insensitive)
                for field_name in ("subagent_type", "agent_type", "command_name", "name", "description"):
                    candidate = tool_input.get(field_name, "") if isinstance(tool_input, dict) else ""
                    if candidate in SUBAGENT_TO_STEP:
                        session.current_step = SUBAGENT_TO_STEP[candidate]
                        break
                    # Case-insensitive fallback
                    for key, step in SUBAGENT_TO_STEP.items():
                        if key.lower() == candidate.lower() and candidate:
                            session.current_step = step
                            break
                if tool_name in SUBAGENT_TO_STEP:
                    session.current_step = SUBAGENT_TO_STEP[tool_name]
                # Also check the prompt/description field for agent name mentions
                if tool_name == "Agent" and session.current_step is None:
                    prompt_text = str(tool_input.get("prompt", "")) if isinstance(tool_input, dict) else ""
                    for key, step in SUBAGENT_TO_STEP.items():
                        if key.lower() in prompt_text.lower():
                            session.current_step = step
                            break

                # Script-based step detection for Bash calls
                if tool_name in ("Bash", "bash", "computer"):
                    cmd = str(tool_input.get("command", "") if isinstance(tool_input, dict) else "")
                    for script_pattern, step_name in SCRIPT_TO_STEP.items():
                        if script_pattern in cmd:
                            session.current_step = step_name
                            break

                # AskUserQuestion is handled by canUseTool callback — skip tool_use event
                if tool_name == "AskUserQuestion":
                    continue

                meaningful = _is_meaningful_tool(tool_name, tool_input)
                await _enqueue_event(
                    session,
                    "tool_use",
                    {
                        "step": session.current_step,
                        "tool": tool_name,
                        "input": str(tool_input)[:200],
                        "message": _format_tool_message(tool_name, tool_input),
                        "level": "action" if meaningful else "detail",
                    },
                )

            elif isinstance(block, ThinkingBlock):
                # MSG-01: Log extended reasoning to HEC (previously discarded)
                _hec_write_message(session, "thinking", {
                    "thinking_preview": block.thinking[:500],
                    "thinking_length": len(block.thinking),
                })

            elif isinstance(block, ToolResultBlock):
                # MSG-02: Log tool results flowing back to Claude (previously discarded)
                content_str = str(block.content) if block.content is not None else ""
                _hec_write_message(session, "tool_result", {
                    "tool_use_id": block.tool_use_id,
                    "result_preview": content_str[:500],
                    "result_size": len(content_str),
                    "is_error": bool(block.is_error),
                })

    elif isinstance(message, ResultMessage):
        # Extract LLM usage metrics
        usage = message.usage or {}
        now = datetime.now(timezone.utc)
        duration_ms = message.duration_ms or int((now - session.started_at).total_seconds() * 1000)

        # Resolve model name from model_usage dict
        model_name = "unknown"
        if message.model_usage and isinstance(message.model_usage, dict):
            # model_usage may be {"model_name": {...}} or {"model": "name"}
            for key, val in message.model_usage.items():
                if isinstance(val, dict) and "input_tokens" in val:
                    model_name = key  # The key IS the model name
                    break
                elif key == "model" and isinstance(val, str):
                    model_name = val
                    break

        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)
        cost_usd = message.total_cost_usd or 0

        # Store usage on session for the complete event
        session._usage = {
            "model": model_name,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": round(cost_usd, 4),
            "duration_ms": duration_ms,
        }

        # HEC dual-write LLM usage (VERB-01: configurable)
        if _hec_writer is not None and get_settings().gateway.hec_verbose:
            llm_event = {
                "event": {
                    "session_id": session.session_id,
                    "agent_name": session.command,
                    "event_type": "llm_usage",
                    "model": model_name,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost_usd": cost_usd,
                    "latency_ms": duration_ms,
                    "splunk_user": session.splunk_user,
                    "timestamp": now.isoformat(),
                },
                "source": "ninja:gateway",
                "sourcetype": "ninja:activity",
            }
            try:
                await _hec_writer._post(json.dumps(llm_event))
            except Exception:
                logger.debug("HEC LLM metric write failed — continuing")

        # MSG-05: Enhanced result telemetry to ninja:agent:message
        _hec_write_message(session, "result", {
            "is_error": message.is_error,
            "num_turns": message.num_turns,
            "stop_reason": message.stop_reason,
            "total_cost_usd": message.total_cost_usd or 0,
            "duration_ms": duration_ms,
            "duration_api_ms": getattr(message, "duration_api_ms", 0) or 0,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "model": model_name,
            "permission_denials": message.permission_denials or [],
            "errors": message.errors or [],
        })

        if message.is_error:
            error_msg = message.result or "Unknown error"
            session.status = WorkflowStatus.ERROR
            session.error_message = error_msg

            # SYNC-02: even on error, extract any XML files that were written and
            # emit them via SSE for React to deploy — then include output_files in
            # the error event so the frontend refreshes the builds list (Pitfall 7
            # in 43-RESEARCH.md). A partial build with valid XML should still land
            # in Splunk + the list.
            error_text = message.result or ""
            partial_files = _FILE_PATH_RE.findall(error_text)
            session.output_files = partial_files
            if project_root and partial_files:
                partial_xml_files = [f for f in partial_files if f.endswith(".xml")]
                for xml_file in partial_xml_files:
                    await _emit_build_output(session, xml_file, project_root)

            await _enqueue_event(session, "error", {
                "message": error_msg,
                "step": session.current_step,
                "output_files": partial_files,
            })
        else:
            result_text = message.result or ""
            session.output_files = _FILE_PATH_RE.findall(result_text)

            # BLD-08: Filesystem fallback — if regex didn't find output files but
            # we know the expected output location, scan disk. This handles cases
            # where the agent's final text doesn't mention file paths verbatim.
            if not session.output_files and project_root and session.command == "dash:studio:create":
                session.output_files = _scan_for_recent_outputs(session, project_root)

            logger.info(
                "Session %s complete — output_files=%s (regex=%d, result_text_len=%d)",
                session.session_id,
                session.output_files,
                len(_FILE_PATH_RE.findall(result_text)),
                len(result_text),
            )

            # Emit build_output SSE events for React to deploy (D-04, Phase 53)
            if project_root:
                xml_files = [f for f in session.output_files if f.endswith(".xml")]
                for xml_file in xml_files:
                    await _emit_build_output(session, xml_file, project_root)

            # BLD-09: Write build record to KV Store server-side. Bypasses
            # frontend CSRF/proxy issues that made client-side writes unreliable.
            if session.output_files and session.command == "dash:studio:create":
                await _save_build_record(session)

            session.status = WorkflowStatus.COMPLETE
            await _enqueue_event(
                session,
                "complete",
                {
                    "output_files": session.output_files,
                    "result": result_text,
                    "step": session.current_step,
                    "usage": getattr(session, '_usage', None),
                },
            )

    # MSG-03: Task messages — check subclasses BEFORE SystemMessage catch-all
    elif isinstance(message, TaskStartedMessage):
        # Sub-agent spawn event
        _hec_write_message(session, "task_started", {
            "task_id": message.task_id,
            "description": message.description,
            "task_type": message.task_type,
            "tool_use_id": message.tool_use_id,
        })

    elif isinstance(message, TaskProgressMessage):
        # Sub-agent heartbeat — HEC + SSE for Phase 42 UI
        usage = message.usage or {}
        _hec_write_message(session, "task_progress", {
            "task_id": message.task_id,
            "description": message.description,
            "last_tool_name": message.last_tool_name,
            "input_tokens": usage.get("total_tokens", 0) if isinstance(usage, dict) else getattr(usage, "total_tokens", 0),
            "tool_uses": usage.get("tool_uses", 0) if isinstance(usage, dict) else getattr(usage, "tool_uses", 0),
            "duration_ms_task": usage.get("duration_ms", 0) if isinstance(usage, dict) else getattr(usage, "duration_ms", 0),
        })
        # SSE emission so UI can show sub-agent activity (Phase 42 consumes this)
        await _enqueue_event(session, "subagent_progress", {
            "step": session.current_step,
            "last_tool_name": message.last_tool_name or "unknown",
            "description": message.description,
            "task_id": message.task_id,
        })

    elif isinstance(message, TaskNotificationMessage):
        # Sub-agent completion/failure
        usage = message.usage or {}
        _hec_write_message(session, "task_notification", {
            "task_id": message.task_id,
            "task_status": message.status,
            "task_summary": message.summary,
            "output_file": message.output_file,
            "input_tokens": usage.get("total_tokens", 0) if isinstance(usage, dict) else getattr(usage, "total_tokens", 0),
            "tool_uses": usage.get("tool_uses", 0) if isinstance(usage, dict) else getattr(usage, "tool_uses", 0),
        })

    elif isinstance(message, SystemMessage):
        # Catch-all for unrecognized SystemMessage subtypes (future-proof)
        _hec_write_message(session, "system_%s" % message.subtype, {
            "data": str(message.data)[:500],
        })

    elif isinstance(message, RateLimitEvent):
        # MSG-04: Rate limit state changes
        info = message.rate_limit_info
        _hec_write_message(session, "rate_limit", {
            "status": info.status,
            "utilization": info.utilization,
            "resets_at": info.resets_at,
            "rate_limit_type": info.rate_limit_type,
            "overage_status": info.overage_status,
        })

    elif isinstance(message, UserMessage):
        # MSG-02: UserMessage carries ToolResultBlock content flowing back to Claude
        if hasattr(message, "content") and message.content:
            for block in message.content:
                if isinstance(block, ToolResultBlock):
                    content_str = str(block.content) if block.content is not None else ""
                    _hec_write_message(session, "tool_result", {
                        "tool_use_id": block.tool_use_id,
                        "result_preview": content_str[:500],
                        "result_size": len(content_str),
                        "is_error": bool(block.is_error),
                    })

    # StreamEvent is silently skipped — low-level transport events


# ── canUseTool factory ────────────────────────────────────────────────────────

def _make_can_use_tool(session: SessionInfo):
    """Create a canUseTool callback bound to a specific session.

    When the SDK calls a tool named 'AskUserQuestion', this callback:
    1. Emits a 'question' SSE event with the questions payload
    2. Sets session status to PAUSED_FOR_QUESTION
    3. Creates an asyncio.Future and awaits it (blocking the SDK)
    4. Returns PermissionResultAllow when inject_answer resolves the Future

    For all other tools, returns PermissionResultAllow immediately.
    """
    async def can_use_tool(
        tool_name: str,
        tool_input: dict,
        context: ToolPermissionContext,
    ) -> PermissionResultAllow | PermissionResultDeny:
        if tool_name != "AskUserQuestion":
            return PermissionResultAllow()

        # Extract question data from tool input
        tool_use_id = context.tool_use_id or ""
        questions = tool_input.get("questions", [])

        # Suspend: set session to paused and create a Future for the answer
        session.status = WorkflowStatus.PAUSED_FOR_QUESTION
        session.pending_question = {
            "tool_use_id": tool_use_id,
            "questions": questions,
        }

        # Create a new Future for this Q&A exchange
        loop = asyncio.get_running_loop()
        session.qa_future = loop.create_future()

        # Emit question event to SSE stream
        await _enqueue_event(
            session,
            "question",
            {
                "tool_use_id": tool_use_id,
                "questions": questions,
            },
        )

        logger.info(
            "Session %s: AskUserQuestion — waiting for answer (tool_use_id=%s)",
            session.session_id, tool_use_id,
        )

        # Block until inject_answer resolves the Future
        answer = await session.qa_future

        logger.info(
            "Session %s: answer received, resuming SDK (tool_use_id=%s)",
            session.session_id, tool_use_id,
        )

        # Resume: allow the tool to proceed (SDK will use the answer)
        return PermissionResultAllow()

    return can_use_tool


# ── SDK hook factory (COM-02) ────────────────────────────────────────────────

def _make_hooks(session: SessionInfo) -> dict:
    """Create SDK hook callbacks bound to a specific session (COM-02, HOOK-01/02/03).

    Returns a hooks dict for ClaudeAgentOptions.hooks with all 9 SDK hooks:
    - PreToolUse:         records tool start time (HOOK-02)
    - PostToolUse:        computes tool_duration_ms via tool_use_id pairing (HOOK-02)
    - PostToolUseFailure: computes tool_duration_ms + captures error (HOOK-02)
    - SubagentStart:      emits agent_start SSE + records step start time (HOOK-03)
    - SubagentStop:       emits agent_complete SSE + computes step_duration_ms (HOOK-03)
    - PreCompact:         logs context compaction trigger
    - Stop:               logs session stop intent
    - Notification:       logs CLI notifications
    - UserPromptSubmit:   logs initial prompt (truncated)

    Each hook writes a structured event to HEC as sourcetype="ninja:agent:hook"
    via _hec_write_hook (fire-and-forget, never blocks SSE delivery).

    Hooks are supplementary to keyword heuristics in _route_sdk_message.
    SubagentStop may not fire on abnormal exit -- frontend terminal cleanup
    handles that case.
    """

    # Per-tool timing tracker (HOOK-02) -- keyed by tool_use_id
    tool_start_times: dict[str, float] = {}
    # Per-subagent timing tracker (HOOK-03) -- keyed by agent_id
    subagent_start_times: dict[str, float] = {}

    # ── Tool hooks (HOOK-02) ─────────────────────────────────────────────

    async def on_pre_tool_use(input_data, tool_use_id, context):
        tid = input_data.get("tool_use_id", "") or (tool_use_id or "")
        tool_name = input_data.get("tool_name", "unknown")
        tool_input = input_data.get("tool_input", "")

        # Record start time for duration calculation
        if tid:
            tool_start_times[tid] = time.time()

        _hec_write_hook(session, "pre_tool_use", {
            "tool_name": tool_name,
            "tool_use_id": tid,
            "tool_input_preview": str(tool_input)[:500],
            "tool_input_size": len(str(tool_input)),
            "agent_id": input_data.get("agent_id"),
            "agent_type": input_data.get("agent_type"),
        })
        return {}

    async def on_post_tool_use(input_data, tool_use_id, context):
        tid = input_data.get("tool_use_id", "") or (tool_use_id or "")
        tool_name = input_data.get("tool_name", "unknown")
        tool_response = str(input_data.get("tool_response", ""))

        # Compute duration by pairing with pre_tool_use
        start = tool_start_times.pop(tid, None) if tid else None
        tool_duration_ms = int((time.time() - start) * 1000) if start else None

        _hec_write_hook(session, "post_tool_use", {
            "tool_name": tool_name,
            "tool_use_id": tid,
            "tool_response_preview": tool_response[:500],
            "tool_response_size": len(tool_response),
            "tool_duration_ms": tool_duration_ms,
            "agent_id": input_data.get("agent_id"),
            "agent_type": input_data.get("agent_type"),
        })
        return {}

    async def on_post_tool_failure(input_data, tool_use_id, context):
        tid = input_data.get("tool_use_id", "") or (tool_use_id or "")
        tool_name = input_data.get("tool_name", "unknown")

        # Compute duration by pairing with pre_tool_use
        start = tool_start_times.pop(tid, None) if tid else None
        tool_duration_ms = int((time.time() - start) * 1000) if start else None

        _hec_write_hook(session, "post_tool_failure", {
            "tool_name": tool_name,
            "tool_use_id": tid,
            "error": input_data.get("error", ""),
            "is_interrupt": input_data.get("is_interrupt", False),
            "tool_duration_ms": tool_duration_ms,
            "agent_id": input_data.get("agent_id"),
            "agent_type": input_data.get("agent_type"),
        })
        return {}

    # ── Subagent hooks (HOOK-03) ─────────────────────────────────────────

    async def on_subagent_start(input_data, tool_use_id, context):
        agent_type = input_data.get("agent_type", "unknown")
        agent_id = input_data.get("agent_id", "")
        # Map agent_type to pipeline step name
        step = SUBAGENT_TO_STEP.get(agent_type)
        # Case-insensitive fallback
        if not step:
            for key, val in SUBAGENT_TO_STEP.items():
                if key.lower() == agent_type.lower():
                    step = val
                    break
        if step:
            session.current_step = step
        logger.info(
            "Session %s: SubagentStart hook — agent_type=%s, step=%s",
            session.session_id, agent_type, step or "unmapped",
        )

        # Existing SSE emission (Phase 37) -- preserved unchanged
        await _enqueue_event(session, "agent_start", {
            "step": step or agent_type,
            "agent": agent_type,
        })

        # Record start time for step duration calculation (HOOK-03)
        if agent_id:
            subagent_start_times[agent_id] = time.time()

        # HEC telemetry write (Phase 38)
        _hec_write_hook(session, "subagent_start", {
            "subagent_id": agent_id,
            "subagent_type": agent_type,
            "pipeline_step": step or agent_type,
        })
        return {}

    async def on_subagent_stop(input_data, tool_use_id, context):
        agent_type = input_data.get("agent_type", "unknown")
        agent_id = input_data.get("agent_id", "")
        step = SUBAGENT_TO_STEP.get(agent_type)
        if not step:
            for key, val in SUBAGENT_TO_STEP.items():
                if key.lower() == agent_type.lower():
                    step = val
                    break
        logger.info(
            "Session %s: SubagentStop hook — agent_type=%s, step=%s",
            session.session_id, agent_type, step or "unmapped",
        )

        # Existing SSE emission (Phase 37) -- preserved unchanged
        await _enqueue_event(session, "agent_complete", {
            "step": step or agent_type,
            "agent": agent_type,
            "is_error": False,
        })

        # Compute step duration by pairing with subagent_start (HOOK-03)
        start = subagent_start_times.pop(agent_id, None) if agent_id else None
        step_duration_ms = int((time.time() - start) * 1000) if start else None

        # HEC telemetry write (Phase 38)
        _hec_write_hook(session, "subagent_stop", {
            "subagent_id": agent_id,
            "subagent_type": agent_type,
            "pipeline_step": step or agent_type,
            "subagent_transcript_path": input_data.get("agent_transcript_path", ""),
            "step_duration_ms": step_duration_ms,
        })
        return {}

    # ── Lifecycle hooks ──────────────────────────────────────────────────

    async def on_pre_compact(input_data, tool_use_id, context):
        _hec_write_hook(session, "pre_compact", {
            "trigger": input_data.get("trigger"),
            "custom_instructions": input_data.get("custom_instructions"),
        })
        return {}

    async def on_stop(input_data, tool_use_id, context):
        _hec_write_hook(session, "stop", {
            "stop_hook_active": input_data.get("stop_hook_active"),
        })
        return {}

    async def on_notification(input_data, tool_use_id, context):
        _hec_write_hook(session, "notification", {
            "notification_type": input_data.get("notification_type", ""),
            "title": input_data.get("title"),
            "message": input_data.get("message", ""),
        })
        return {}

    async def on_user_prompt_submit(input_data, tool_use_id, context):
        prompt = input_data.get("prompt", "")
        _hec_write_hook(session, "user_prompt_submit", {
            "prompt_preview": prompt[:500],
            "prompt_length": len(prompt),
        })
        return {}

    return {
        "PreToolUse":         [HookMatcher(matcher=None, hooks=[on_pre_tool_use])],
        "PostToolUse":        [HookMatcher(matcher=None, hooks=[on_post_tool_use])],
        "PostToolUseFailure": [HookMatcher(matcher=None, hooks=[on_post_tool_failure])],
        "SubagentStart":      [HookMatcher(matcher=None, hooks=[on_subagent_start])],
        "SubagentStop":       [HookMatcher(matcher=None, hooks=[on_subagent_stop])],
        "PreCompact":         [HookMatcher(matcher=None, hooks=[on_pre_compact])],
        "Stop":               [HookMatcher(matcher=None, hooks=[on_stop])],
        "Notification":       [HookMatcher(matcher=None, hooks=[on_notification])],
        "UserPromptSubmit":   [HookMatcher(matcher=None, hooks=[on_user_prompt_submit])],
    }


# ── Agent task ────────────────────────────────────────────────────────────────

async def _run_agent_task(session: SessionInfo, project_root: str) -> None:
    """Core SDK lifecycle for one workflow session.

    Creates a ClaudeSDKClient, sends the prompt via query(), iterates
    receive_response() messages, and routes each typed SDK message to the
    SSE event system via _route_sdk_message.

    Args:
        session:      The active SessionInfo for this run.
        project_root: Working directory for the SDK client (project root).
    """
    prompt = f"/{session.command} {session.arguments}"
    system_prompt = _resolve_system_prompt(session.command, project_root)

    can_use_tool_cb = _make_can_use_tool(session)
    hooks = _make_hooks(session)

    import shutil
    system_cli = shutil.which("claude")

    sdk_env = _fresh_apple_env()

    options = ClaudeAgentOptions(
        cli_path=system_cli or None,
        system_prompt=system_prompt if system_prompt else None,
        setting_sources=["project"],
        permission_mode="bypassPermissions",
        cwd=project_root,
        can_use_tool=can_use_tool_cb,
        hooks=hooks,
        env=sdk_env,
    )

    try:
        async with ClaudeSDKClient(options) as client:
            session.client = client
            # query() sends the prompt (returns None — it just writes the message)
            await client.query(prompt)
            # receive_response() iterates typed messages until ResultMessage terminates the stream
            async for message in client.receive_response():
                await _route_sdk_message(message, session, project_root=project_root)

        # If we exited the loop without a terminal status, mark error
        if session.status == WorkflowStatus.RUNNING:
            session.status = WorkflowStatus.ERROR
            session.error_message = "Agent SDK session ended without result"
            await _enqueue_event(
                session, "error", {"message": "Agent SDK session ended without result"}
            )

    except Exception as exc:
        logger.exception("Session %s: SDK error in agent task", session.session_id)
        session.status = WorkflowStatus.ERROR
        session.error_message = str(exc)
        await _enqueue_event(session, "error", {"message": str(exc)})

    finally:
        session.client = None
        _cleanup(session)


# ── Cleanup ──────────────────────────────────────────────────────────────────

def _cleanup(session: SessionInfo) -> None:
    """Finalize a session — record finished_at, clean up SDK references."""
    if session.finished_at is None:
        session.finished_at = datetime.now(timezone.utc)
    # SDK client cleanup happens via context manager; just clear reference
    session.client = None


# ── WorkflowSessionManager ───────────────────────────────────────────────────

class WorkflowSessionManager:
    """Manages the lifecycle of a single concurrent workflow session.

    Enforces at most one active session at a time (D-08). The session is
    accessible by session_id until explicitly cleaned up.

    Args:
        project_root: Absolute path to the project root. Passed as ``cwd`` to
                      the SDK client so slash commands resolve correctly.
    """

    def __init__(self, project_root: str) -> None:
        self._project_root = project_root
        self._session: SessionInfo | None = None
        self._lock = asyncio.Lock()

    # ── Queries ──────────────────────────────────────────────────────────────

    def get_session(self, session_id: str) -> SessionInfo | None:
        """Return the session if its ID matches, otherwise None."""
        if self._session and self._session.session_id == session_id:
            return self._session
        return None

    def get_active_session(self) -> SessionInfo | None:
        """Return the session if it is currently RUNNING or PAUSED_FOR_QUESTION."""
        if self._session and self._session.status in (
            WorkflowStatus.RUNNING,
            WorkflowStatus.PAUSED_FOR_QUESTION,
        ):
            return self._session
        return None

    def get_events_after(self, session: SessionInfo, last_id: int) -> list[dict]:
        """Return buffered events with id > last_id for Last-Event-ID reconnect replay (GW-08).

        Args:
            session: The SessionInfo whose buffer to scan.
            last_id: Last event ID the client received (0 = replay all).

        Returns:
            List of event dicts in insertion order.
        """
        return [e for e in session.event_buffer if e["id"] > last_id]

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def create_session(self, command: str, arguments: str, splunk_user: str = "") -> SessionInfo:
        """Create and start a new workflow session.

        Rejects with HTTP 409 if an active session already exists (D-08).

        Args:
            command:     Slash-command name, e.g. ``dash:studio:create``.
            arguments:   Raw argument string typed by the user.
            splunk_user: Splunk user identity for audit trail (D-36).

        Returns:
            The newly created SessionInfo.

        Raises:
            HTTPException(409): If a session is already active.
        """
        from fastapi import HTTPException  # local import avoids top-level fastapi dependency

        async with self._lock:
            active = self.get_active_session()
            if active:
                raise HTTPException(
                    status_code=409,
                    detail=f"Session {active.session_id} is already active. "
                           "Cancel it before starting a new workflow.",
                )

            session = SessionInfo(
                session_id=str(uuid.uuid4()),
                command=command,
                arguments=arguments,
                started_at=datetime.now(timezone.utc),
                splunk_user=splunk_user,
            )
            self._session = session

        # Spawn agent task outside the lock to avoid holding it during SDK initialization
        task = asyncio.create_task(
            _run_agent_task(session, self._project_root),
            name=f"sdk-agent-{session.session_id}",
        )
        session.sdk_task = task
        logger.info(
            "Session %s created — command=%s", session.session_id, command
        )
        return session

    async def cancel_session(self, session_id: str) -> None:
        """Interrupt the active SDK session and enqueue a cancellation error event.

        Args:
            session_id: Must match the currently active session.

        Raises:
            HTTPException(404): If no session with that ID exists.
        """
        from fastapi import HTTPException

        session = self.get_session(session_id)
        if not session:
            raise HTTPException(
                status_code=404, detail=f"Session {session_id} not found"
            )

        # Interrupt SDK client if active
        if session.client:
            try:
                session.client.interrupt()
                # Drain remaining messages to avoid broken pipe
                async for _ in session.client.receive_response():
                    pass
            except Exception:
                logger.debug("SDK interrupt/drain error (ignored)")

        # Cancel the asyncio task if still running
        if session.sdk_task and not session.sdk_task.done():
            session.sdk_task.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(session.sdk_task), timeout=5)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                pass

        session.status = WorkflowStatus.CANCELLED
        await _enqueue_event(session, "error", {"message": "cancelled"})
        _cleanup(session)
        logger.info("Session %s cancelled", session_id)

    async def inject_answer(
        self, session_id: str, tool_use_id: str, answer: str
    ) -> None:
        """Resolve the Q&A Future to resume the canUseTool callback.

        The canUseTool callback is awaiting session.qa_future. Resolving it
        with the answer string unblocks the callback, which returns
        PermissionResultAllow to the SDK, resuming agent execution.

        Args:
            session_id:  Must match the active paused session.
            tool_use_id: ID from the original AskUserQuestion tool_use event.
            answer:      User's answer string.

        Raises:
            HTTPException(404): If session not found.
            HTTPException(409): If session is not paused.
        """
        from fastapi import HTTPException

        session = self.get_session(session_id)
        if not session:
            raise HTTPException(
                status_code=404, detail=f"Session {session_id} not found"
            )
        if session.status != WorkflowStatus.PAUSED_FOR_QUESTION:
            raise HTTPException(
                status_code=409,
                detail=f"Session {session_id} is not waiting for an answer "
                       f"(current status: {session.status.value})",
            )

        # Resolve the Future — this unblocks canUseTool which is awaiting it
        if session.qa_future and not session.qa_future.done():
            session.qa_future.set_result(answer)

        session.pending_question = None
        session.status = WorkflowStatus.RUNNING

        logger.info(
            "Session %s: answer injected for tool_use_id=%s", session_id, tool_use_id
        )
