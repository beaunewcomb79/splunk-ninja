"""
Workflow session manager — manages Agent SDK lifecycle for the UI workflow runner.

Provides:
  WorkflowStatus  — enum of possible session states
  SessionInfo     — dataclass holding per-session state (SDK task, event queue, Q&A gate)
  WorkflowSessionManager — enforces single-session lifecycle, spawns SDK query
  _run_agent_task — core SDK lifecycle (ClaudeSDKClient context manager, session timeout,
                    per-stage watchdog, interrupt+drain cancellation)
  _route_sdk_message — typed SDK message → SSE event routing; emits agent_start,
                       agent_complete, tool_start, tool_end events (structured, SDK-driven)
  _check_stage_timeout — per-stage watchdog (raises TimeoutError if stage exceeds limit)
  _summarize_tool_input — human-readable summary of a tool call input (max 200 chars)
  _enqueue_event  — append to buffer + queue for SSE dispatch
  format_sse      — formats event dict as RFC 8895 SSE text
  PIPELINE_STEPS  — canonical pipeline stage names for step detection
  STAGE_TIMEOUTS  — per-stage timeout values (seconds)
  SESSION_TIMEOUT — overall session timeout (seconds)
"""

from __future__ import annotations

import asyncio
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

if TYPE_CHECKING:
    from src.splunk.hec import HECWriter

logger = logging.getLogger("ninja.ui.session")

# ── HEC dual-write (D-33) ─────────────────────────────────────────────────────

_hec_writer: HECWriter | None = None


def set_hec_writer(hec: HECWriter) -> None:
    """Wire the shared HECWriter instance for dual-write (D-33)."""
    global _hec_writer
    _hec_writer = hec

# ── Constants ────────────────────────────────────────────────────────────────

PIPELINE_STEPS = ["Builder", "Optimizer", "Viz Tuner", "Theme Builder", "Validator", "Deploy"]

# Per-stage execution timeout values (seconds). Longer stages (Builder, Optimizer)
# get more time; fast stages (Validator, Deploy) get tighter limits (SDK-07).
STAGE_TIMEOUTS: dict[str, int] = {
    "Builder":       300,
    "Optimizer":     180,
    "Viz Tuner":     120,
    "Theme Builder": 120,
    "Validator":      60,
    "Deploy":         60,
}
SESSION_TIMEOUT: int = 900  # 15 min overall session timeout

# Regex to extract dashboard file paths from agent result text
_FILE_PATH_RE = re.compile(r"apps/[^\s]+/dashboards/[^\s]+\.(?:json|xml)")


# ── SDK loader helpers ───────────────────────────────────────────────────────

def _load_agent_system_prompt(project_root: str, command: str) -> str:
    """Load the command markdown file as the orchestrator system prompt.

    Maps a command name like ``"dash:studio:create"`` to the corresponding
    command file ``.claude/commands/dash/studio/create.md`` under
    ``project_root`` and returns its full content.

    Command files contain the orchestration instructions that tell the top-level
    Claude instance which subagents to invoke in order.  The full content is
    used (no frontmatter stripping) because command files do not have YAML
    frontmatter.

    Args:
        project_root: Absolute path to the project root.
        command:      Slash-command name, e.g. ``"dash:studio:create"``.

    Returns:
        Full text of the command markdown file.

    Raises:
        FileNotFoundError: If the command file does not exist.
    """
    # Convert "dash:studio:create" → ".claude/commands/dash/studio/create.md"
    rel_path = pathlib.Path(".claude", "commands", *command.split(":")).with_suffix(".md")
    return pathlib.Path(project_root, rel_path).read_text(encoding="utf-8")


def _load_mcp_config(project_root: str) -> dict:
    """Read MCP server configuration from ``.mcp.json`` at the project root.

    Returns the ``mcpServers`` dict from ``.mcp.json``.  Returns an empty dict
    if the file is missing (graceful degradation — agent runs without MCP tools).

    Args:
        project_root: Absolute path to the project root.

    Returns:
        Dict of MCP server name → server config (matching the ``.mcp.json`` schema).
    """
    mcp_path = pathlib.Path(project_root) / ".mcp.json"
    if not mcp_path.exists():
        logger.warning("No .mcp.json found at %s — MCP servers unavailable", project_root)
        return {}
    try:
        data = json.loads(mcp_path.read_text(encoding="utf-8"))
        return data.get("mcpServers", {})
    except Exception as exc:
        logger.warning("Failed to parse .mcp.json: %s — MCP servers unavailable", exc)
        return {}


