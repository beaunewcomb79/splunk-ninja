"""End-to-end tests for the FastAPI gateway using httpx.AsyncClient.

These tests bypass the real lifespan (no Splunk connection needed) by
patching the app's startup dependencies.  The gateway is tested at the
HTTP layer: routes, status codes, and response shapes.
"""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from src.agents.base import BaseModule
from src.router import HookRouter
from src.splunk.models import AlertPayload, ModuleResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_router(with_module: bool = True) -> HookRouter:
    """Build a HookRouter with an optional mock 'drift' module pre-registered."""
    router = HookRouter(max_concurrent=3)

    if with_module:
        class EchoModule(BaseModule):
            name = "drift"
            description = "Echo module for E2E tests"
            system_prompt = ""

            def __init__(self):
                self.settings = MagicMock()
                self.splunk = MagicMock()
                self.hec = MagicMock()
                self.logger = MagicMock()

            def get_tools(self) -> list:
                return []

            async def build_context(self, payload: AlertPayload) -> str:
                return "context"

            async def handle(self, payload: AlertPayload) -> ModuleResult:
                return ModuleResult(
                    module=self.name,
                    report_id=payload.report_id,
                    timestamp=datetime.now(timezone.utc),
                    severity="info",
                    summary="E2E mock completed.",
                )

        router.register(EchoModule())

    return router


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def patched_app():
    """
    Return the FastAPI app with its lifespan startup patched out.

    The app's ``lifespan`` function instantiates real clients; we replace it
    with a no-op that installs a mock router on ``app.state`` directly.
    """
    from src import main as main_module
    from contextlib import asynccontextmanager

    mock_router = _make_mock_router(with_module=True)
    mock_splunk = MagicMock()
    mock_splunk.close = AsyncMock()
    mock_hec = MagicMock()
    mock_hec.close = AsyncMock()

    @asynccontextmanager
    async def fake_lifespan(app):
        app.state.router = mock_router
        app.state.splunk = mock_splunk
        app.state.hec = mock_hec
        app.state.settings = MagicMock()
        yield

    # Swap the lifespan on the app temporarily
    original_router = main_module.app.router
    main_module.app.router_obj = main_module.app.router  # save

    # Patch the lifespan and recreate the app state
    with patch.object(main_module.app, "lifespan_context", fake_lifespan, create=True):
        # Directly set state without going through lifespan
        main_module.app.state.router = mock_router
        main_module.app.state.splunk = mock_splunk
        main_module.app.state.hec = mock_hec
        main_module.app.state.settings = MagicMock()
        yield main_module.app


@pytest.fixture
def patched_app_with_token():
    """App variant where GATEWAY_TOKEN is set to 'test-secret'."""
    from src import main as main_module
    from src.config import Settings, GatewayConfig, SplunkConfig, AnthropicConfig

    mock_router = _make_mock_router(with_module=True)
    mock_splunk = MagicMock()
    mock_splunk.close = AsyncMock()
    mock_hec = MagicMock()
    mock_hec.close = AsyncMock()

    # Build a real-ish settings object with a token set
    gw = MagicMock(spec=GatewayConfig)
    gw.token = "test-secret"
    gw.port = 8443
    gw.log_level = "INFO"
    gw.max_concurrent_agents = 3
    gw.max_payload_mb = 10.0

    mock_settings = MagicMock(spec=Settings)
    mock_settings.gateway = gw

    main_module.app.state.router = mock_router
    main_module.app.state.splunk = mock_splunk
    main_module.app.state.hec = mock_hec
    main_module.app.state.settings = mock_settings

    # Patch get_settings so verify_token sees our mock settings
    with patch("src.main.get_settings", return_value=mock_settings):
        yield main_module.app


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health_endpoint(patched_app):
    """GET /health returns 200 with status=ok."""
    async with AsyncClient(
        transport=ASGITransport(app=patched_app),
        base_url="http://test",
    ) as client:
        response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "service" in body


# ---------------------------------------------------------------------------
# Status endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_status_endpoint(patched_app):
    """GET /status returns module list and task queues."""
    async with AsyncClient(
        transport=ASGITransport(app=patched_app),
        base_url="http://test",
    ) as client:
        response = await client.get("/status")

    assert response.status_code == 200
    body = response.json()
    assert "modules" in body
    assert "running_tasks" in body
    assert "recent_tasks" in body
    assert "total_tasks" in body


@pytest.mark.asyncio
async def test_status_shows_registered_module(patched_app):
    """GET /status includes the 'drift' module that was registered."""
    async with AsyncClient(
        transport=ASGITransport(app=patched_app),
        base_url="http://test",
    ) as client:
        response = await client.get("/status")

    assert response.status_code == 200
    body = response.json()
    assert "drift" in body["modules"]


