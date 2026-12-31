"""Gateway startup must not push anything to Splunk.

Phase 50 removed the dashboard push at boot and Phase 53 (D-06) removed the lookup
CSV deploy, so starting the gateway makes no HTTP request and runs no command, even
when the project tree holds files the old startup sync would have deployed.
"""

from __future__ import annotations

import asyncio
import logging
import pathlib
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI

import src.main as main_module


@pytest.fixture
def project_root(tmp_path: pathlib.Path, monkeypatch) -> pathlib.Path:
    """A project tree with a lookup and a dashboard ready to deploy."""
    project = tmp_path / "projects" / "TestProj"
    (project / "lookups").mkdir(parents=True)
    (project / "dashboards").mkdir()
    (project / "lookups" / "fake.csv").write_text("col1,col2\na,b\n")
    (project / "dashboards" / "test-dash--default--v1.xml").write_text("<dashboard/>")
    monkeypatch.setenv("NINJA_PROJECT_ROOT", str(tmp_path))
    return tmp_path


@pytest.fixture
def restore_loggers():
    """The lifespan attaches handlers to shared loggers and never removes them."""
    loggers = [logging.getLogger(n) for n in (None, "ninja", "claude_agent_sdk", "uvicorn.access")]
    saved = [(lg, lg.level, lg.handlers[:], lg.filters[:]) for lg in loggers]
    yield
    for lg, level, handlers, filters in saved:
        lg.setLevel(level)
        lg.handlers[:] = handlers
        lg.filters[:] = filters


async def test_startup_does_not_touch_splunk(project_root, restore_loggers, monkeypatch):
    requests: list[str] = []
    commands: list = []

    async def _record_request(_client, request, **_kwargs):
        requests.append(f"{request.method} {request.url}")
        raise httpx.ConnectError("blocked by test")

    def _record_command(args, *_rest, **_kwargs):
        commands.append(args)
        raise OSError("blocked by test")

    monkeypatch.setattr(httpx.AsyncClient, "send", _record_request)
    monkeypatch.setattr("subprocess.Popen", _record_command)
    # Telemetry and the interview warm-up are separate from deployment. The warm-up
    # would start a real claude process.
    monkeypatch.setattr(
        main_module, "HECLoggingHandler", lambda _cfg: MagicMock(level=logging.INFO)
    )
    warmup = AsyncMock()
    monkeypatch.setattr("src.ui.interview.run_interview_call", warmup)

    app = FastAPI()
    async with main_module.lifespan(app):
        await asyncio.sleep(0.05)  # let background startup tasks run
        assert app.state.session_manager._project_root == str(project_root)

    warmup.assert_awaited_once()
    assert requests == []
    assert commands == []