def _build_sdk_options(project_root: str, command: str, session: "SessionInfo") -> dict:
    """Construct keyword arguments for ``claude_agent_sdk.query()``.

    Loads the orchestrator system prompt from the command markdown file, wires
    MCP servers from ``.mcp.json``, and sets the permission mode, tool list,
    Q&A callback (``can_use_tool``), and the required ``PreToolUse`` dummy hook.

    Args:
        project_root: Absolute path to the project root.
        command:      Slash-command name, e.g. ``"dash:studio:create"``.
        session:      The active SessionInfo — captured by the ``can_use_tool``
                      closure for asyncio.Future-based Q&A suspension (SDK-04).

    Returns:
        Dict suitable for unpacking as ``ClaudeAgentOptions(**options)``.
    """
    from claude_agent_sdk import HookMatcher

    try:
        system_prompt = _load_agent_system_prompt(project_root, command)
    except FileNotFoundError:
        logger.warning("Command file not found for %s — using empty system prompt", command)
        system_prompt = ""

    mcp_servers = _load_mcp_config(project_root)

    return {
        "system_prompt": system_prompt,
        "cwd": project_root,
        "permission_mode": "bypassPermissions",
        "setting_sources": ["project"],
        "allowed_tools": [
            "Bash",
            "Read",
            "Write",
            "Edit",
            "Glob",
            "Grep",
            "WebFetch",
            "Agent",
            "AskUserQuestion",
            "mcp__splunk__*",
            "mcp__splunk-remote__*",
        ],
        "mcp_servers": mcp_servers,
        "can_use_tool": _make_qa_handler(session),
        "hooks": {
            "PreToolUse": [HookMatcher(matcher=None, hooks=[_dummy_hook])],
        },
    }


async def _dummy_hook(input_data: Any, tool_use_id: str | None, context: Any) -> dict:
    """Required SDK workaround — keeps stream open for canUseTool to fire (SDK-05).

    The Agent SDK closes the stream before canUseTool fires unless a PreToolUse
    hook returning ``{"continue_": True}`` is registered.  This is documented SDK
    behaviour, not optional.  See Pitfall 1 in research/PITFALLS.md.

    Signature matches HookMatcher hook contract:
    ``(input_data, tool_use_id_or_None, HookContext) -> Awaitable[dict]``
    """
    return {"continue_": True}


def _make_qa_handler(session: "SessionInfo"):
    """Factory returning the ``can_use_tool`` callback that gates on asyncio.Future.

    The returned callback:
    1. Passes all non-AskUserQuestion tools through immediately (allow).
    2. For AskUserQuestion: stores questions, creates a Future, emits a
       ``question`` SSE event, awaits the Future (blocking SDK execution), then
       returns ``PermissionResultAllow(updated_input={questions, answers})``.

    The Future is resolved by ``WorkflowSessionManager.inject_answer`` when the
    user posts answers to ``POST /ui/answer/{session_id}`` (SDK-04).

    SDK callback signature:
    ``can_use_tool(tool_name: str, tool_input: dict, context: ToolPermissionContext)``

    Args:
        session: The active SessionInfo — captured by closure.

    Returns:
        Async callable matching ``claude_agent_sdk.CanUseTool`` type.
    """
    async def _qa_callback(
        tool_name: str,
        tool_input: dict,
        context: Any,
    ):
        from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

        # Pass all non-Q&A tools through without blocking
        if tool_name != "AskUserQuestion":
            return PermissionResultAllow()

        # Resolve tool_use_id from context (ToolPermissionContext.tool_use_id)
        tool_use_id = getattr(context, "tool_use_id", None) or ""

        # Pause SDK execution for Q&A (SDK-04)
        session.status = WorkflowStatus.PAUSED_FOR_QUESTION
        loop = asyncio.get_event_loop()
        session.qa_future = loop.create_future()
        session.pending_question = {
            "tool_use_id": tool_use_id,
            "questions": tool_input.get("questions", []),
        }

        # Emit question event to SSE stream so the React UI can display it
        await _enqueue_event(
            session,
            "question",
            {
                "tool_use_id": tool_use_id,
                "questions": tool_input.get("questions", []),
            },
        )

        # Block SDK execution until inject_answer resolves the Future
        try:
            answers = await session.qa_future
        except asyncio.CancelledError:
            # Session was cancelled while waiting — deny and propagate
            logger.info("Session %s: Q&A future cancelled", session.session_id)
            return PermissionResultDeny(message="Session cancelled")

        # Resume and clear Q&A state (pending_question cleared here, not in inject_answer)
        session.status = WorkflowStatus.RUNNING
        session.pending_question = None

        return PermissionResultAllow(updated_input={
            "questions": tool_input.get("questions", []),
            "answers": answers,
        })

    return _qa_callback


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
    sdk_task: asyncio.Task | None = None        # asyncio task handle for cancellation
    pending_tools: dict = field(default_factory=dict)   # tool_use_id -> tool_name
    active_agents: dict = field(default_factory=dict)   # tool_use_id -> agent display name
    tool_start_times: dict = field(default_factory=dict)  # tool_use_id -> time.monotonic() for duration
    event_queue: asyncio.Queue = field(default_factory=asyncio.Queue)  # type: ignore[type-arg]
    event_buffer: deque = field(default_factory=lambda: deque(maxlen=500))
    event_counter: int = 0
    # Q&A gate — Future resolved with answers dict by inject_answer (SDK-04)
    qa_future: asyncio.Future | None = None
    pending_question: dict | None = None    # AskUserQuestion payload awaiting answer
    finished_at: datetime | None = None
    output_files: list[str] = field(default_factory=list)
    error_message: str | None = None
    current_step: str | None = None         # current pipeline stage name
    splunk_user: str = ""                   # D-36: Splunk user identity for audit trail
    client: Any | None = None              # ClaudeSDKClient instance for interrupt+drain (SDK-08)
    stage_started_at: float | None = None  # monotonic time when current stage started (SDK-07)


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

    # D-33: Dual-write to HEC alongside SSE queue
    if _hec_writer is not None:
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