# ---------------------------------------------------------------------------
# POST /hooks/alert
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_hooks_alert_accepted(patched_app):
    """POST /hooks/alert with a known module returns 202 with task_id."""
    from src import main as main_module

    # Ensure auth is disabled for this test
    with patch("src.main.get_settings") as mock_gs:
        mock_settings = MagicMock()
        mock_settings.gateway.token = None
        mock_settings.gateway.max_payload_mb = 10.0
        mock_gs.return_value = mock_settings

        async with AsyncClient(
            transport=ASGITransport(app=patched_app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/hooks/alert",
                json={
                    "module": "drift",
                    "report_id": "rpt-e2e-001",
                    "search_name": "E2E Test Search",
                    "results": [{"status": "200", "count": "100"}],
                },
            )

    assert response.status_code == 202
    body = response.json()
    assert "task_id" in body
    assert body["status"] == "accepted"


@pytest.mark.asyncio
async def test_hooks_alert_unknown_module(patched_app):
    """POST /hooks/alert with unknown module returns 400."""
    with patch("src.main.get_settings") as mock_gs:
        mock_settings = MagicMock()
        mock_settings.gateway.token = None
        mock_settings.gateway.max_payload_mb = 10.0
        mock_gs.return_value = mock_settings

        async with AsyncClient(
            transport=ASGITransport(app=patched_app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/hooks/alert",
                json={
                    "module": "does_not_exist",
                    "report_id": "rpt-e2e-002",
                    "search_name": "Unknown Module Test",
                },
            )

    assert response.status_code == 400
    body = response.json()
    assert "detail" in body
    assert "does_not_exist" in body["detail"].lower() or "unknown" in body["detail"].lower()


@pytest.mark.asyncio
async def test_hooks_alert_invalid_payload(patched_app):
    """POST /hooks/alert with missing required fields returns 422."""
    with patch("src.main.get_settings") as mock_gs:
        mock_settings = MagicMock()
        mock_settings.gateway.token = None
        mock_settings.gateway.max_payload_mb = 10.0
        mock_gs.return_value = mock_settings

        async with AsyncClient(
            transport=ASGITransport(app=patched_app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/hooks/alert",
                json={"results": []},  # missing module, report_id, search_name
            )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Auth / token tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_auth_required_when_token_configured(patched_app_with_token):
    """POST /hooks/alert without Authorization header returns 401."""
    async with AsyncClient(
        transport=ASGITransport(app=patched_app_with_token),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/hooks/alert",
            json={
                "module": "drift",
                "report_id": "rpt-auth-001",
                "search_name": "Auth Test",
            },
        )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_auth_passes_with_correct_token(patched_app_with_token):
    """POST /hooks/alert with correct Bearer token returns 202."""
    async with AsyncClient(
        transport=ASGITransport(app=patched_app_with_token),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/hooks/alert",
            headers={"Authorization": "Bearer test-secret"},
            json={
                "module": "drift",
                "report_id": "rpt-auth-002",
                "search_name": "Auth Pass Test",
            },
        )

    assert response.status_code == 202


@pytest.mark.asyncio
async def test_auth_fails_with_wrong_token(patched_app_with_token):
    """POST /hooks/alert with wrong token returns 403."""
    async with AsyncClient(
        transport=ASGITransport(app=patched_app_with_token),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/hooks/alert",
            headers={"Authorization": "Bearer wrong-token"},
            json={
                "module": "drift",
                "report_id": "rpt-auth-003",
                "search_name": "Auth Fail Test",
            },
        )

    assert response.status_code == 403


# ---------------------------------------------------------------------------
# Convenience endpoints
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_hooks_drift_endpoint(patched_app):
    """POST /hooks/drift routes to drift module regardless of payload.module."""
    with patch("src.main.get_settings") as mock_gs:
        mock_settings = MagicMock()
        mock_settings.gateway.token = None
        mock_settings.gateway.max_payload_mb = 10.0
        mock_gs.return_value = mock_settings

        async with AsyncClient(
            transport=ASGITransport(app=patched_app),
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/hooks/drift",
                json={
                    "module": "anything",  # should be overridden to "drift"
                    "report_id": "rpt-drift-001",
                    "search_name": "Drift Endpoint Test",
                },
            )

    assert response.status_code == 202


# ---------------------------------------------------------------------------
# GET /modules
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_modules_endpoint(patched_app):
    """GET /modules returns list of registered modules."""
    async with AsyncClient(
        transport=ASGITransport(app=patched_app),
        base_url="http://test",
    ) as client:
        response = await client.get("/modules")

    assert response.status_code == 200
    body = response.json()
    assert "modules" in body
    assert "count" in body
    assert body["count"] == len(body["modules"])
