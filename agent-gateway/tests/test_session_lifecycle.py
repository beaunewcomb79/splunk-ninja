"""
Tests for session.py Phase 24 lifecycle features:
  - ClaudeSDKClient context manager usage
  - Session timeout via asyncio.wait_for
  - Per-stage watchdog (_check_stage_timeout)
  - STAGE_TIMEOUTS constant
  - SessionInfo.client field
  - standalone query() removed
"""

from __future__ import annotations

import asyncio
import importlib
import inspect
import textwrap
from dataclasses import fields
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import src.ui.session as session_module
from src.ui.session import (
    STAGE_TIMEOUTS,
    SESSION_TIMEOUT,
    SessionInfo,
    WorkflowStatus,
    _check_stage_timeout,
)


# ---------------------------------------------------------------------------
# Test 1: ClaudeSDKClient context manager is used in _run_agent_task
# ---------------------------------------------------------------------------

def test_run_agent_task_uses_claude_sdk_client():
    """_run_agent_task source must contain 'async with ClaudeSDKClient'."""
    source = inspect.getsource(session_module._run_agent_task)
    assert "async with ClaudeSDKClient" in source, (
        "_run_agent_task must use ClaudeSDKClient as async context manager"
    )


def test_run_agent_task_no_standalone_query_import():
    """_run_agent_task must NOT import standalone query() from claude_agent_sdk."""
    source = inspect.getsource(session_module._run_agent_task)
    # Should not do: from claude_agent_sdk import query
    assert "import query" not in source, (
        "_run_agent_task must not import the standalone query() function"
    )


# ---------------------------------------------------------------------------
# Test 2: Session timeout wraps query loop with asyncio.wait_for
# ---------------------------------------------------------------------------

def test_run_agent_task_uses_asyncio_wait_for():
    """_run_agent_task source must contain asyncio.wait_for for session timeout."""
    source = inspect.getsource(session_module._run_agent_task)
    assert "asyncio.wait_for" in source, (
        "_run_agent_task must wrap query with asyncio.wait_for for timeout protection"
    )


def test_run_agent_task_handles_timeout_error():
    """_run_agent_task source must contain TimeoutError handling."""
    source = inspect.getsource(session_module._run_agent_task)
    assert "TimeoutError" in source, (
        "_run_agent_task must handle asyncio.TimeoutError from wait_for"
    )


# ---------------------------------------------------------------------------
# Test 3: Per-stage timeout watchdog — _check_stage_timeout helper
# ---------------------------------------------------------------------------

def test_check_stage_timeout_no_stage():
    """_check_stage_timeout does nothing when stage_started_at is None."""
    import time as _time

    session = SessionInfo(
        session_id="test",
        command="dash:studio:create",
        arguments="",
        started_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
    )
    session.stage_started_at = None
    session.current_step = None
    # Should not raise
    _check_stage_timeout(session)


def test_check_stage_timeout_within_limit():
    """_check_stage_timeout does not raise when elapsed < limit."""
    import time as _time
    import datetime

    session = SessionInfo(
        session_id="test",
        command="dash:studio:create",
        arguments="",
        started_at=datetime.datetime.now(datetime.timezone.utc),
    )
    # Set stage as just started (0 seconds ago)
    session.stage_started_at = _time.monotonic()
    session.current_step = "Builder"
    # Should not raise — Builder limit is 300s, 0s elapsed
    _check_stage_timeout(session)


def test_check_stage_timeout_exceeds_limit():
    """_check_stage_timeout raises asyncio.TimeoutError when elapsed > stage limit."""
    import time as _time
    import datetime

    session = SessionInfo(
        session_id="test",
        command="dash:studio:create",
        arguments="",
        started_at=datetime.datetime.now(datetime.timezone.utc),
    )
    # Set stage started far in the past (1 hour ago)
    session.stage_started_at = _time.monotonic() - 3600
    session.current_step = "Builder"
    with pytest.raises(asyncio.TimeoutError):
        _check_stage_timeout(session)


def test_check_stage_timeout_unknown_stage_falls_back_to_session_timeout():
    """_check_stage_timeout uses SESSION_TIMEOUT fallback for unknown stage names."""
    import time as _time
    import datetime

    session = SessionInfo(
        session_id="test",
        command="dash:studio:create",
        arguments="",
        started_at=datetime.datetime.now(datetime.timezone.utc),
    )
    # Unknown stage name
    session.stage_started_at = _time.monotonic() - (SESSION_TIMEOUT + 10)
    session.current_step = "UnknownStage"
    # Should raise because elapsed > SESSION_TIMEOUT fallback
    with pytest.raises(asyncio.TimeoutError):
        _check_stage_timeout(session)


