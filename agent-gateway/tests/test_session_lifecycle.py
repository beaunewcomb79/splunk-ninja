"""Tests for the lifecycle of one agent run in src/ui/session.py.

``ClaudeSDKClient`` is replaced with a scripted fake; the messages it yields are
the real SDK dataclasses.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, ToolUseBlock
from fastapi import HTTPException

import src.ui.session as session_module
from src.ui.session import (
    SessionInfo,
    WorkflowSessionManager,
    WorkflowStatus,
    _route_sdk_message,
    _run_agent_task,
)


@pytest.fixture
def session() -> SessionInfo:
    return SessionInfo(
        session_id="test",
        command="dash:studio:create",
        arguments="error rates",
        started_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def fake_client(monkeypatch, session):
    """Install a scripted ClaudeSDKClient and return the class to configure."""

    class FakeClient:
        messages: list = []
        error: Exception | None = None
        prompts: list[str] = []
        exited = False
        client_during_run = None

        def __init__(self, options):
            self.options = options

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_exc):
            FakeClient.exited = True

        async def query(self, prompt):
            FakeClient.prompts.append(prompt)

        async def receive_response(self):
            FakeClient.client_during_run = session.client
            if FakeClient.error:
                raise FakeClient.error
            for message in FakeClient.messages:
                yield message

    FakeClient.prompts = []
    monkeypatch.setattr(session_module, "ClaudeSDKClient", FakeClient)
    monkeypatch.setattr(session_module, "_hec_writer", None)
    return FakeClient


def _result() -> ResultMessage:
    return ResultMessage(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=False,
        num_turns=1,
        session_id="sdk-1",
        result="done",
    )


# ---------------------------------------------------------------------------
# _run_agent_task
# ---------------------------------------------------------------------------


async def test_run_sends_slash_command_and_completes(session, fake_client, tmp_path):
    fake_client.messages = [_result()]

    await _run_agent_task(session, str(tmp_path))

    assert fake_client.prompts == ["/dash:studio:create error rates"]
    assert session.status == WorkflowStatus.COMPLETE
    assert session.event_buffer[-1]["type"] == "complete"


async def test_run_holds_client_only_while_running(session, fake_client, tmp_path):
    """The client is reachable for cancellation during the run, then closed and dropped."""
    fake_client.messages = [_result()]
    assert session.client is None

    await _run_agent_task(session, str(tmp_path))

    assert isinstance(fake_client.client_during_run, fake_client)
    assert fake_client.exited
    assert session.client is None
    assert session.finished_at is not None


async def test_run_without_result_is_an_error(session, fake_client, tmp_path):
    """A stream that ends with no ResultMessage must not leave the session running."""
    fake_client.messages = []

    await _run_agent_task(session, str(tmp_path))

    assert session.status == WorkflowStatus.ERROR
    assert session.event_buffer[-1]["type"] == "error"


async def test_run_reports_sdk_exception(session, fake_client, tmp_path):
    fake_client.error = RuntimeError("CLI exited")

    await _run_agent_task(session, str(tmp_path))

    assert session.status == WorkflowStatus.ERROR
    assert session.event_buffer[-1]["message"] == "CLI exited"
    assert session.client is None


# ---------------------------------------------------------------------------
# Stage tracking
# ---------------------------------------------------------------------------


async def test_agent_dispatch_sets_current_step(session):
    message = AssistantMessage(
        content=[
            ToolUseBlock(
                id="tu_1", name="Agent", input={"subagent_type": "Dashboard Builder"}
            )
        ],
        model="claude-test",
    )

    await _route_sdk_message(message, session)

    assert session.current_step == "Builder"


# ---------------------------------------------------------------------------
# WorkflowSessionManager
# ---------------------------------------------------------------------------


async def test_second_session_rejected_while_one_is_active(session, tmp_path):
    manager = WorkflowSessionManager(str(tmp_path))
    manager._session = session

    with pytest.raises(HTTPException) as exc_info:
        await manager.create_session("dash:studio:create", "another")

    assert exc_info.value.status_code == 409
