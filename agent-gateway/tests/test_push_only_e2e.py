"""Per-build delivery contract for ``_route_sdk_message``.

Since Phase 53 the gateway never writes to Splunk. When a run finishes, each
dashboard XML goes to the browser as a ``build_output`` event, and the React app
deploys it with the user's own session. ``test_session_build_output.py`` covers the
event's contents; these tests cover when it is sent.
"""

from __future__ import annotations

import pathlib
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from claude_agent_sdk import ResultMessage

import src.ui.session as session_module
from src.ui.session import SessionInfo, WorkflowStatus, _route_sdk_message

XML_PATH = "projects/Test/dashboards/test-dash--default--v1.xml"
XML = '<dashboard version="2"><label>Test</label></dashboard>\n'


@pytest.fixture
def project_root(tmp_path: pathlib.Path) -> str:
    xml_file = tmp_path / XML_PATH
    xml_file.parent.mkdir(parents=True)
    xml_file.write_text(XML, encoding="utf-8")
    return str(tmp_path)


@pytest.fixture
def session(monkeypatch) -> SessionInfo:
    monkeypatch.setattr(session_module, "_hec_writer", None)
    return SessionInfo(
        session_id="test-e2e-001",
        command="dash:studio:create",
        arguments="test dashboard",
        started_at=datetime.now(timezone.utc),
        splunk_user="admin",
    )


@pytest.fixture
def splunk_writes(monkeypatch) -> list[MagicMock]:
    """Trap the two ways the gateway used to write to Splunk."""
    http, run = MagicMock(), MagicMock()
    monkeypatch.setattr("httpx.AsyncClient", http)
    monkeypatch.setattr("subprocess.run", run)
    return [http, run]


def _result(*, is_error: bool, result: str) -> ResultMessage:
    return ResultMessage(
        subtype="error" if is_error else "success",
        duration_ms=5000,
        duration_api_ms=3000,
        is_error=is_error,
        num_turns=3,
        session_id="sdk-1",
        result=result,
    )


async def test_success_sends_xml_before_complete(project_root, session, splunk_writes):
    message = _result(is_error=False, result=f"Dashboard built at {XML_PATH} and verified.")

    await _route_sdk_message(message, session, project_root=project_root)

    output, complete = session.event_buffer
    assert output["type"] == "build_output"
    assert output["file_path"] == XML_PATH
    assert output["content"] == XML
    assert complete["type"] == "complete"
    assert complete["output_files"] == [XML_PATH]
    assert session.status == WorkflowStatus.COMPLETE
    for write in splunk_writes:
        write.assert_not_called()


async def test_error_still_sends_partial_xml(project_root, session, splunk_writes):
    """A failed run that wrote a dashboard still delivers it, ahead of the error."""
    message = _result(is_error=True, result=f"Validation failed, partial output: {XML_PATH}")

    await _route_sdk_message(message, session, project_root=project_root)

    output, error = session.event_buffer
    assert output["type"] == "build_output"
    assert output["content"] == XML
    assert error["type"] == "error"
    assert error["output_files"] == [XML_PATH]
    assert session.status == WorkflowStatus.ERROR
    for write in splunk_writes:
        write.assert_not_called()