# ---------------------------------------------------------------------------
# Test 4: stage_started_at resets on Agent dispatch in _route_sdk_message
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_route_sdk_message_resets_stage_timer_on_agent_dispatch():
    """_route_sdk_message resets session.stage_started_at when Agent tool is dispatched."""
    import time as _time
    import datetime

    session = SessionInfo(
        session_id="test",
        command="dash:studio:create",
        arguments="",
        started_at=datetime.datetime.now(datetime.timezone.utc),
    )
    session.stage_started_at = None

    # Build a mock AssistantMessage with an Agent ToolUseBlock
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = "Agent"
    tool_block.id = "tu_test_001"
    tool_block.input = {"agent_name": "Dashboard Builder"}

    message = MagicMock()
    message.content = [tool_block]
    message.model = "claude-opus-4"
    message.parent_tool_use_id = None

    before_call = _time.monotonic()
    from src.ui.session import _route_sdk_message
    await _route_sdk_message(message, session)
    after_call = _time.monotonic()

    assert session.stage_started_at is not None, (
        "stage_started_at must be set after Agent dispatch"
    )
    assert before_call <= session.stage_started_at <= after_call + 0.1, (
        "stage_started_at must be a recent monotonic timestamp"
    )


# ---------------------------------------------------------------------------
# Test 5: STAGE_TIMEOUTS constant
# ---------------------------------------------------------------------------

def test_stage_timeouts_contains_all_pipeline_steps():
    """STAGE_TIMEOUTS must define timeout values for all six pipeline stages."""
    from src.ui.session import PIPELINE_STEPS
    for step in PIPELINE_STEPS:
        assert step in STAGE_TIMEOUTS, (
            f"STAGE_TIMEOUTS missing entry for pipeline step '{step}'"
        )


def test_stage_timeouts_values():
    """STAGE_TIMEOUTS must have the specified per-stage values."""
    assert STAGE_TIMEOUTS["Builder"] == 300
    assert STAGE_TIMEOUTS["Optimizer"] == 180
    assert STAGE_TIMEOUTS["Viz Tuner"] == 120
    assert STAGE_TIMEOUTS["Theme Builder"] == 120
    assert STAGE_TIMEOUTS["Validator"] == 60
    assert STAGE_TIMEOUTS["Deploy"] == 60


def test_session_timeout_value():
    """SESSION_TIMEOUT must be 900 seconds (15 minutes)."""
    assert SESSION_TIMEOUT == 900


# ---------------------------------------------------------------------------
# Test 6: SessionInfo has client field
# ---------------------------------------------------------------------------

def test_session_info_has_client_field():
    """SessionInfo dataclass must have a 'client' field for ClaudeSDKClient."""
    field_names = {f.name for f in fields(SessionInfo)}
    assert "client" in field_names, (
        "SessionInfo must have a 'client' field for the ClaudeSDKClient instance"
    )


def test_session_info_client_defaults_none():
    """SessionInfo.client must default to None."""
    import datetime
    session = SessionInfo(
        session_id="test",
        command="dash:studio:create",
        arguments="",
        started_at=datetime.datetime.now(datetime.timezone.utc),
    )
    assert session.client is None


def test_session_info_has_stage_started_at_field():
    """SessionInfo dataclass must have a 'stage_started_at' field."""
    field_names = {f.name for f in fields(SessionInfo)}
    assert "stage_started_at" in field_names, (
        "SessionInfo must have a 'stage_started_at' field for per-stage timing"
    )


# ---------------------------------------------------------------------------
# Test 7: standalone query() import removed
# ---------------------------------------------------------------------------

def test_module_level_no_standalone_query_import():
    """Module-level source must not import standalone query from claude_agent_sdk."""
    source = inspect.getsource(session_module)
    # Must not have top-level: from claude_agent_sdk import query
    lines = source.split("\n")
    top_level_imports = [
        ln for ln in lines
        if ln.startswith("from claude_agent_sdk import") and "query" in ln
    ]
    assert len(top_level_imports) == 0, (
        f"Module must not import standalone query() at module level. "
        f"Found: {top_level_imports}"
    )
