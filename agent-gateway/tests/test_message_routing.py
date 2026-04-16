"""
Tests for SDK message routing expansion -- Phase 39 Plan 01.

Covers:
  MSG-01: ThinkingBlock -> HEC ninja:agent:message (thinking_preview, thinking_length)
  MSG-02: ToolResultBlock -> HEC ninja:agent:message (result_preview, result_size, is_error)
  MSG-03: TaskStartedMessage, TaskProgressMessage, TaskNotificationMessage -> HEC + SSE
  MSG-04: RateLimitEvent -> HEC ninja:agent:message (status, utilization, resets_at)
  MSG-05: ResultMessage enhanced fields (num_turns, stop_reason, total_cost_usd, duration_api_ms)
  _hec_write_message: helper construction, sourcetype, no-op on None writer, fire-and-forget
"""

from __future__ import annotations

import asyncio
import inspect
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import ModuleType
from typing import Any, Dict, List, Literal, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Mock claude_agent_sdk before importing session module
# ---------------------------------------------------------------------------

_sdk_mock = sys.modules.get("claude_agent_sdk")
if _sdk_mock is None:
    _sdk_mock = ModuleType("claude_agent_sdk")
    sys.modules["claude_agent_sdk"] = _sdk_mock

# Basic SDK types that don't need isinstance checks -- MagicMock is fine
for _name in [
    "ClaudeAgentOptions", "ClaudeSDKClient",
    "StreamEvent",
    "PermissionResultAllow", "PermissionResultDeny",
    "ToolPermissionContext",
]:
    if not hasattr(_sdk_mock, _name):
        setattr(_sdk_mock, _name, MagicMock)

# HookMatcher needs to be instantiable
if not hasattr(_sdk_mock, "HookMatcher") or not callable(getattr(_sdk_mock, "HookMatcher", None)):
    class _MockHookMatcher:
        def __init__(self, matcher=None, hooks=None):
            self.matcher = matcher
            self.hooks = hooks or []
    _sdk_mock.HookMatcher = _MockHookMatcher


# ── Real mock dataclasses for isinstance checks ────────────────────────────

@dataclass
class _MockTextBlock:
    text: str = ""


@dataclass
class _MockToolUseBlock:
    name: str = ""
    id: str = ""
    input: Any = None


@dataclass
class _MockThinkingBlock:
    thinking: str = ""
    signature: str = ""


@dataclass
class _MockToolResultBlock:
    tool_use_id: str = ""
    content: Optional[str] = None
    is_error: Optional[bool] = None


@dataclass
class _MockSystemMessage:
    subtype: str = ""
    data: dict = field(default_factory=dict)


@dataclass
class _MockTaskStartedMessage(_MockSystemMessage):
    task_id: str = ""
    description: str = ""
    uuid: str = ""
    session_id: str = ""
    tool_use_id: Optional[str] = None
    task_type: Optional[str] = None


@dataclass
class _MockTaskProgressMessage(_MockSystemMessage):
    task_id: str = ""
    description: str = ""
    usage: Optional[Dict] = None  # TaskUsage as dict for simplicity
    uuid: str = ""
    session_id: str = ""
    tool_use_id: Optional[str] = None
    last_tool_name: Optional[str] = None


@dataclass
class _MockTaskNotificationMessage(_MockSystemMessage):
    task_id: str = ""
    status: str = "completed"
    output_file: str = ""
    summary: str = ""
    uuid: str = ""
    session_id: str = ""
    tool_use_id: Optional[str] = None
    usage: Optional[Dict] = None


@dataclass
class _MockRateLimitInfo:
    status: str = "allowed"
    resets_at: Optional[int] = None
    rate_limit_type: Optional[str] = None
    utilization: Optional[float] = None
    overage_status: Optional[str] = None


@dataclass
class _MockRateLimitEvent:
    rate_limit_info: _MockRateLimitInfo = field(default_factory=_MockRateLimitInfo)
    uuid: str = ""
    session_id: str = ""


