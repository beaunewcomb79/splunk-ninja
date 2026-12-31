"""Contract tests between the Splunk alert action and the gateway hook routes.

``ninja_ml_alert.py`` ships in the Splunk app and holds its own module-to-route
map.  These tests load that script, run it, and replay the request it sends
against the real FastAPI app, so a renamed route or payload field on either
side fails here instead of as a 404 inside Splunk.
"""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import urlsplit

import pytest
from starlette.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
ALERT_SCRIPT = REPO_ROOT / "apps_source" / "Splunk_Ninja" / "bin" / "ninja_ml_alert.py"


def _load_alert_action():
    spec = importlib.util.spec_from_file_location("ninja_ml_alert", ALERT_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


alert_action = _load_alert_action()

# "auto" has no module of its own; an unremarkable payload classifies as drift.
EXPECTED_MODULE = {
    "auto": "drift",
    "drift": "drift",
    "data_quality": "data_quality",
    "ml_lifecycle": "ml_lifecycle",
    "es": "es",
    "feedback": "feedback",
}


@pytest.fixture
def gateway(monkeypatch):
    """The real gateway app with auth off and a router that records dispatches."""
    from src.main import app, verify_token

    router = MagicMock()
    router.dispatch = AsyncMock(return_value="task-1")
    monkeypatch.setattr(app.state, "router", router, raising=False)
    monkeypatch.setattr(app.state, "hec", AsyncMock(), raising=False)
    monkeypatch.setitem(app.dependency_overrides, verify_token, lambda: None)
    # Not used as a context manager, so the real lifespan never starts.
    return TestClient(app), router


def _fire_alert(monkeypatch, module: str):
    """Run the alert script for ``module`` and return the request it sends."""
    sent = []

    class _Response(io.BytesIO):
        status = 202

    def _capture(req, **_kwargs):
        sent.append(req)
        return _Response(b"{}")

    monkeypatch.setattr(
        alert_action, "get_connection", lambda *_: alert_action._conf_defaults()
    )
    monkeypatch.setattr(alert_action, "get_credential", lambda *_: "")
    monkeypatch.setattr(alert_action.urllib.request, "urlopen", _capture)
    monkeypatch.setattr(alert_action.sys, "argv", ["ninja_ml_alert.py", "--execute"])
    monkeypatch.setattr(
        alert_action.sys,
        "stdin",
        io.StringIO(
            json.dumps(
                {
                    "session_key": "test",
                    "search_name": "Contract Check",
                    "configuration": {"module": module},
                }
            )
        ),
    )

    alert_action.main()

    assert len(sent) == 1
    return sent[0]


def test_every_alert_module_is_covered():
    """A module added to the alert action must be added to these tests."""
    assert set(alert_action.MODULE_ENDPOINTS) == set(EXPECTED_MODULE)


@pytest.mark.parametrize("module", sorted(alert_action.MODULE_ENDPOINTS))
def test_alert_reaches_matching_gateway_module(monkeypatch, gateway, module):
    client, router = gateway
    request = _fire_alert(monkeypatch, module)
    path = urlsplit(request.full_url).path

    resp = client.post(path, content=request.data, headers=dict(request.header_items()))

    assert resp.status_code == 202, f"{module} -> {path}: {resp.status_code} {resp.text}"
    dispatched = router.dispatch.await_args.args[0]
    assert dispatched.module == EXPECTED_MODULE[module]
    assert dispatched.search_name == "Contract Check"
