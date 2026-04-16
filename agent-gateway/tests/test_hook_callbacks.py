"""
Tests for SDK hook callbacks -- Phase 38 Plan 01.

Covers:
  HOOK-01: All 9 SDK hook callbacks registered in _make_hooks
  HOOK-02: Per-tool timing (pre_tool_use / post_tool_use pairing via tool_use_id)
  HOOK-03: Per-step timing (subagent_start / subagent_stop pairing via agent_id)
"""

from __future__ import annotations

import asyncio
import inspect
import sys
import time
from datetime import datetime, timezone
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Mock claude_agent_sdk before importing session module
# ---------------------------------------------------------------------------

_sdk_mock = ModuleType("claude_agent_sdk")

# Create mock classes that the session module imports
for _name in [
    "ClaudeAgentOptions", "ClaudeSDKClient",
    "AssistantMessage", "UserMessage", "ResultMessage", "StreamEvent",
    "TextBlock", "ToolUseBlock", "ToolResultBlock", "ThinkingBlock",
    "PermissionResultAllow", "PermissionResultDeny",
    "ToolPermissionContext",
    "SystemMessage", "TaskStartedMessage", "TaskProgressMessage",
    "TaskNotificationMessage", "RateLimitEvent",
]:
    setattr(_sdk_mock, _name, MagicMock)

# HookMatcher needs to be a real class so we can instantiate it and read .hooks
class _MockHookMatcher:
    def __init__(self, matcher=None, hooks=None):
        self.matcher = matcher
        self.hooks = hooks or []

_sdk_mock.HookMatcher = _MockHookMatcher

if "claude_agent_sdk" not in sys.modules:
    sys.modules["claude_agent_sdk"] = _sdk_mock

