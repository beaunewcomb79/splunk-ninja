"""Smoke tests verifying Phase 53 proxy endpoint deletion (D-07).

These tests confirm that all 9 REST proxy endpoints have been removed
from the gateway router and that kept endpoints still respond.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from src.ui.router import ui_router


@pytest.fixture
def client():
    """Minimal FastAPI app with the ui_router for route-existence tests."""
    app = FastAPI()
    app.include_router(ui_router)
    # Provide minimal app.state for endpoints that access it
    app.state.commands = []
    app.state.agents = []
    app.state.session_manager = None  # kept endpoints may check this
    return TestClient(app, raise_server_exceptions=False)


DELETED_ENDPOINTS = [
    ("POST", "/ui/deploy"),
    ("POST", "/ui/sync"),
    ("GET", "/ui/history"),
    ("GET", "/ui/builds"),
    ("POST", "/ui/builds"),
    ("DELETE", "/ui/builds/test-hash"),
    ("GET", "/ui/apps"),
    ("GET", "/ui/apps/search/views"),
    ("POST", "/ui/import-dashboard"),
]


@pytest.mark.parametrize("method,path", DELETED_ENDPOINTS)
def test_proxy_endpoints_removed(client, method, path):
    """D-07: proxy endpoint must return 404 or 405 (route not found)."""
    resp = getattr(client, method.lower())(path)
    assert resp.status_code in (404, 405), (
        f"{method} {path} returned {resp.status_code} — "
        f"proxy endpoint was NOT deleted (D-07 violation)"
    )


def test_health_endpoint_kept(client):
    """D-14: /ui/health must still respond with 200."""
    resp = client.get("/ui/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
