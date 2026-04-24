"""Tests for _emit_build_output SSE event emission (D-04, Phase 53).

Verifies that build output XML content is delivered via SSE events
instead of being deployed directly to Splunk by the gateway.
"""

from __future__ import annotations

import asyncio
import tempfile
import pathlib
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.ui.session import _emit_build_output, SessionInfo, WorkflowStatus


@pytest.fixture
def mock_session():
    """Create a minimal SessionInfo with an event queue for testing."""
    session = MagicMock(spec=SessionInfo)
    session.session_id = "test-session-123"
    session.event_counter = 0
    session.event_buffer = []
    session.event_queue = asyncio.Queue()
    session.command = "dash:studio:create"
    session.current_step = "Deploy"
    session.splunk_user = "admin"
    session.status = WorkflowStatus.RUNNING
    session.started_at = MagicMock()
    session.started_at.timestamp.return_value = 1000.0
    return session


@pytest.mark.asyncio
async def test_build_output_emits_xml_content(mock_session):
    """D-04: build_output SSE event must contain full XML payload."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test XML file
        xml_dir = pathlib.Path(tmpdir) / "projects" / "test" / "dashboards"
        xml_dir.mkdir(parents=True)
        xml_file = xml_dir / "my-dash--theme--v1--abc12345.xml"
        xml_content = '<dashboard version="2"><label>Test</label></dashboard>'
        xml_file.write_text(xml_content, encoding="utf-8")

        rel_path = "projects/test/dashboards/my-dash--theme--v1--abc12345.xml"
        await _emit_build_output(mock_session, rel_path, tmpdir)

    # Verify event was queued
    assert not mock_session.event_queue.empty()
    event = await mock_session.event_queue.get()
    assert event["type"] == "build_output"
    assert event["content"] == xml_content
    assert event["view_name"] == "my-dash--theme--v1--abc12345"
    assert event["file_type"] == "xml"
    assert event["app"] == "Splunk_Ninja"
    assert event["file_path"] == rel_path


@pytest.mark.asyncio
async def test_build_output_includes_json_companion(mock_session):
    """build_output event includes JSON companion content when available."""
    with tempfile.TemporaryDirectory() as tmpdir:
        xml_dir = pathlib.Path(tmpdir) / "projects" / "test" / "dashboards"
        xml_dir.mkdir(parents=True)
        xml_file = xml_dir / "dash--theme--v1--abc12345.xml"
        json_file = xml_dir / "dash--theme--v1--abc12345.json"
        xml_file.write_text("<dashboard/>", encoding="utf-8")
        json_file.write_text('{"dataSources":{}}', encoding="utf-8")

        await _emit_build_output(
            mock_session,
            "projects/test/dashboards/dash--theme--v1--abc12345.xml",
            tmpdir,
        )

    event = await mock_session.event_queue.get()
    assert event["json_content"] == '{"dataSources":{}}'


@pytest.mark.asyncio
async def test_build_output_missing_xml_no_event(mock_session):
    """No event emitted when XML file does not exist."""
    with tempfile.TemporaryDirectory() as tmpdir:
        await _emit_build_output(
            mock_session,
            "projects/test/dashboards/nonexistent.xml",
            tmpdir,
        )
    assert mock_session.event_queue.empty()


@pytest.mark.asyncio
async def test_no_splunk_password_in_build_output(mock_session):
    """D-03: _emit_build_output must never call Splunk REST with SPLUNK_PASSWORD."""
    with tempfile.TemporaryDirectory() as tmpdir:
        xml_dir = pathlib.Path(tmpdir) / "projects" / "test" / "dashboards"
        xml_dir.mkdir(parents=True)
        (xml_dir / "test.xml").write_text("<dashboard/>", encoding="utf-8")

        # Patch httpx to detect any outbound HTTP calls
        with patch("httpx.AsyncClient") as mock_httpx:
            await _emit_build_output(
                mock_session,
                "projects/test/dashboards/test.xml",
                tmpdir,
            )
            # httpx.AsyncClient should never be instantiated
            mock_httpx.assert_not_called()