# ── Tool input summariser ─────────────────────────────────────────────────────

def _summarize_tool_input(tool_name: str, tool_input: dict) -> str:
    """Return a human-readable summary of a tool call input (max 200 chars).

    Used to populate the ``input`` field of ``tool_start`` SSE events so the
    React UI can display meaningful labels without exposing full payloads.

    T-25-01: All outputs are truncated to 200 chars to prevent accidental
    secret exposure via SSE (file paths and commands only, no secret values).

    Args:
        tool_name:  The tool name string from the SDK ToolUseBlock.
        tool_input: The tool input dict from the SDK ToolUseBlock.

    Returns:
        Human-readable summary string, at most 200 characters.
    """
    if tool_name in ("Read", "Write", "Edit"):
        return str(tool_input.get("file_path", ""))[:200]
    if tool_name == "Bash":
        return str(tool_input.get("command", ""))[:200]
    if tool_name == "Grep":
        return f"pattern={tool_input.get('pattern', '')} path={tool_input.get('path', '')}"[:200]
    if tool_name == "Glob":
        return f"pattern={tool_input.get('pattern', '')}"[:200]
    if tool_name == "WebFetch":
        return str(tool_input.get("url", ""))[:200]
    if tool_name.startswith("mcp__splunk"):
        query = tool_input.get("search_query", tool_input.get("query", ""))
        return str(query)[:200]
    return str(tool_input)[:200]


# ── SDK message routing ──────────────────────────────────────────────────────

