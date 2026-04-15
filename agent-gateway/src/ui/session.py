"""
Workflow session manager — manages Claude CLI subprocess lifecycle for the UI workflow runner.

Provides:
  WorkflowStatus  — enum of possible session states
  SessionInfo     — dataclass holding all per-session state (subprocess, event queue, Q&A gate)
  WorkflowSessionManager — enforces single-session lifecycle, spawns agent subprocess
  _run_agent_task — core subprocess lifecycle (spawns claude CLI, routes stream-json to SSE)
  _stream_with_watchdog — async generator with 60-second hung-process timeout (Python 3.9 safe)
  _enqueue_event  — append to buffer + queue for SSE dispatch
  format_sse      — formats event dict as RFC 8895 SSE text
  PIPELINE_STEPS  — canonical pipeline stage names for step detection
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

SUBAGENT_TO_STEP: dict[str, str] = {
    "Dashboard Builder":   "Builder",
    "Dashboard Optimizer": "Optimizer",
    "Dashboard Viz Tuner": "Viz Tuner",
    "Theme Builder":       "Theme Builder",
    "Dashboard Validator": "Validator",
    "Dashboard Deploy":    "Deploy",
}

# Script patterns in Bash tool calls → pipeline step mapping
# The Validator and Deploy stages run as scripts, not sub-agents
SCRIPT_TO_STEP: dict[str, str] = {
    "validate-dashboard":  "Validator",
    "validate_dashboard":  "Validator",
    "deploy-dashboard":    "Deploy",
    "deploy_dashboard":    "Deploy",
}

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
    MCP servers from ``.mcp.json``, and sets the permission mode and tool list.

    Args:
        project_root: Absolute path to the project root.
        command:      Slash-command name, e.g. ``"dash:studio:create"``.
        session:      The active SessionInfo (reserved for future use by
                      ``can_use_tool`` callback wiring in Plan 02).

    Returns:
        Dict suitable for unpacking as ``ClaudeAgentOptions(**options)``.
    """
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
    }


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
    process: asyncio.subprocess.Process | None = None  # type: ignore[type-arg]
    event_queue: asyncio.Queue = field(default_factory=asyncio.Queue)  # type: ignore[type-arg]
    event_buffer: deque = field(default_factory=lambda: deque(maxlen=500))
    event_counter: int = 0
    # Q&A gate — cleared by session, set when answer arrives
    qa_event: asyncio.Event = field(default_factory=asyncio.Event)
    pending_question: dict | None = None    # AskUserQuestion payload awaiting answer
    finished_at: datetime | None = None
    output_files: list[str] = field(default_factory=list)
    error_message: str | None = None
    current_step: str | None = None         # current pipeline stage name
    splunk_user: str = ""                   # D-36: Splunk user identity for audit trail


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


# ── Watchdog stream reader ────────────────────────────────────────────────────

async def _stream_with_watchdog(stdout: Any, timeout: int = 60):
    """Async generator that yields lines from stdout with a hung-process timeout.

    Uses ``asyncio.wait_for`` (not ``asyncio.timeout``) for Python 3.9 compatibility.

    Args:
        stdout:  StreamReader from an asyncio subprocess.
        timeout: Seconds of silence before TimeoutError is raised.

    Yields:
        Decoded, stripped lines (skips empty lines at EOF break).

    Raises:
        asyncio.TimeoutError: If no line is received within ``timeout`` seconds.
    """
    while True:
        try:
            raw = await asyncio.wait_for(stdout.readline(), timeout=timeout)
        except asyncio.TimeoutError:
            raise

        if not raw:
            # EOF
            break

        line = raw.decode("utf-8", errors="replace").strip()
        if line:
            yield line


# ── Stream-json routing ──────────────────────────────────────────────────────

