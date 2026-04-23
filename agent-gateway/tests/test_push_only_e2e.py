"""
Phase 50 / Plan 01 — Per-build SYNC contract regression tests.

These tests lock in the PER-BUILD deploy contract (Phase 43 SYNC-01/02/03)
that must stay intact AFTER the Phase 50 startup-sync refactor:

  - SYNC-01: _auto_deploy_to_splunk repairs filesystem permissions
             (root:root 600 -> root:splunk 644) and POSTs views /_reload.
  - SYNC-02: SSE `complete` event carries a populated `deploy_url` field.
  - SYNC-03: Error-with-outputs branch still deploys partial XMLs and
             emits `deploy_url` + `output_files` on the `error` event.

Unlike test_startup_sync_removal.py (which tests the STARTUP path), this
module tests the per-build `_route_sdk_message` dispatch path — the sole
XML write path after Phase 50.

No real Splunk connection is required; httpx.AsyncClient + subprocess.run
are mocked.
"""

from __future__ import annotations

import asyncio
import os
import pathlib
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import ModuleType
from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Env vars required by src.config.SplunkConfig — set before importing session
# ---------------------------------------------------------------------------

os.environ.setdefault("SPLUNK_PASSWORD", "test-password")
os.environ.setdefault("SPLUNK_HEC_TOKEN", "test-hec-token")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-anthropic-key")


# ---------------------------------------------------------------------------
# Mock claude_agent_sdk (same pattern as test_message_routing.py)
# ---------------------------------------------------------------------------

_sdk_mock = sys.modules.get("claude_agent_sdk")
if _sdk_mock is None:
    _sdk_mock = ModuleType("claude_agent_sdk")
    sys.modules["claude_agent_sdk"] = _sdk_mock

for _name in [
    "ClaudeAgentOptions", "ClaudeSDKClient",
    "StreamEvent",
    "PermissionResultAllow", "PermissionResultDeny",
    "ToolPermissionContext", "query",
]:
    if not hasattr(_sdk_mock, _name):
        setattr(_sdk_mock, _name, MagicMock)

if not hasattr(_sdk_mock, "HookMatcher") or not callable(getattr(_sdk_mock, "HookMatcher", None)):
    class _MockHookMatcher:
        def __init__(self, matcher=None, hooks=None):
            self.matcher = matcher
            self.hooks = hooks or []
    _sdk_mock.HookMatcher = _MockHookMatcher


# ── Real mock dataclasses for isinstance() in _route_sdk_message ───────────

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
class _MockAssistantMessage:
    content: list = field(default_factory=list)
    model: str = "claude-test"
    parent_tool_use_id: Optional[str] = None


@dataclass
class _MockUserMessage:
    content: list = field(default_factory=list)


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
    result: Optional[str] = ""
    model_usage: Optional[Dict] = field(default_factory=lambda: {"claude-test": {"input_tokens": 1000}})
    permission_denials: Optional[List] = None
    errors: Optional[List] = None
    uuid: Optional[str] = None
    content: List = field(default_factory=list)


# Attach mock types to the SDK module for isinstance() to work.
_sdk_mock.TextBlock = _MockTextBlock
_sdk_mock.ToolUseBlock = _MockToolUseBlock
_sdk_mock.ThinkingBlock = _MockThinkingBlock
_sdk_mock.ToolResultBlock = _MockToolResultBlock
_sdk_mock.ResultMessage = _MockResultMessage
_sdk_mock.SystemMessage = _MockSystemMessage
_sdk_mock.AssistantMessage = _MockAssistantMessage
_sdk_mock.UserMessage = _MockUserMessage


# Stub other task/rate-limit types that session.py might import
@dataclass
class _StubTask(_MockSystemMessage):
    task_id: str = ""
    description: str = ""
_sdk_mock.TaskStartedMessage = _StubTask
_sdk_mock.TaskProgressMessage = _StubTask
_sdk_mock.TaskNotificationMessage = _StubTask


@dataclass
class _StubRateLimit:
    rate_limit_info: Any = None
    uuid: str = ""
    session_id: str = ""
_sdk_mock.RateLimitEvent = _StubRateLimit


# ---------------------------------------------------------------------------
# Now safe to import the session module
# ---------------------------------------------------------------------------