# Now safe to import the session module
import src.ui.session as session_module  # noqa: E402
from src.ui.session import (  # noqa: E402
    SessionInfo,
    WorkflowStatus,
    _make_hooks,
    _hec_write_hook,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_session():
    """Create a minimal SessionInfo for testing."""
    return SessionInfo(
        session_id="test-hook-123",
        command="dash:studio:create",
        arguments="test dashboard",
        started_at=datetime.now(timezone.utc),
        splunk_user="admin",
        current_step="Builder",
    )


@pytest.fixture
def mock_hec_writer():
    """Create a mock HEC writer and patch it into the session module."""
    writer = AsyncMock()
    writer.send_event = AsyncMock()
    with patch.object(session_module, "_hec_writer", writer):
        yield writer


# ---------------------------------------------------------------------------
# HOOK-01: All 9 hooks registered
# ---------------------------------------------------------------------------

class TestHook01AllNineRegistered:
    """HOOK-01: All 9 SDK hook callbacks are registered in _make_hooks."""

    EXPECTED_KEYS = [
        "PreToolUse", "PostToolUse", "PostToolUseFailure",
        "SubagentStart", "SubagentStop",
        "PreCompact", "Stop", "Notification", "UserPromptSubmit",
    ]

    def test_make_hooks_returns_all_nine_keys(self, mock_session):
        """_make_hooks returns dict with all 9 hook keys."""
        hooks = _make_hooks(mock_session)
        assert set(hooks.keys()) == set(self.EXPECTED_KEYS), (
            f"Expected {self.EXPECTED_KEYS}, got {list(hooks.keys())}"
        )

    def test_make_hooks_each_key_has_nonempty_hooks(self, mock_session):
        """Each hook key maps to a HookMatcher with at least one callback."""
        hooks = _make_hooks(mock_session)
        for key in self.EXPECTED_KEYS:
            matchers = hooks[key]
            assert len(matchers) > 0, f"No matchers for {key}"
            assert len(matchers[0].hooks) > 0, f"Empty hooks list for {key}"

    def test_hec_write_hook_exists_and_is_callable(self):
        """_hec_write_hook is importable and callable."""
        assert callable(_hec_write_hook)

    def test_hec_write_hook_uses_create_task(self):
        """_hec_write_hook source contains asyncio.create_task."""
        source = inspect.getsource(_hec_write_hook)
        assert "asyncio.create_task" in source, (
            "_hec_write_hook must use asyncio.create_task for fire-and-forget"
        )

    def test_hec_write_hook_noop_when_no_writer(self, mock_session):
        """_hec_write_hook does nothing when _hec_writer is None."""
        with patch.object(session_module, "_hec_writer", None):
            # Should not raise
            _hec_write_hook(mock_session, "test_hook", {})

    @pytest.mark.asyncio
    async def test_hec_write_hook_sends_correct_sourcetype(self, mock_session, mock_hec_writer):
        """_hec_write_hook calls send_event with sourcetype='ninja:agent:hook'."""
        _hec_write_hook(mock_session, "test_hook", {"key": "value"})
        # Let the create_task fire
        await asyncio.sleep(0.05)
        mock_hec_writer.send_event.assert_called_once()
        call_kwargs = mock_hec_writer.send_event.call_args
        # send_event(event_dict, sourcetype="ninja:agent:hook")
        assert call_kwargs.kwargs.get("sourcetype") == "ninja:agent:hook", \
            f"Expected sourcetype='ninja:agent:hook', got {call_kwargs}"


# ---------------------------------------------------------------------------
# HOOK-02: Per-tool timing
# ---------------------------------------------------------------------------

class TestHook02PerToolTiming:
    """HOOK-02: Per-tool timing via pre/post tool_use_id pairing."""

    @pytest.mark.asyncio
    async def test_pre_tool_use_returns_empty_dict(self, mock_session, mock_hec_writer):
        """on_pre_tool_use callback returns {}."""
        hooks = _make_hooks(mock_session)
        callback = hooks["PreToolUse"][0].hooks[0]
        result = await callback(
            {"tool_name": "Bash", "tool_use_id": "tu_1", "tool_input": "ls"},
            "tu_1",
            MagicMock(),
        )
        assert result == {}

    @pytest.mark.asyncio
    async def test_tool_duration_computed_on_post(self, mock_session, mock_hec_writer):
        """post_tool_use computes tool_duration_ms when pre_tool_use was called first."""
        hooks = _make_hooks(mock_session)
        pre_cb = hooks["PreToolUse"][0].hooks[0]
        post_cb = hooks["PostToolUse"][0].hooks[0]

        await pre_cb(
            {"tool_name": "Bash", "tool_use_id": "tu_2", "tool_input": "ls"},
            "tu_2", MagicMock(),
        )
        await asyncio.sleep(0.01)  # Small delay for measurable duration
        await post_cb(
            {"tool_name": "Bash", "tool_use_id": "tu_2", "tool_input": "ls",
             "tool_response": "output"},
            "tu_2", MagicMock(),
        )
        await asyncio.sleep(0.05)

        # Check HEC was called with tool_duration_ms
        calls = mock_hec_writer.send_event.call_args_list
        # Find the post_tool_use call
        post_call = None
        for call in calls:
            event = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(event, dict) and event.get("hook") == "post_tool_use":
                post_call = event
                break
        assert post_call is not None, "No HEC event for post_tool_use"
        assert isinstance(post_call.get("tool_duration_ms"), int), \
            f"tool_duration_ms should be int, got {type(post_call.get('tool_duration_ms'))}"
        assert post_call["tool_duration_ms"] >= 0

    @pytest.mark.asyncio
    async def test_tool_duration_none_when_no_pre(self, mock_session, mock_hec_writer):
        """post_tool_use sets tool_duration_ms=None if pre was never called."""
        hooks = _make_hooks(mock_session)
        post_cb = hooks["PostToolUse"][0].hooks[0]

        await post_cb(
            {"tool_name": "Bash", "tool_use_id": "tu_orphan", "tool_input": "ls",
             "tool_response": "output"},
            "tu_orphan", MagicMock(),
        )
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        post_call = None
        for call in calls:
            event = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(event, dict) and event.get("hook") == "post_tool_use":
                post_call = event
                break
        assert post_call is not None, "No HEC event for post_tool_use"
        assert post_call.get("tool_duration_ms") is None

    @pytest.mark.asyncio
    async def test_post_tool_use_truncates_response(self, mock_session, mock_hec_writer):
        """post_tool_use truncates tool_response_preview to 500 chars."""
        hooks = _make_hooks(mock_session)
        post_cb = hooks["PostToolUse"][0].hooks[0]
        long_response = "x" * 1000

        await post_cb(
            {"tool_name": "Read", "tool_use_id": "tu_trunc", "tool_input": "path",
             "tool_response": long_response},
            "tu_trunc", MagicMock(),
        )
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        post_call = None
        for call in calls:
            event = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(event, dict) and event.get("hook") == "post_tool_use":
                post_call = event
                break
        assert post_call is not None
        assert len(post_call["tool_response_preview"]) <= 500
        assert post_call["tool_response_size"] == 1000

    @pytest.mark.asyncio
    async def test_post_tool_failure_includes_error(self, mock_session, mock_hec_writer):
        """post_tool_failure HEC event includes the error field."""
        hooks = _make_hooks(mock_session)
        fail_cb = hooks["PostToolUseFailure"][0].hooks[0]

        await fail_cb(
            {"tool_name": "Bash", "tool_use_id": "tu_fail", "tool_input": "bad cmd",
             "error": "command not found"},
            "tu_fail", MagicMock(),
        )
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        fail_call = None
        for call in calls:
            event = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(event, dict) and event.get("hook") == "post_tool_failure":
                fail_call = event
                break
        assert fail_call is not None, "No HEC event for post_tool_failure"
        assert fail_call["error"] == "command not found"

    @pytest.mark.asyncio
    async def test_post_tool_failure_computes_duration(self, mock_session, mock_hec_writer):
        """post_tool_failure computes tool_duration_ms when pre_tool_use preceded it."""
        hooks = _make_hooks(mock_session)
        pre_cb = hooks["PreToolUse"][0].hooks[0]
        fail_cb = hooks["PostToolUseFailure"][0].hooks[0]

        await pre_cb(
            {"tool_name": "Bash", "tool_use_id": "tu_fd", "tool_input": "bad"},
            "tu_fd", MagicMock(),
        )
        await asyncio.sleep(0.01)
        await fail_cb(
            {"tool_name": "Bash", "tool_use_id": "tu_fd", "tool_input": "bad",
             "error": "fail"},
            "tu_fd", MagicMock(),
        )
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        fail_call = None
        for call in calls:
            event = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(event, dict) and event.get("hook") == "post_tool_failure":
                fail_call = event
                break
        assert fail_call is not None
        assert isinstance(fail_call.get("tool_duration_ms"), int)
        assert fail_call["tool_duration_ms"] >= 0


# ---------------------------------------------------------------------------
# HOOK-03: Per-step timing
# ---------------------------------------------------------------------------

class TestHook03PerStepTiming:
    """HOOK-03: Per-step timing via subagent_start/stop agent_id pairing."""

    @pytest.mark.asyncio
    async def test_subagent_start_still_emits_sse(self, mock_session, mock_hec_writer):
        """on_subagent_start still calls _enqueue_event with 'agent_start'."""
        hooks = _make_hooks(mock_session)
        start_cb = hooks["SubagentStart"][0].hooks[0]

        with patch("src.ui.session._enqueue_event", new_callable=AsyncMock) as mock_enqueue:
            await start_cb(
                {"agent_type": "Dashboard Builder", "agent_id": "agent-1"},
                None, MagicMock(),
            )
            mock_enqueue.assert_called_once()
            call_args = mock_enqueue.call_args
            assert call_args.args[1] == "agent_start", \
                f"Expected event_type 'agent_start', got '{call_args.args[1]}'"

    @pytest.mark.asyncio
    async def test_subagent_stop_still_emits_sse(self, mock_session, mock_hec_writer):
        """on_subagent_stop still calls _enqueue_event with 'agent_complete'."""
        hooks = _make_hooks(mock_session)
        stop_cb = hooks["SubagentStop"][0].hooks[0]

        with patch("src.ui.session._enqueue_event", new_callable=AsyncMock) as mock_enqueue:
            await stop_cb(
                {"agent_type": "Dashboard Builder", "agent_id": "agent-1",
                 "stop_hook_active": True, "agent_transcript_path": "/tmp/t.md"},
                None, MagicMock(),
            )
            mock_enqueue.assert_called_once()
            call_args = mock_enqueue.call_args
            assert call_args.args[1] == "agent_complete", \
                f"Expected event_type 'agent_complete', got '{call_args.args[1]}'"

    @pytest.mark.asyncio
    async def test_step_duration_computed_on_stop(self, mock_session, mock_hec_writer):
        """subagent_stop computes step_duration_ms when start was recorded."""
        hooks = _make_hooks(mock_session)
        start_cb = hooks["SubagentStart"][0].hooks[0]
        stop_cb = hooks["SubagentStop"][0].hooks[0]

        with patch("src.ui.session._enqueue_event", new_callable=AsyncMock):
            await start_cb(
                {"agent_type": "Dashboard Builder", "agent_id": "agent-dur"},
                None, MagicMock(),
            )
            await asyncio.sleep(0.01)
            await stop_cb(
                {"agent_type": "Dashboard Builder", "agent_id": "agent-dur",
                 "stop_hook_active": True, "agent_transcript_path": ""},
                None, MagicMock(),
            )
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        stop_call = None
        for call in calls:
            event = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(event, dict) and event.get("hook") == "subagent_stop":
                stop_call = event
                break
        assert stop_call is not None, "No HEC event for subagent_stop"
        assert isinstance(stop_call.get("step_duration_ms"), int)
        assert stop_call["step_duration_ms"] >= 0

    @pytest.mark.asyncio
    async def test_step_duration_none_when_no_start(self, mock_session, mock_hec_writer):
        """subagent_stop sets step_duration_ms=None when no start was recorded."""
        hooks = _make_hooks(mock_session)
        stop_cb = hooks["SubagentStop"][0].hooks[0]

        with patch("src.ui.session._enqueue_event", new_callable=AsyncMock):
            await stop_cb(
                {"agent_type": "Dashboard Builder", "agent_id": "agent-orphan",
                 "stop_hook_active": True, "agent_transcript_path": ""},
                None, MagicMock(),
            )
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        stop_call = None
        for call in calls:
            event = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(event, dict) and event.get("hook") == "subagent_stop":
                stop_call = event
                break
        assert stop_call is not None, "No HEC event for subagent_stop"
        assert stop_call.get("step_duration_ms") is None


# ---------------------------------------------------------------------------
# Other hooks
# ---------------------------------------------------------------------------

class TestOtherHooks:
    """Tests for PreCompact, Notification, UserPromptSubmit hooks."""

    @pytest.mark.asyncio
    async def test_pre_compact_hook_writes_trigger(self, mock_session, mock_hec_writer):
        """pre_compact HEC event includes trigger field."""
        hooks = _make_hooks(mock_session)
        cb = hooks["PreCompact"][0].hooks[0]

        await cb({"trigger": "auto", "custom_instructions": None}, None, MagicMock())
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        event = None
        for call in calls:
            ev = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(ev, dict) and ev.get("hook") == "pre_compact":
                event = ev
                break
        assert event is not None
        assert event["trigger"] == "auto"

    @pytest.mark.asyncio
    async def test_notification_hook_writes_message(self, mock_session, mock_hec_writer):
        """notification HEC event includes message and notification_type."""
        hooks = _make_hooks(mock_session)
        cb = hooks["Notification"][0].hooks[0]

        await cb(
            {"message": "Build complete", "notification_type": "info", "title": "Done"},
            None, MagicMock(),
        )
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        event = None
        for call in calls:
            ev = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(ev, dict) and ev.get("hook") == "notification":
                event = ev
                break
        assert event is not None
        assert event["message"] == "Build complete"
        assert event["notification_type"] == "info"

    @pytest.mark.asyncio
    async def test_user_prompt_submit_truncates(self, mock_session, mock_hec_writer):
        """user_prompt_submit truncates prompt_preview to 500 chars."""
        hooks = _make_hooks(mock_session)
        cb = hooks["UserPromptSubmit"][0].hooks[0]
        long_prompt = "p" * 1000

        await cb({"prompt": long_prompt}, None, MagicMock())
        await asyncio.sleep(0.05)

        calls = mock_hec_writer.send_event.call_args_list
        event = None
        for call in calls:
            ev = call.args[0] if call.args else call.kwargs.get("event", {})
            if isinstance(ev, dict) and ev.get("hook") == "user_prompt_submit":
                event = ev
                break
        assert event is not None
        assert len(event["prompt_preview"]) <= 500
        assert event["prompt_length"] == 1000