async def _route_stream_json_line(data: dict, session: SessionInfo) -> None:
    """Route one parsed stream-json line to the appropriate SSE event type.

    Handles:
      - assistant/text      → progress event (also updates current_step)
      - assistant/tool_use  → question (AskUserQuestion) or tool_use event
      - result              → complete or error event
    """
    msg_type = data.get("type")

    if msg_type == "assistant":
        content_list = data.get("message", {}).get("content", [])
        for item in content_list:
            item_type = item.get("type")

            if item_type == "text":
                text_content = item.get("text", "")
                # Detect pipeline stage keywords to update current_step (case-insensitive)
                text_lower = text_content.lower()
                for step in PIPELINE_STEPS:
                    if step.lower() in text_lower:
                        session.current_step = step
                        break
                # Also match common agent references in narrative text
                for display_name, canonical in SUBAGENT_TO_STEP.items():
                    if display_name.lower() in text_lower:
                        session.current_step = canonical
                        break
                await _enqueue_event(
                    session,
                    "progress",
                    {"step": session.current_step, "message": text_content},
                )

            elif item_type == "tool_use":
                tool_name = item.get("name", "")
                tool_id = item.get("id", "")
                tool_input = item.get("input", {})

                # Primary step detection: structured sub-agent dispatch
                # Try multiple field names — exact key depends on Claude CLI version
                for field_name in ("subagent_type", "agent_type", "command_name", "name"):
                    candidate = tool_input.get(field_name, "")
                    if candidate in SUBAGENT_TO_STEP:
                        session.current_step = SUBAGENT_TO_STEP[candidate]
                        logger.debug("Step detected via tool_use: %s (field=%s)", session.current_step, field_name)
                        break
                # Also check tool_name itself for dispatch tools
                if tool_name in SUBAGENT_TO_STEP:
                    session.current_step = SUBAGENT_TO_STEP[tool_name]

                # Script-based step detection: Bash tool calls running known scripts
                # Catches Validator (validate-dashboard.py) and Deploy (deploy-dashboard.sh)
                if tool_name in ("Bash", "bash", "computer"):
                    cmd = str(tool_input.get("command", "") or tool_input.get("input", ""))
                    for script_pattern, step_name in SCRIPT_TO_STEP.items():
                        if script_pattern in cmd:
                            session.current_step = step_name
                            logger.debug("Step detected via script: %s (pattern=%s)", step_name, script_pattern)
                            break

                if tool_name == "AskUserQuestion":
                    # Suspend the readline loop and wait for user answer
                    session.status = WorkflowStatus.PAUSED_FOR_QUESTION
                    session.pending_question = {
                        "tool_use_id": tool_id,
                        "questions": tool_input.get("questions", []),
                    }
                    session.qa_event.clear()
                    await _enqueue_event(
                        session,
                        "question",
                        {
                            "tool_use_id": tool_id,
                            "questions": tool_input.get("questions", []),
                        },
                    )
                    # Block the readline loop until inject_answer sets the event (D-07)
                    await session.qa_event.wait()
                else:
                    await _enqueue_event(
                        session,
                        "tool_use",
                        {
                            "step": session.current_step,
                            "tool": tool_name,
                            "input": str(tool_input)[:200],
                        },
                    )

    elif msg_type == "result":
        # D-35: Extract LLM token metrics from result event
        usage = data.get("usage", {})
        if usage and _hec_writer is not None:
            now = datetime.now(timezone.utc)
            duration_ms = int((now - session.started_at).total_seconds() * 1000)
            llm_event = {
                "event": {
                    "session_id": session.session_id,
                    "agent_name": session.command,
                    "event_type": "llm_usage",
                    "model": data.get("model", "unknown"),
                    "input_tokens": usage.get("input_tokens", 0),
                    "output_tokens": usage.get("output_tokens", 0),
                    "cost_usd": data.get("total_cost_usd", 0),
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

        is_error = data.get("is_error", False)
        subtype = data.get("subtype", "")
        if is_error or subtype == "error":
            error_msg = data.get("result", "Unknown error")
            session.status = WorkflowStatus.ERROR
            session.error_message = error_msg
            await _enqueue_event(session, "error", {"message": error_msg, "step": session.current_step})
        else:
            # Scan result text for output file paths
            result_text = data.get("result", "")
            session.output_files = _FILE_PATH_RE.findall(result_text)
            session.status = WorkflowStatus.COMPLETE
            await _enqueue_event(
                session,
                "complete",
                {"output_files": session.output_files, "result": result_text, "step": session.current_step},
            )


# ── Agent task ────────────────────────────────────────────────────────────────

async def _run_agent_task(session: SessionInfo, project_root: str) -> None:
    """Core subprocess lifecycle for one workflow session.

    Spawns the claude CLI, reads its stdout line-by-line through the watchdog,
    routes each stream-json line to an SSE event, and handles Q&A suspension.

    Args:
        session:      The active SessionInfo for this run.
        project_root: Working directory for the subprocess (project root).
    """
    prompt = f"/{session.command} {session.arguments}"
    try:
        session.process = await asyncio.create_subprocess_exec(
            "claude",
            "-p", prompt,
            "--verbose",
            "--output-format", "stream-json",
            "--dangerously-skip-permissions",
            cwd=project_root,
            stdout=asyncio.subprocess.PIPE,
            stdin=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        async for line in _stream_with_watchdog(session.process.stdout, timeout=60):
            # Skip non-JSON lines (hooks output startup messages — Pitfall 6)
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                logger.debug("Non-JSON stdout line (skipped): %s", line[:120])
                continue

            await _route_stream_json_line(data, session)

        await session.process.wait()

        if session.status == WorkflowStatus.RUNNING:
            session.status = WorkflowStatus.ERROR
            session.error_message = "Agent exited unexpectedly"
            await _enqueue_event(
                session, "error", {"message": "Agent exited unexpectedly"}
            )

    except asyncio.TimeoutError:
        logger.error("Session %s: watchdog timeout — no stdout for 60s", session.session_id)
        if session.process and session.process.returncode is None:
            session.process.terminate()
            try:
                await asyncio.wait_for(session.process.wait(), timeout=5)
            except asyncio.TimeoutError:
                session.process.kill()
        session.status = WorkflowStatus.ERROR
        session.error_message = "Agent timed out (no output for 60 seconds)"
        await _enqueue_event(
            session, "error", {"message": "Agent timed out (no output for 60 seconds)"}
        )

    except Exception as exc:
        logger.exception("Session %s: unexpected error in agent task", session.session_id)
        session.status = WorkflowStatus.ERROR
        session.error_message = str(exc)
        await _enqueue_event(session, "error", {"message": str(exc)})

    finally:
        _cleanup(session)


# ── Cleanup ──────────────────────────────────────────────────────────────────

def _cleanup(session: SessionInfo) -> None:
    """Finalize a session — record finished_at, ensure process is not running."""
    if session.finished_at is None:
        session.finished_at = datetime.now(timezone.utc)
    if session.process and session.process.returncode is None:
        try:
            session.process.terminate()
        except Exception:
            pass


# ── WorkflowSessionManager ───────────────────────────────────────────────────

class WorkflowSessionManager:
    """Manages the lifecycle of a single concurrent workflow session.

    Enforces at most one active session at a time (D-08). The session is
    accessible by session_id until explicitly cleaned up.

    Args:
        project_root: Absolute path to the project root. Passed as ``cwd`` to
                      the agent subprocess so slash commands resolve correctly.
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

        # Spawn agent task outside the lock to avoid holding it during subprocess creation
        asyncio.create_task(
            _run_agent_task(session, self._project_root),
            name=f"agent-{session.session_id}",
        )
        logger.info(
            "Session %s created — command=%s", session.session_id, command
        )
        return session

    async def cancel_session(self, session_id: str) -> None:
        """Terminate the active session and enqueue a cancellation error event.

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

        if session.process and session.process.returncode is None:
            session.process.terminate()
            try:
                await asyncio.wait_for(session.process.wait(), timeout=5)
            except asyncio.TimeoutError:
                session.process.kill()

        session.status = WorkflowStatus.CANCELLED
        await _enqueue_event(session, "error", {"message": "cancelled"})
        _cleanup(session)
        logger.info("Session %s cancelled", session_id)

    async def inject_answer(
        self, session_id: str, tool_use_id: str, answer: str
    ) -> None:
        """Write a tool_result JSON to the agent's stdin to resume after AskUserQuestion.

        Validates that the session is in PAUSED_FOR_QUESTION state (T-02-01).

        Args:
            session_id:  Must match the active paused session.
            tool_use_id: ID from the original AskUserQuestion tool_use event.
            answer:      User's answer string.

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

        tool_result_msg = {
            "type": "user",
            "message": {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_use_id,
                        "content": answer,
                    }
                ],
            },
        }
        line = json.dumps(tool_result_msg) + "\n"
        session.process.stdin.write(line.encode())
        await session.process.stdin.drain()

        # Resume the readline loop in _run_agent_task
        session.pending_question = None
        session.status = WorkflowStatus.RUNNING
        session.qa_event.set()

        logger.info(
            "Session %s: answer injected for tool_use_id=%s", session_id, tool_use_id
        )