import src.ui.session as session_module  # noqa: E402
from src.ui.session import (  # noqa: E402
    SessionInfo,
    WorkflowStatus,
    _route_sdk_message,
)


# Fixture auto-applied to every test: repoint session.py's isinstance targets
# to OUR dataclasses. Other test modules (e.g., test_message_routing) set
# these refs to their own stub classes at import time; without this fixture,
# whichever test module loads last "wins" and the earlier module's tests
# silently fail (isinstance returns False).  monkeypatch restores originals
# after each test.
@pytest.fixture(autouse=True)
def _rebind_session_types(monkeypatch):
    monkeypatch.setattr(session_module, "AssistantMessage", _MockAssistantMessage)
    monkeypatch.setattr(session_module, "UserMessage", _MockUserMessage)
    monkeypatch.setattr(session_module, "ResultMessage", _MockResultMessage)
    monkeypatch.setattr(session_module, "TextBlock", _MockTextBlock)
    monkeypatch.setattr(session_module, "ToolUseBlock", _MockToolUseBlock)
    monkeypatch.setattr(session_module, "ThinkingBlock", _MockThinkingBlock)
    monkeypatch.setattr(session_module, "ToolResultBlock", _MockToolResultBlock)
    monkeypatch.setattr(session_module, "SystemMessage", _MockSystemMessage)
    monkeypatch.setattr(session_module, "TaskStartedMessage", _StubTask)
    monkeypatch.setattr(session_module, "TaskProgressMessage", _StubTask)
    monkeypatch.setattr(session_module, "TaskNotificationMessage", _StubTask)
    monkeypatch.setattr(session_module, "RateLimitEvent", _StubRateLimit)


# ---------------------------------------------------------------------------
# Recording fakes for httpx.AsyncClient and subprocess.run
# ---------------------------------------------------------------------------

_POST_CALLS: list[dict] = []


class _FakeResponse:
    def __init__(self, status_code: int = 200) -> None:
        self.status_code = status_code
        self.text = ""