@dataclass
class _MockResultMessage:
    subtype: str = "result"
    duration_ms: int = 5000
    duration_api_ms: int = 3000
    is_error: bool = False
    num_turns: int = 5
    session_id: str = ""
    stop_reason: Optional[str] = "end_turn"
    total_cost_usd: Optional[float] = 0.45
    usage: Optional[Dict] = field(default_factory=lambda: {"input_tokens": 1000, "output_tokens": 200})
    result: Optional[str] = "Build complete"
    model_usage: Optional[Dict] = field(default_factory=lambda: {"claude-sonnet-4-20250514": {"input_tokens": 1000}})
    permission_denials: Optional[List] = None
    errors: Optional[List] = None
    uuid: Optional[str] = None
    content: List = field(default_factory=list)


# Assign real dataclass types to the SDK mock module so isinstance() works
_sdk_mock.TextBlock = _MockTextBlock
_sdk_mock.ToolUseBlock = _MockToolUseBlock
_sdk_mock.ThinkingBlock = _MockThinkingBlock
_sdk_mock.ToolResultBlock = _MockToolResultBlock
_sdk_mock.ResultMessage = _MockResultMessage
_sdk_mock.SystemMessage = _MockSystemMessage
_sdk_mock.TaskStartedMessage = _MockTaskStartedMessage
_sdk_mock.TaskProgressMessage = _MockTaskProgressMessage
_sdk_mock.TaskNotificationMessage = _MockTaskNotificationMessage
_sdk_mock.RateLimitEvent = _MockRateLimitEvent

# AssistantMessage and UserMessage need to be real classes for isinstance checks
@dataclass
class _MockAssistantMessage:
    content: list = field(default_factory=list)

@dataclass
class _MockUserMessage:
    content: list = field(default_factory=list)

_sdk_mock.AssistantMessage = _MockAssistantMessage
_sdk_mock.UserMessage = _MockUserMessage

# Now safe to import the session module
import src.ui.session as session_module  # noqa: E402
from src.ui.session import (  # noqa: E402
    SessionInfo,
    WorkflowStatus,
    _hec_write_message,
    _route_sdk_message,
)