async def _route_sdk_message(message: Any, session: SessionInfo) -> None:
    """Route one typed SDK message object to the appropriate SSE event type.

    Uses duck-typing / hasattr checks rather than hard isinstance checks so
    the code is resilient across SDK minor versions.

    Handles:
      - AssistantMessage with TextBlock    → progress event
      - AssistantMessage with ToolUseBlock (Agent)  → agent_start event
      - AssistantMessage with ToolUseBlock (other)  → tool_start event
      - UserMessage with ToolResultBlock   → agent_complete or tool_end event
      - ResultMessage                      → complete or error event + HEC llm_usage

    Step transitions are driven exclusively by Agent tool dispatch tracking
    (active_agents dict) — no keyword scanning of freeform text.

    Args:
        message: A typed SDK message object from the ``query()`` async generator.
        session: The active SessionInfo.
    """
    # ── AssistantMessage ──────────────────────────────────────────────────────
    if hasattr(message, "content") and hasattr(message, "model"):
        content = message.content if isinstance(message.content, list) else []

        for block in content:
            # ── TextBlock ─────────────────────────────────────────────────────
            if hasattr(block, "text") and not hasattr(block, "name"):
                await _enqueue_event(
                    session,
                    "progress",
                    {"step": session.current_step, "message": block.text},
                )

            # ── ToolUseBlock ──────────────────────────────────────────────────
            elif hasattr(block, "name") and hasattr(block, "id") and hasattr(block, "input"):
                tool_name = block.name
                tool_id = block.id
                tool_input = block.input if isinstance(block.input, dict) else {}

                if tool_name == "Agent":
                    # Subagent dispatch — derive step from structured Agent tool input
                    agent_name = (
                        tool_input.get("agent_name")
                        or tool_input.get("name")
                        or tool_input.get("subagent_type")
                        or tool_input.get("description")
                        or ""
                    )
                    # Map agent display name to canonical pipeline step via substring match
                    # on structured input (not freeform text — not a heuristic)
                    agent_lower = agent_name.lower()
                    canonical_step = None
                    for step in PIPELINE_STEPS:
                        if step.lower() in agent_lower:
                            canonical_step = step
                            break
                    if canonical_step:
                        session.current_step = canonical_step
                        logger.debug(
                            "Step set via Agent dispatch: %s (agent=%s)",
                            session.current_step, agent_name,
                        )
                    # Reset per-stage watchdog timer on each new subagent dispatch (SDK-07)
                    session.stage_started_at = time.monotonic()
                    session.active_agents[tool_id] = agent_name or tool_id
                    await _enqueue_event(
                        session,
                        "agent_start",
                        {
                            "step": session.current_step,
                            "agent": agent_name,
                            "tool_use_id": tool_id,
                        },
                    )

                else:
                    # All non-Agent tools: track and emit tool_start
                    session.pending_tools[tool_id] = tool_name
                    session.tool_start_times[tool_id] = time.monotonic()
                    await _enqueue_event(
                        session,
                        "tool_start",
                        {
                            "step": session.current_step,
                            "tool": tool_name,
                            "tool_use_id": tool_id,
                            "input": _summarize_tool_input(tool_name, tool_input),
                        },
                    )

    # ── UserMessage (ToolResultBlocks) ────────────────────────────────────────
    elif hasattr(message, "content") and not hasattr(message, "model"):
        content = message.content if isinstance(message.content, list) else []
        for block in content:
            if hasattr(block, "tool_use_id"):
                tid = block.tool_use_id
                is_error = getattr(block, "is_error", False)

                if tid in session.active_agents:
                    agent_name = session.active_agents.pop(tid)
                    await _enqueue_event(
                        session,
                        "agent_complete",
                        {
                            "step": session.current_step,
                            "agent": agent_name,
                            "tool_use_id": tid,
                            "is_error": is_error,
                        },
                    )

                elif tid in session.pending_tools:
                    tool_name = session.pending_tools.pop(tid)
                    duration_ms = None
                    if tid in session.tool_start_times:
                        duration_ms = int(
                            (time.monotonic() - session.tool_start_times.pop(tid)) * 1000
                        )
                    await _enqueue_event(
                        session,
                        "tool_end",
                        {
                            "step": session.current_step,
                            "tool": tool_name,
                            "tool_use_id": tid,
                            "duration_ms": duration_ms,
                            "is_error": is_error,
                        },
                    )

    # ── ResultMessage ─────────────────────────────────────────────────────────
    elif hasattr(message, "subtype") and hasattr(message, "duration_ms"):
        # D-35: Write LLM token metrics to HEC (Pitfall 10 — use ResultMessage fields)
        usage = getattr(message, "usage", None) or {}
        if _hec_writer is not None:
            now = datetime.now(timezone.utc)
            duration_ms_elapsed = int((now - session.started_at).total_seconds() * 1000)
            llm_event = {
                "event": {
                    "session_id": session.session_id,
                    "agent_name": session.command,
                    "event_type": "llm_usage",
                    "input_tokens": usage.get("input_tokens", 0),
                    "output_tokens": usage.get("output_tokens", 0),
                    "cache_read_tokens": usage.get("cache_read_input_tokens", 0),
                    "cost_usd": getattr(message, "total_cost_usd", None) or 0.0,
                    "latency_ms": getattr(message, "duration_ms", duration_ms_elapsed),
                    "num_turns": getattr(message, "num_turns", 0),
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

        # Pitfall 8: check subtype != "success" for all error variants
        subtype = getattr(message, "subtype", "")
        if subtype == "success":
            result_text = getattr(message, "result", "") or ""
            session.output_files = _FILE_PATH_RE.findall(result_text)
            session.status = WorkflowStatus.COMPLETE
            await _enqueue_event(
                session,
                "complete",
                {
                    "output_files": session.output_files,
                    "result": result_text,
                    "step": session.current_step,
                    "tokens_in": usage.get("input_tokens", 0),
                    "tokens_out": usage.get("output_tokens", 0),
                    "cost_usd": getattr(message, "total_cost_usd", None) or 0.0,
                    "duration_ms": getattr(message, "duration_ms", 0),
                },
            )
        else:
            # All non-success subtypes are errors (error_during_execution,
            # error_max_turns, error_max_budget_usd, etc.)
            result_text = getattr(message, "result", None) or ""
            error_msg = result_text or f"Agent error: {subtype}"
            session.status = WorkflowStatus.ERROR
            session.error_message = error_msg
            await _enqueue_event(
                session,
                "error",
                {"message": error_msg, "step": session.current_step},
            )


# ── Per-stage watchdog ────────────────────────────────────────────────────────

def _check_stage_timeout(session: SessionInfo) -> None:
    """Raise asyncio.TimeoutError if the current pipeline stage has exceeded its timeout.

    Called after each message in the query loop. Uses monotonic time to avoid
    wall-clock drift. Does nothing if no stage is active (stage_started_at is None).

    Args:
        session: The active SessionInfo.

    Raises:
        asyncio.TimeoutError: If the current stage has exceeded its configured limit.
    """
    if session.stage_started_at is None or session.current_step is None:
        return
    elapsed = time.monotonic() - session.stage_started_at
    limit = STAGE_TIMEOUTS.get(session.current_step, SESSION_TIMEOUT)
    if elapsed > limit:
        raise asyncio.TimeoutError(
            f"Stage '{session.current_step}' exceeded timeout "
            f"({int(elapsed)}s > {limit}s)"
        )


# ── Agent task ────────────────────────────────────────────────────────────────

async def _run_agent_task(session: SessionInfo, project_root: str) -> None:
    """Core SDK lifecycle — runs the full pipeline within a ClaudeSDKClient session.

    Uses ClaudeSDKClient as async context manager for proper session management.
    The orchestrator command .md file dispatches subagents via the Agent tool
    internally — all six pipeline stages run within this single client session.

    Timeout protection (SDK-07):
    - Overall session wrapped in asyncio.wait_for(SESSION_TIMEOUT)
    - Per-stage watchdog via _check_stage_timeout after each message

    Cancellation (SDK-08):
    - session.client stored for interrupt+drain in cancel_session
    - CancelledError propagated from task.cancel() or asyncio.wait_for timeout

    Args:
        session:      The active SessionInfo for this run.
        project_root: Working directory passed to the SDK (project root).
    """
    prompt = f"/{session.command} {session.arguments}"
    session.sdk_task = asyncio.current_task()

    try:
        from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions

        options = _build_sdk_options(project_root, session.command, session)

        async with ClaudeSDKClient(options=ClaudeAgentOptions(**options)) as client:
            session.client = client

            async def _run_query():
                await client.query(prompt)
                async for message in client.receive_response():
                    await _route_sdk_message(message, session)
                    _check_stage_timeout(session)

            try:
                await asyncio.wait_for(_run_query(), timeout=SESSION_TIMEOUT)
            except asyncio.TimeoutError as exc:
                timeout_msg = str(exc) if str(exc) else f"Session exceeded {SESSION_TIMEOUT}s timeout"
                logger.warning("Session %s: timeout — %s", session.session_id, timeout_msg)
                # Interrupt the client cleanly before exiting (SDK-08)
                try:
                    await client.interrupt()
                    async for msg in client.receive_response():
                        # Drain until ResultMessage
                        if hasattr(msg, "subtype") and hasattr(msg, "duration_ms"):
                            break
                except Exception:
                    pass
                session.status = WorkflowStatus.ERROR
                session.error_message = timeout_msg
                await _enqueue_event(session, "error", {
                    "message": timeout_msg,
                    "step": session.current_step,
                })
                return

        # If we finished the loop without a ResultMessage setting status
        if session.status == WorkflowStatus.RUNNING:
            session.status = WorkflowStatus.COMPLETE
            await _enqueue_event(session, "complete", {
                "output_files": session.output_files,
                "result": "Agent completed",
                "step": session.current_step,
            })

    except asyncio.CancelledError:
        logger.info("Session %s: cancelled via task cancellation", session.session_id)
        session.status = WorkflowStatus.CANCELLED
        await _enqueue_event(session, "error", {"message": "cancelled"})

    except Exception as exc:
        logger.exception("Session %s: unexpected error in agent task", session.session_id)
        session.status = WorkflowStatus.ERROR
        session.error_message = str(exc)
        await _enqueue_event(session, "error", {"message": str(exc)})

    finally:
        session.client = None
        _cleanup(session)


# ── Cleanup ──────────────────────────────────────────────────────────────────

def _cleanup(session: SessionInfo) -> None:
    """Finalize a session — record finished_at, clear SDK task state."""
    if session.finished_at is None:
        session.finished_at = datetime.now(timezone.utc)
    session.sdk_task = None
    session.client = None
    session.stage_started_at = None
    session.pending_tools.clear()
    session.active_agents.clear()
    session.tool_start_times.clear()


# ── WorkflowSessionManager ───────────────────────────────────────────────────

class WorkflowSessionManager:
    """Manages the lifecycle of a single concurrent workflow session.

    Enforces at most one active session at a time (D-08). The session is
    accessible by session_id until explicitly cleaned up.

    Args:
        project_root: Absolute path to the project root. Passed as ``cwd`` to
                      the SDK so slash commands resolve correctly.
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
            command:   Slash-command name, e.g. ``dash:studio:create``.
            arguments: Raw argument string typed by the user.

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

        # Spawn agent task outside the lock to avoid holding it during SDK startup
        asyncio.create_task(
            _run_agent_task(session, self._project_root),
            name=f"agent-{session.session_id}",
        )
        logger.info(
            "Session %s created — command=%s", session.session_id, command
        )
        return session

    async def cancel_session(self, session_id: str) -> None:
        """Cancel the active session via SDK client.interrupt() + drain.

        Uses the ClaudeSDKClient.interrupt() method to signal the running task,
        then drains receive_response() until a ResultMessage arrives (Pitfall 7).
        Falls back to asyncio task cancellation if the client is unavailable.

        Also cancels any pending Q&A Future so the canUseTool callback unblocks.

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

        # Cancel any pending Q&A Future first so canUseTool callback unblocks
        if session.qa_future and not session.qa_future.done():
            session.qa_future.cancel()

        # Prefer SDK interrupt+drain over raw task cancellation (SDK-08, Pitfall 7)
        if session.client is not None:
            try:
                await session.client.interrupt()
                # Drain until ResultMessage to leave SDK in clean state
                async for msg in session.client.receive_response():
                    if hasattr(msg, "subtype") and hasattr(msg, "duration_ms"):
                        break
            except Exception:
                logger.debug(
                    "Session %s: interrupt+drain failed — falling back to task cancel",
                    session_id,
                )
                if session.sdk_task and not session.sdk_task.done():
                    session.sdk_task.cancel()
        elif session.sdk_task and not session.sdk_task.done():
            # Fallback: no client reference (edge case during startup)
            session.sdk_task.cancel()

        session.status = WorkflowStatus.CANCELLED
        await _enqueue_event(session, "error", {"message": "cancelled"})
        _cleanup(session)
        logger.info("Session %s cancelled via interrupt+drain", session_id)

    async def inject_answer(
        self, session_id: str, tool_use_id: str, answers: dict[str, str]
    ) -> None:
        """Resolve the Q&A Future to resume agent execution after AskUserQuestion.

        The ``canUseTool`` callback awaits ``session.qa_future``.  This method
        resolves it with the user's answers dict, which the callback passes back
        to the SDK as ``PermissionResultAllow(updated_input={questions, answers})``.

        The callback clears ``pending_question`` and resets status to RUNNING after
        the Future resolves — this method only resolves the Future.

        Args:
            session_id:  Must match the active paused session.
            tool_use_id: ID from the original AskUserQuestion tool_use event
                         (kept for client-side correlation; not used for routing).
            answers:     Dict mapping question text → selected answer label.
                         E.g. ``{"Which index?": "main", "Include time?": "Yes"}``.

        Raises:
            HTTPException(404): If session not found.
            HTTPException(409): If session is not paused (already answered or not waiting).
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

        # Resolve the Future — unblocks the canUseTool callback in _make_qa_handler
        if session.qa_future and not session.qa_future.done():
            session.qa_future.set_result(answers)

        logger.info(
            "Session %s: answer injected for tool_use_id=%s", session_id, tool_use_id
        )
