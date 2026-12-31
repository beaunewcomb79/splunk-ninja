"""One Claude session: ask, watch the clock, account for every token."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    CanUseToolShadowedWarning,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ClaudeSDKError,
    HookMatcher,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultError,
    ResultMessage,
    TextBlock,
)

from src.pipeline.models import StageLimits
from src.pipeline.usage import Usage

logger = logging.getLogger("ninja.pipeline.agent")

# The callback is only here for AskUserQuestion, so being bypassed elsewhere is intended.
warnings.filterwarnings("ignore", category=CanUseToolShadowedWarning)


@dataclass
class Reply:
    """How one prompt ended. ``usage`` covers this prompt only."""

    report: dict[str, Any] | None = None
    text: str = ""
    error: str | None = None
    terminal_reason: str | None = None
    usage: Usage = field(default_factory=Usage)


class SessionEvents:
    """What a session tells its owner. The runner implements this."""

    def text(self, text: str) -> None: ...
    def tool_started(self, tool_id: str, tool: str, tool_input: dict[str, Any]) -> None: ...
    def tool_ended(self, tool_id: str, tool: str, ok: bool, response: Any, duration_ms: int | None) -> None: ...
    def refusal(self, tool: str, tool_input: dict[str, Any]) -> str | None: ...
    def tool_denied(self, tool_id: str, tool: str, tool_input: dict[str, Any], reason: str) -> None: ...
    async def ask_user(self, question_id: str, questions: list[dict[str, Any]]) -> dict[str, str] | None: ...


class AgentSession:
    """A ``ClaudeSDKClient`` with limits, used for one or more prompts."""

    def __init__(
        self,
        limits: StageLimits,
        events: SessionEvents,
        make_client: Callable[[ClaudeAgentOptions], Any] = ClaudeSDKClient,
        **options: Any,
    ) -> None:
        self._limits = limits
        self._events = events
        self._seen = Usage()
        self._paused_s = 0.0
        self._waiting_since: float | None = None
        self.usable = True
        self._client = make_client(ClaudeAgentOptions(
            model=limits.model,
            effort=limits.effort,
            fallback_model=limits.fallback_model,
            max_turns=limits.max_turns,
            max_budget_usd=limits.max_budget_usd,
            verbatim_prompts=True,  # a prompt holds user text: no @file reads, no /commands
            strict_mcp_config=True,
            skills=[],
            can_use_tool=self._can_use_tool,
            hooks=self._hooks(),
            stderr=lambda line: logger.debug("claude: %s", line),
            **options,
        ))

    async def __aenter__(self) -> AgentSession:
        await self._client.__aenter__()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        self.usable = False
        with contextlib.suppress(Exception):
            await self._client.__aexit__(*exc)

    # ── Asking ───────────────────────────────────────────────────────────

    async def ask(self, prompt: str) -> Reply:
        """Send a prompt and wait for the result, or for the time limit."""
        reply = Reply()
        deadline_s = self._limits.timeout_s
        started = time.monotonic()
        self._paused_s = 0.0
        timed_out = False
        try:
            await self._client.query(prompt)
            messages = self._client.receive_response().__aiter__()
            pending = asyncio.ensure_future(messages.__anext__())
            try:
                while True:
                    done, _ = await asyncio.wait({pending}, timeout=1.0)
                    if not done:
                        now = time.monotonic()
                        waiting = now - self._waiting_since if self._waiting_since else 0
                        used = now - started - self._paused_s - waiting
                        if used > deadline_s and not timed_out:
                            timed_out = True
                            await self.interrupt()
                        elif used > deadline_s + 15:
                            break  # it ignored the interrupt; closing the session ends it
                        continue
                    try:
                        message = pending.result()
                    except StopAsyncIteration:
                        break
                    self._take(message, reply)
                    pending = asyncio.ensure_future(messages.__anext__())
            finally:
                if not pending.done():
                    pending.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await pending
        except ResultError as exc:
            reply.error = reply.error or _plain_error(exc.subtype, exc.terminal_reason, exc.result, exc.errors)
            reply.terminal_reason = reply.terminal_reason or exc.terminal_reason
        except ClaudeSDKError as exc:
            reply.error = reply.error or f"Claude stopped unexpectedly: {exc}"
        if timed_out:
            reply.error = f"Took longer than {deadline_s // 60} min {deadline_s % 60} s and was stopped"
            reply.terminal_reason = "timeout"
        elif reply.terminal_reason is None and reply.error is None:
            reply.error = "Claude ended without a result"
        if reply.error:
            self.usable = False
        return reply

    def _take(self, message: Any, reply: Reply) -> None:
        if isinstance(message, AssistantMessage) and message.parent_tool_use_id is None:
            for block in message.content:
                if isinstance(block, TextBlock) and block.text.strip():
                    self._events.text(block.text.strip())
        elif isinstance(message, ResultMessage):
            total = Usage.from_sdk(message.model_usage)
            reply.usage = total.since(self._seen)
            reply.usage.turns, reply.usage.api_ms = message.num_turns, message.duration_api_ms
            self._seen = total
            reply.text = message.result or ""
            reply.report = message.structured_output if isinstance(message.structured_output, dict) else None
            reply.terminal_reason = message.terminal_reason or message.subtype
            if message.is_error or message.subtype != "success":
                reply.error = _plain_error(message.subtype, message.terminal_reason, message.result, message.errors)

    async def interrupt(self) -> None:
        """Ask Claude to stop. The running :meth:`ask` then gets its last result."""
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self._client.interrupt(), timeout=5)

    # ── Tool calls ───────────────────────────────────────────────────────

    async def _can_use_tool(self, tool: str, tool_input: dict[str, Any], context: Any):
        if tool != "AskUserQuestion":
            return PermissionResultDeny(message=f"{tool} is not available in this stage.")
        questions = tool_input.get("questions", [])
        self._waiting_since = time.monotonic()
        try:
            answers = await self._events.ask_user(context.tool_use_id or "", questions)
        finally:
            self._paused_s += time.monotonic() - self._waiting_since
            self._waiting_since = None
        if answers is None:
            return PermissionResultDeny(message="The user stopped the build.", interrupt=True)
        return PermissionResultAllow(updated_input={"questions": questions, "answers": answers})

    def _hooks(self) -> dict[str, list[HookMatcher]]:
        async def before(data: dict[str, Any], tool_id: str | None, _context: Any) -> dict[str, Any]:
            tool, tool_input = data["tool_name"], data.get("tool_input") or {}
            reason = self._events.refusal(tool, tool_input)
            if reason:
                self._events.tool_denied(tool_id or "", tool, tool_input, reason)
                return {"hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }}
            self._events.tool_started(tool_id or "", tool, tool_input)
            return {}

        async def after(data: dict[str, Any], tool_id: str | None, _context: Any) -> dict[str, Any]:
            self._events.tool_ended(tool_id or "", data["tool_name"], True,
                                    data.get("tool_response"), data.get("duration_ms"))
            return {}

        async def failed(data: dict[str, Any], tool_id: str | None, _context: Any) -> dict[str, Any]:
            self._events.tool_ended(tool_id or "", data["tool_name"], False,
                                    data.get("error"), data.get("duration_ms"))
            return {}

        return {
            # Blocks when the check itself fails, so a bug cannot open the file system.
            "PreToolUse": [HookMatcher(hooks=[before], on_failure="block")],
            "PostToolUse": [HookMatcher(hooks=[after])],
            "PostToolUseFailure": [HookMatcher(hooks=[failed])],
        }


_REASONS = {
    "error_max_turns": "Needed more steps than allowed",
    "error_max_budget_usd": "Reached its cost limit",
    "error_max_structured_output_retries": "Could not write its report in the required form",
}


def _plain_error(subtype: str | None, reason: str | None, result: str | None, errors: list[str] | None) -> str:
    if subtype in _REASONS:
        return _REASONS[subtype]
    if reason in ("aborted_streaming", "aborted_tools"):
        return "Was stopped"
    return result or "; ".join(errors or []) or "Claude reported an error"