# Patch session module's type references so isinstance() works even when
# test_hook_callbacks.py loaded first and injected MagicMock stubs.
session_module.AssistantMessage = _MockAssistantMessage
session_module.UserMessage = _MockUserMessage
session_module.ResultMessage = _MockResultMessage
session_module.TextBlock = _MockTextBlock
session_module.ToolUseBlock = _MockToolUseBlock
session_module.ThinkingBlock = _MockThinkingBlock
session_module.ToolResultBlock = _MockToolResultBlock
session_module.SystemMessage = _MockSystemMessage
session_module.TaskStartedMessage = _MockTaskStartedMessage
session_module.TaskProgressMessage = _MockTaskProgressMessage
session_module.TaskNotificationMessage = _MockTaskNotificationMessage
session_module.RateLimitEvent = _MockRateLimitEvent


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_session():
    """Create a minimal SessionInfo for testing."""
    return SessionInfo(
        session_id="test-msg-123",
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
    writer._post = AsyncMock()
    mock_settings = MagicMock()
    mock_settings.gateway.hec_verbose = True  # Allow D-33 dual-writes in tests
    with patch.object(session_module, "_hec_writer", writer), \
         patch("src.ui.session.get_settings", return_value=mock_settings):
        yield writer


@pytest.fixture
def capture_enqueue(mock_session, monkeypatch):
    """Capture _enqueue_event calls to verify SSE emissions."""
    captured = []

    async def _fake_enqueue(session, event_type, payload):
        captured.append({"type": event_type, "payload": payload})

    monkeypatch.setattr(session_module, "_enqueue_event", _fake_enqueue)
    return captured


# ---------------------------------------------------------------------------
# _hec_write_message helper tests
# ---------------------------------------------------------------------------

class TestHecWriteMessage:
    """Tests for the _hec_write_message fire-and-forget helper."""

    def test_hec_write_message_exists_and_callable(self):
        """_hec_write_message is importable and callable."""
        assert callable(_hec_write_message)

    def test_hec_write_message_noop_when_no_writer(self, mock_session):
        """_hec_write_message does nothing when _hec_writer is None."""
        with patch.object(session_module, "_hec_writer", None):
            # Should not raise
            _hec_write_message(mock_session, "thinking", {"key": "value"})

    @pytest.mark.asyncio
    async def test_hec_write_message_correct_sourcetype(self, mock_session, mock_hec_writer):
        """_hec_write_message calls send_event with sourcetype='ninja:agent:message'."""
        _hec_write_message(mock_session, "thinking", {"test": True})
        await asyncio.sleep(0.05)
        mock_hec_writer.send_event.assert_called_once()
        call_kwargs = mock_hec_writer.send_event.call_args
        assert call_kwargs.kwargs.get("sourcetype") == "ninja:agent:message"

    @pytest.mark.asyncio
    async def test_hec_write_message_common_fields(self, mock_session, mock_hec_writer):
        """_hec_write_message constructs event with common fields + message_type + payload."""
        _hec_write_message(mock_session, "test_type", {"extra_field": "val"})
        await asyncio.sleep(0.05)
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["session_id"] == "test-msg-123"
        assert event["agent_name"] == "dash:studio:create"
        assert event["step_name"] == "Builder"
        assert event["splunk_user"] == "admin"
        assert event["message_type"] == "test_type"
        assert event["extra_field"] == "val"
        assert "timestamp" in event
        assert "duration_ms" in event

    def test_hec_write_message_uses_create_task(self):
        """_hec_write_message source contains asyncio.create_task for fire-and-forget."""
        source = inspect.getsource(_hec_write_message)
        assert "asyncio.create_task" in source


# ---------------------------------------------------------------------------
# MSG-01: ThinkingBlock
# ---------------------------------------------------------------------------

class TestMSG01Thinking:
    """MSG-01: ThinkingBlock -> HEC event with thinking_preview + thinking_length."""

    @pytest.mark.asyncio
    async def test_thinking_block_produces_hec_event(self, mock_session, mock_hec_writer):
        """ThinkingBlock with short thinking produces HEC event."""
        msg = _MockAssistantMessage(content=[_MockThinkingBlock(thinking="reasoning text")])
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        mock_hec_writer.send_event.assert_called()
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["message_type"] == "thinking"
        assert event["thinking_preview"] == "reasoning text"
        assert event["thinking_length"] == len("reasoning text")

    @pytest.mark.asyncio
    async def test_thinking_block_truncates_at_500(self, mock_session, mock_hec_writer):
        """ThinkingBlock with thinking longer than 500 chars truncates preview."""
        long_text = "A" * 800
        msg = _MockAssistantMessage(content=[_MockThinkingBlock(thinking=long_text)])
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        event = mock_hec_writer.send_event.call_args.args[0]
        assert len(event["thinking_preview"]) == 500
        assert event["thinking_length"] == 800

    @pytest.mark.asyncio
    async def test_thinking_block_no_sse(self, mock_session, mock_hec_writer, capture_enqueue):
        """ThinkingBlock does NOT produce any SSE event."""
        msg = _MockAssistantMessage(content=[_MockThinkingBlock(thinking="reasoning")])
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        # No SSE events should be captured for ThinkingBlock
        assert all(e["type"] != "thinking" for e in capture_enqueue)


# ---------------------------------------------------------------------------
# MSG-02: ToolResultBlock
# ---------------------------------------------------------------------------

class TestMSG02ToolResult:
    """MSG-02: ToolResultBlock -> HEC event with result_preview, result_size, is_error."""

    @pytest.mark.asyncio
    async def test_tool_result_string_content(self, mock_session, mock_hec_writer):
        """ToolResultBlock with string content produces correct HEC event."""
        msg = _MockUserMessage(content=[
            _MockToolResultBlock(tool_use_id="tu_1", content="result output text", is_error=False)
        ])
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        mock_hec_writer.send_event.assert_called()
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["message_type"] == "tool_result"
        assert event["result_preview"] == "result output text"
        assert event["result_size"] == len("result output text")
        assert event["is_error"] is False

    @pytest.mark.asyncio
    async def test_tool_result_is_error_true(self, mock_session, mock_hec_writer):
        """ToolResultBlock with is_error=True produces event with is_error=True."""
        msg = _MockUserMessage(content=[
            _MockToolResultBlock(tool_use_id="tu_2", content="error msg", is_error=True)
        ])
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["is_error"] is True

    @pytest.mark.asyncio
    async def test_tool_result_content_none(self, mock_session, mock_hec_writer):
        """ToolResultBlock with content=None produces result_preview='' and result_size=0."""
        msg = _MockUserMessage(content=[
            _MockToolResultBlock(tool_use_id="tu_3", content=None, is_error=False)
        ])
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["result_preview"] == ""
        assert event["result_size"] == 0


# ---------------------------------------------------------------------------
# MSG-03: Task messages
# ---------------------------------------------------------------------------

class TestMSG03TaskMessages:
    """MSG-03: TaskStarted/Progress/Notification -> HEC events + SSE for progress."""

    @pytest.mark.asyncio
    async def test_task_started_fields(self, mock_session, mock_hec_writer):
        """TaskStartedMessage produces HEC event with task_id, description, task_type."""
        msg = _MockTaskStartedMessage(
            task_id="task-abc",
            description="Building dashboard",
            task_type="agent",
            tool_use_id="tu_5",
        )
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        mock_hec_writer.send_event.assert_called()
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["message_type"] == "task_started"
        assert event["task_id"] == "task-abc"
        assert event["description"] == "Building dashboard"
        assert event["task_type"] == "agent"
        assert event["tool_use_id"] == "tu_5"

    @pytest.mark.asyncio
    async def test_task_progress_fields(self, mock_session, mock_hec_writer):
        """TaskProgressMessage produces HEC event with task_id, description, usage fields."""
        msg = _MockTaskProgressMessage(
            task_id="task-abc",
            description="Analyzing sources",
            last_tool_name="Read",
            usage={"total_tokens": 5000, "tool_uses": 3, "duration_ms": 12000},
        )
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["message_type"] == "task_progress"
        assert event["task_id"] == "task-abc"
        assert event["description"] == "Analyzing sources"
        assert event["last_tool_name"] == "Read"
        assert event["input_tokens"] == 5000
        assert event["tool_uses"] == 3
        assert event["duration_ms_task"] == 12000

    @pytest.mark.asyncio
    async def test_task_progress_emits_sse(self, mock_session, mock_hec_writer, capture_enqueue):
        """TaskProgressMessage also enqueues SSE 'subagent_progress' event."""
        msg = _MockTaskProgressMessage(
            task_id="task-abc",
            description="Testing SPL",
            last_tool_name="Bash",
            usage={"total_tokens": 2000, "tool_uses": 1, "duration_ms": 5000},
        )
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        # Check SSE events
        sse_events = [e for e in capture_enqueue if e["type"] == "subagent_progress"]
        assert len(sse_events) == 1
        payload = sse_events[0]["payload"]
        assert payload["last_tool_name"] == "Bash"
        assert payload["description"] == "Testing SPL"
        assert payload["task_id"] == "task-abc"

    @pytest.mark.asyncio
    async def test_task_notification_fields(self, mock_session, mock_hec_writer):
        """TaskNotificationMessage produces HEC event with task_status, task_summary."""
        msg = _MockTaskNotificationMessage(
            task_id="task-abc",
            status="completed",
            summary="Built 12 panels",
            output_file="/output/result.json",
        )
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["message_type"] == "task_notification"
        assert event["task_id"] == "task-abc"
        assert event["task_status"] == "completed"
        assert event["task_summary"] == "Built 12 panels"
        assert event["output_file"] == "/output/result.json"

    @pytest.mark.asyncio
    async def test_task_notification_with_usage(self, mock_session, mock_hec_writer):
        """TaskNotificationMessage with usage dict includes token counts."""
        msg = _MockTaskNotificationMessage(
            task_id="task-abc",
            status="completed",
            summary="Done",
            output_file="",
            usage={"total_tokens": 8000, "tool_uses": 10, "duration_ms": 30000},
        )
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["input_tokens"] == 8000
        assert event["tool_uses"] == 10


# ---------------------------------------------------------------------------
# MSG-04: RateLimitEvent
# ---------------------------------------------------------------------------

class TestMSG04RateLimit:
    """MSG-04: RateLimitEvent -> HEC event with status, utilization, resets_at."""

    @pytest.mark.asyncio
    async def test_rate_limit_basic(self, mock_session, mock_hec_writer):
        """RateLimitEvent produces HEC event with message_type='rate_limit'."""
        info = _MockRateLimitInfo(status="allowed_warning", utilization=0.85)
        msg = _MockRateLimitEvent(rate_limit_info=info)
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        mock_hec_writer.send_event.assert_called()
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["message_type"] == "rate_limit"
        assert event["status"] == "allowed_warning"
        assert event["utilization"] == 0.85

    @pytest.mark.asyncio
    async def test_rate_limit_all_fields(self, mock_session, mock_hec_writer):
        """RateLimitEvent includes all fields from RateLimitInfo."""
        info = _MockRateLimitInfo(
            status="rejected",
            utilization=1.0,
            resets_at=1700000000,
            rate_limit_type="token",
            overage_status="exceeded",
        )
        msg = _MockRateLimitEvent(rate_limit_info=info)
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        event = mock_hec_writer.send_event.call_args.args[0]
        assert event["status"] == "rejected"
        assert event["utilization"] == 1.0
        assert event["resets_at"] == 1700000000
        assert event["rate_limit_type"] == "token"
        assert event["overage_status"] == "exceeded"


# ---------------------------------------------------------------------------
# MSG-05: ResultMessage enhanced fields
# ---------------------------------------------------------------------------

class TestMSG05ResultEnhanced:
    """MSG-05: ResultMessage HEC write includes num_turns, stop_reason, cost, duration_api_ms."""

    @pytest.mark.asyncio
    async def test_result_enhanced_fields(self, mock_session, mock_hec_writer):
        """ResultMessage HEC write includes all enhanced fields."""
        msg = _MockResultMessage(
            is_error=False,
            num_turns=12,
            stop_reason="end_turn",
            total_cost_usd=0.45,
            duration_ms=180000,
            duration_api_ms=120000,
            usage={"input_tokens": 50000, "output_tokens": 8000},
            model_usage={"claude-sonnet-4-20250514": {"input_tokens": 50000}},
            result="Build complete",
        )
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        # Find the _hec_write_message call (sourcetype=ninja:agent:message)
        message_calls = [
            c for c in mock_hec_writer.send_event.call_args_list
            if c.kwargs.get("sourcetype") == "ninja:agent:message"
        ]
        assert len(message_calls) >= 1, "Expected at least 1 HEC write with ninja:agent:message"
        event = message_calls[0].args[0]
        assert event["message_type"] == "result"
        assert event["num_turns"] == 12
        assert event["stop_reason"] == "end_turn"
        assert event["total_cost_usd"] == 0.45
        assert event["duration_api_ms"] == 120000

    @pytest.mark.asyncio
    async def test_result_error_case_unchanged(self, mock_session, mock_hec_writer, capture_enqueue):
        """ResultMessage error case still produces error SSE event."""
        msg = _MockResultMessage(
            is_error=True,
            result="Something broke",
            num_turns=3,
            stop_reason="error",
            total_cost_usd=0.10,
            duration_ms=5000,
            duration_api_ms=3000,
            usage={"input_tokens": 1000, "output_tokens": 200},
            model_usage={"claude-sonnet-4-20250514": {"input_tokens": 1000}},
        )
        await _route_sdk_message(msg, mock_session)
        await asyncio.sleep(0.05)
        # Should have error SSE event
        error_events = [e for e in capture_enqueue if e["type"] == "error"]
        assert len(error_events) == 1
        assert error_events[0]["payload"]["message"] == "Something broke"