class _FakeAsyncClient:
    """Stand-in for httpx.AsyncClient that records POSTs and returns 200s
    (so the update path in _auto_deploy_to_splunk is considered successful)."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._kwargs = kwargs

    async def __aenter__(self) -> "_FakeAsyncClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def post(self, url: str, **kwargs: Any) -> _FakeResponse:
        _POST_CALLS.append({"url": url, "kwargs": kwargs})
        return _FakeResponse(status_code=200)


_SUBPROCESS_CALLS: list[list[str]] = []


def _fake_subprocess_run(argv: list[str], *args: Any, **kwargs: Any) -> MagicMock:
    _SUBPROCESS_CALLS.append(list(argv))
    result = MagicMock()
    result.returncode = 0
    result.stdout = b""
    result.stderr = b""
    return result


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_project_root(tmp_path: pathlib.Path) -> pathlib.Path:
    """Build a temp project_root with a dashboard XML that _auto_deploy_to_splunk
    will read + upsert + reload."""
    (tmp_path / "projects" / "Test" / "dashboards").mkdir(parents=True, exist_ok=True)
    (tmp_path / "projects" / "Test" / "dashboards" / "test-dash--default--v1.xml").write_text(
        '<dashboard version="2"><label>Test</label></dashboard>\n',
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture
def mock_settings(monkeypatch: pytest.MonkeyPatch):
    """Stub get_settings() so _auto_deploy_to_splunk reads test values."""
    settings = MagicMock()
    settings.splunk.host = "splunk-test"
    settings.splunk.rest_port = 8089
    settings.splunk.username = "admin"
    settings.splunk.password = "secret"
    settings.gateway.hec_verbose = False
    monkeypatch.setattr(session_module, "get_settings", lambda: settings)
    return settings


@pytest.fixture
def mock_session() -> SessionInfo:
    """A minimal SessionInfo in RUNNING state."""
    return SessionInfo(
        session_id="test-e2e-001",
        command="dash:studio:create",
        arguments="test dashboard",
        started_at=datetime.now(timezone.utc),
        splunk_user="admin",
        current_step="Deploy",
    )


@pytest.fixture
def capture_events(monkeypatch: pytest.MonkeyPatch):
    """Capture SSE events emitted via _enqueue_event."""
    captured: list[dict] = []

    async def _fake_enqueue(session: SessionInfo, event_type: str, payload: dict) -> None:
        captured.append({"type": event_type, "payload": payload})

    monkeypatch.setattr(session_module, "_enqueue_event", _fake_enqueue)
    return captured


@pytest.fixture
def recording_http_and_subprocess(monkeypatch: pytest.MonkeyPatch):
    """Patch httpx.AsyncClient and subprocess.run globally so any import of
    either inside session.py + _auto_deploy_to_splunk resolves to our fakes."""
    _POST_CALLS.clear()
    _SUBPROCESS_CALLS.clear()
    # session.py does `import httpx` at module top, so patch the attribute
    # on the already-imported module.
    monkeypatch.setattr("httpx.AsyncClient", _FakeAsyncClient)
    monkeypatch.setattr(session_module.httpx, "AsyncClient", _FakeAsyncClient)
    # subprocess is imported inside _auto_deploy_to_splunk — patch globally
    monkeypatch.setattr("subprocess.run", _fake_subprocess_run)
    return {"posts": _POST_CALLS, "subprocess": _SUBPROCESS_CALLS}


# ---------------------------------------------------------------------------
# Test 1: Success branch — XML is deployed, permissions repaired, reload
# fired, `deploy_url` is populated on SSE `complete`
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_route_sdk_message_success_deploys_xml_with_perm_repair(
    tmp_project_root: pathlib.Path,
    mock_settings: MagicMock,
    mock_session: SessionInfo,
    capture_events: list[dict],
    recording_http_and_subprocess: dict,
) -> None:
    """A successful ResultMessage whose .result references an XML path triggers:

      - A POST to /data/ui/views/<view_name> (update path) OR /data/ui/views (create)
      - subprocess.run(["sudo", "chown", "root:splunk", <view_file>])
      - subprocess.run(["sudo", "chmod", "644", <view_file>])
      - A POST to /data/ui/views/_reload
      - An SSE `complete` event carrying `deploy_url` starting with "/en-US/app/Splunk_Ninja/"
    """
    xml_rel = "projects/Test/dashboards/test-dash--default--v1.xml"

    msg = _MockResultMessage(
        is_error=False,
        result=f"Dashboard built at {xml_rel} — verification passed.",
        num_turns=3,
        stop_reason="end_turn",
        total_cost_usd=0.12,
        duration_ms=5000,
        duration_api_ms=3000,
        usage={"input_tokens": 1000, "output_tokens": 200},
        model_usage={"claude-test": {"input_tokens": 1000}},
    )

    await _route_sdk_message(msg, mock_session, project_root=str(tmp_project_root))

    # ── Assertion 1: per-build views POST fired ────────────────────────────
    views_update_url = "/data/ui/views/test-dash--default--v1"
    views_create_url = "/data/ui/views"
    per_build_views_posts = [
        c for c in recording_http_and_subprocess["posts"]
        if c["url"].endswith(views_update_url)
        or c["url"].endswith(views_create_url)
    ]
    assert per_build_views_posts, (
        f"Expected at least one POST to {views_update_url} (update) or "
        f"{views_create_url} (create). All POST URLs: "
        f"{[c['url'] for c in recording_http_and_subprocess['posts']]}"
    )

    # ── Assertion 2: permission repair fired (chown + chmod) ───────────────
    expected_view_file = (
        "/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/"
        "test-dash--default--v1.xml"
    )
    chown_calls = [
        argv for argv in recording_http_and_subprocess["subprocess"]
        if argv == ["sudo", "chown", "root:splunk", expected_view_file]
    ]
    assert chown_calls, (
        f"Expected subprocess.run(['sudo', 'chown', 'root:splunk', "
        f"{expected_view_file!r}]) to have been called for per-build perm "
        f"repair. All subprocess calls: {recording_http_and_subprocess['subprocess']}"
    )

    chmod_calls = [
        argv for argv in recording_http_and_subprocess["subprocess"]
        if argv == ["sudo", "chmod", "644", expected_view_file]
    ]
    assert chmod_calls, (
        f"Expected subprocess.run(['sudo', 'chmod', '644', "
        f"{expected_view_file!r}]) to have been called for per-build perm "
        f"repair. All subprocess calls: {recording_http_and_subprocess['subprocess']}"
    )

    # ── Assertion 3: per-build views /_reload POST fired ────────────────────
    # Phase 50 startup deleted the startup-time views reload; the per-build
    # path in _auto_deploy_to_splunk is the sole views/_reload caller now.
    reload_posts = [
        c for c in recording_http_and_subprocess["posts"]
        if c["url"].endswith("/data/ui/views/_reload")
    ]
    assert reload_posts, (
        f"Expected at least one POST to /data/ui/views/_reload from the "
        f"per-build path. All POST URLs: "
        f"{[c['url'] for c in recording_http_and_subprocess['posts']]}"
    )

    # ── Assertion 4: SSE complete event carries deploy_url ─────────────────
    complete_events = [e for e in capture_events if e["type"] == "complete"]
    assert len(complete_events) == 1, (
        f"Expected exactly one SSE `complete` event; got {len(complete_events)}. "
        f"All events: {capture_events}"
    )
    payload = complete_events[0]["payload"]
    assert payload.get("deploy_url") is not None, (
        f"SSE `complete` event must have a non-null `deploy_url`. "
        f"Payload: {payload}"
    )
    assert payload["deploy_url"].startswith("/en-US/app/Splunk_Ninja/"), (
        f"`deploy_url` must start with '/en-US/app/Splunk_Ninja/'. "
        f"Got: {payload['deploy_url']!r}"
    )
    assert mock_session.status == WorkflowStatus.COMPLETE, (
        f"Session status must be COMPLETE; got {mock_session.status}"
    )


# ---------------------------------------------------------------------------
# Test 2: Error-with-outputs branch — partial XML is still deployed and
# `deploy_url` + `output_files` are emitted on SSE `error`
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_route_sdk_message_error_with_outputs_still_deploys(
    tmp_project_root: pathlib.Path,
    mock_settings: MagicMock,
    mock_session: SessionInfo,
    capture_events: list[dict],
    recording_http_and_subprocess: dict,
) -> None:
    """An error ResultMessage whose .result references a partial XML output:

      - Still calls _auto_deploy_to_splunk for each .xml path in the error text
      - Emits SSE `error` event carrying `deploy_url` + `output_files`
    """
    xml_rel = "projects/Test/dashboards/test-dash--default--v1.xml"

    msg = _MockResultMessage(
        is_error=True,
        result=f"Validation failed but partial output was written: {xml_rel}",
        num_turns=2,
        stop_reason="error",
        total_cost_usd=0.05,
        duration_ms=4000,
        duration_api_ms=2500,
        usage={"input_tokens": 500, "output_tokens": 120},
        model_usage={"claude-test": {"input_tokens": 500}},
    )

    await _route_sdk_message(msg, mock_session, project_root=str(tmp_project_root))

    # ── Assertion 1: per-build views POST still fired for partial XML ──────
    per_build_views_posts = [
        c for c in recording_http_and_subprocess["posts"]
        if "/data/ui/views" in c["url"] and not c["url"].endswith("/_reload")
    ]
    assert per_build_views_posts, (
        f"Expected at least one /data/ui/views upsert POST on the "
        f"error-with-outputs branch (Phase 43 P7). "
        f"All POSTs: {[c['url'] for c in recording_http_and_subprocess['posts']]}"
    )

    # ── Assertion 2: SSE `error` event carries deploy_url + output_files ───
    error_events = [e for e in capture_events if e["type"] == "error"]
    assert len(error_events) == 1, (
        f"Expected exactly one SSE `error` event; got {len(error_events)}. "
        f"All events: {capture_events}"
    )
    payload = error_events[0]["payload"]
    assert payload.get("deploy_url") is not None, (
        f"SSE `error` event must carry `deploy_url` when partial XMLs "
        f"were deployed. Payload: {payload}"
    )
    assert payload["deploy_url"].startswith("/en-US/app/Splunk_Ninja/"), (
        f"`deploy_url` must start with '/en-US/app/Splunk_Ninja/'. "
        f"Got: {payload['deploy_url']!r}"
    )
    assert xml_rel in payload.get("output_files", []), (
        f"SSE `error` event must carry `output_files` list including the partial "
        f"XML path {xml_rel!r}. Payload: {payload}"
    )
    assert mock_session.status == WorkflowStatus.ERROR, (
        f"Session status must be ERROR; got {mock_session.status}"
    )
