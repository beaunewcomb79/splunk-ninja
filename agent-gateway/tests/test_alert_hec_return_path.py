"""The alert action's per-connection HEC settings, from Splunk to the HEC write.

Alerts are built by the real ``ninja_ml_alert.py``, posted to the real FastAPI
app, and run by the real router and module agents.  Only the Claude loop is
replaced.  Findings land on local HTTP servers standing in for Splunk HEC.
"""

from __future__ import annotations

import asyncio
import importlib.util
import io
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from src.agents.data_quality import create_data_quality_agent
from src.agents.drift_agent import create_drift_agent
from src.agents.es_agent import create_es_agent
from src.agents.feedback import create_feedback_agent
from src.agents.ml_lifecycle import create_ml_lifecycle_agent
from src.config import GatewayConfig, Settings, SplunkConfig
from src.router import HookRouter
from src.splunk.models import AlertPayload

ALERT_SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "apps_source" / "Splunk_Ninja" / "bin" / "ninja_ml_alert.py"
)
FINDING = {
    "type": "mean_shift", "field": "bytes", "severity": "high", "description": "shifted",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class FakeHEC:
    """A local HEC endpoint that records what it receives."""

    def __init__(self) -> None:
        self.requests: list[SimpleNamespace] = []
        self.status = 200
        self.location = ""
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                auth = self.headers["Authorization"]
                fake.requests.append(SimpleNamespace(path=self.path, auth=auth, body=body))
                # Echo the credential, as a hostile or debugging endpoint might.
                reply = json.dumps({"text": f"echo {auth}", "code": 7}).encode()
                self.send_response(fake.status)
                if fake.location:
                    self.send_header("Location", fake.location)
                self.send_header("Content-Length", str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)

            def log_message(self, *_args) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def make_hec():
    servers: list[FakeHEC] = []

    def _make() -> FakeHEC:
        servers.append(FakeHEC())
        return servers[-1]

    yield _make
    for server in servers:
        server.close()


def _alert_body(monkeypatch, connection: dict, hec_token: str = "", name: str = "check",
                requested: str = "") -> dict:
    """Run the alert script against ``connection`` and return the JSON it posts."""
    spec = importlib.util.spec_from_file_location("ninja_ml_alert_hec", ALERT_SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    sent = []

    class _Response(io.BytesIO):
        status = 202

    def _capture(req, **_kwargs):
        sent.append(req)
        return _Response(b"{}")

    credentials = {f"{connection['name']}_hec": hec_token}
    with monkeypatch.context() as m:
        m.setattr(script, "get_connection", lambda *_: connection)
        m.setattr(script, "get_credential", lambda _key, user: credentials.get(user, ""))
        m.setattr(script.urllib.request, "urlopen", _capture)
        m.setattr(script.sys, "argv", ["ninja_ml_alert.py", "--execute"])
        m.setattr(script.sys, "stdin", io.StringIO(json.dumps({
            "session_key": "test",
            "search_name": name,
            "configuration": {
                "module": "drift", "connection": requested or connection["name"],
            },
        })))
        script.main()

    assert len(sent) == 1
    return json.loads(sent[0].data)


def _payload(hec: dict | None = None, **overrides) -> dict:
    body = {"module": "drift", "report_id": "r1", "search_name": "s1", "results": []}
    if hec is not None:
        body["hec"] = hec
    return {**body, **overrides}


def _settings(token: str = "gw-token", allowed: str = "") -> Settings:
    return Settings(
        splunk=SplunkConfig(host="splunk.internal", hec_port=8088, hec_token="global-token"),
        gateway=GatewayConfig(token=token, hec_allowed_hosts=allowed),
    )


def _tool(module, name: str):
    return next(t for t in module.get_tools() if t.name == name)


@pytest.fixture
def gateway(monkeypatch):
    """Build a client for the real app with ``modules`` registered on a real router."""
    from src import main

    def _build(*modules, settings: Settings | None = None):
        settings = settings or _settings()
        router = HookRouter(max_concurrent=5)
        for module in modules:
            router.register(module)
        monkeypatch.setattr(main, "get_settings", lambda: settings)
        monkeypatch.setattr(main.app.state, "router", router, raising=False)
        monkeypatch.setattr(main.app.state, "hec", AsyncMock(), raising=False)
        headers = {"Authorization": f"Bearer {settings.gateway.token}"}
        return AsyncClient(
            transport=ASGITransport(app=main.app), base_url="http://gateway", headers=headers
        )

    return _build


async def _finish_tasks() -> None:
    tasks = [t for t in asyncio.all_tasks() if t.get_name().startswith("agent:")]
    await asyncio.wait_for(asyncio.gather(*tasks), timeout=20)


# ---------------------------------------------------------------------------
# End to end
# ---------------------------------------------------------------------------


async def test_concurrent_alerts_write_to_their_own_connection(
    monkeypatch, gateway, make_hec, settings, caplog
):
    """Two connections and one without HEC settings run at once and never mix."""
    caplog.set_level(logging.DEBUG)
    global_hec = AsyncMock()
    module = create_drift_agent(settings, MagicMock(), global_hec)
    module.get_tools()  # the shared instance already has cached tools

    prompts: list[str] = []
    tool_results: list[str] = []
    barrier = threading.Barrier(3, timeout=15)

    def _fake_claude(context, tools):
        prompts.append(context)
        name = next(n for n in ("alpha", "beta", "plain") if f"({n})" in context)
        write = next(t for t in tools if t.name == "write_finding")
        for i in range(3):
            barrier.wait()  # keep all three alerts inside the loop together
            tool_results.append(write.call(
                {"finding_json": json.dumps({**FINDING, "report_id": name, "field": f"f{i}"})}
            ))
        return SimpleNamespace(
            content=[SimpleNamespace(text="done")],
            usage=SimpleNamespace(input_tokens=1, output_tokens=1),
        )

    monkeypatch.setattr(module, "_run_tool_loop", _fake_claude)

    servers = {"alpha": make_hec(), "beta": make_hec()}
    bodies = [
        _alert_body(
            monkeypatch,
            {"name": n, "hec_url": s.url, "hec_index": f"idx_{n}", "hec_verify_ssl": "false"},
            hec_token=f"secret-{n}",
            name=n,
        )
        for n, s in servers.items()
    ]
    bodies.append(_alert_body(monkeypatch, {"name": "plain", "hec_url": ""}, name="plain"))

    async with gateway(module) as client:
        responses = await asyncio.gather(*(client.post("/hooks/drift", json=b) for b in bodies))
        assert [r.status_code for r in responses] == [202, 202, 202]
        await _finish_tasks()
        visible = [(await client.get("/status")).text]
        for r in responses:
            task = await client.get(f"/tasks/{r.json()['task_id']}")
            assert task.json()["status"] == "completed", task.text
            visible.append(task.text)

    for name, server in servers.items():
        assert len(server.requests) == 3
        for request in server.requests:
            assert request.path == "/services/collector/event"
            assert request.auth == f"Splunk secret-{name}"
            assert request.body["index"] == f"idx_{name}"
            assert request.body["sourcetype"] == "ninja:drift:finding"
            assert request.body["event"]["report_id"] == name

    written = [c.kwargs["report_id"] for c in global_hec.send_finding.await_args_list]
    assert written == ["plain"] * 3
    assert module.hec is global_hec

    exposed = "\n".join([*visible, *prompts, *tool_results, caplog.text])
    assert "secret-" not in exposed


@pytest.mark.parametrize(
    ("factory", "tool", "args"),
    [
        (create_drift_agent, "write_finding", {"finding_json": json.dumps(FINDING)}),
        (create_data_quality_agent, "write_quality_finding", {"finding_json": json.dumps(FINDING)}),
        (create_ml_lifecycle_agent, "write_lifecycle_event",
         {"event_type": "trained", "model_id": "m1"}),
        (create_es_agent, "write_es_finding", {"finding_json": json.dumps(FINDING)}),
        (create_feedback_agent, "write_feedback_event",
         {"trigger_findings_json": "{}", "action_taken": "a", "result_summary": "b"}),
    ],
)
def test_every_module_uses_the_connection_writer(settings, make_hec, factory, tool, args):
    server = make_hec()
    module = factory(settings, MagicMock(), AsyncMock())
    payload = AlertPayload(**_payload({"url": server.url, "token": "t", "index": "mine"}))

    result = json.loads(_tool(module.for_payload(payload), tool).call(args))

    assert result["status"] == "ok"
    assert [r.body["index"] for r in server.requests] == ["mine"]
    module.hec.send_event.assert_not_awaited()
    module.hec.send_finding.assert_not_awaited()


def test_feedback_retrain_keeps_the_return_path(settings):
    """Work the feedback agent hands on still reports to the alert's connection."""
    module = create_feedback_agent(settings, MagicMock(), AsyncMock())
    router = MagicMock()
    router.dispatch = AsyncMock(return_value="task-1")
    module.set_router(router)
    payload = AlertPayload(**_payload({"url": "http://127.0.0.1:1", "token": "t"}))

    _tool(module.for_payload(payload), "trigger_model_retrain").call(
        {"model_id": "m1", "reason": "drift"}
    )

    assert router.dispatch.await_args.args[0].hec == payload.hec


# ---------------------------------------------------------------------------
# Absent or incomplete settings
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "hec",
    [None, {}, {"url": "", "token": "t"}, {"url": "https://h:8088", "token": ""}],
)
def test_incomplete_settings_use_the_global_writer(settings, hec):
    """The gateway's own token must never be paired with a URL from a request."""
    module = create_drift_agent(settings, MagicMock(), AsyncMock())
    payload = AlertPayload(**_payload(hec))
    assert payload.hec is None
    assert module.for_payload(payload) is module


def test_alert_action_omits_settings_without_a_token(monkeypatch):
    connection = {"name": "alpha", "hec_url": "https://h:8088"}
    assert "hec" not in _alert_body(monkeypatch, connection)


@pytest.mark.parametrize(
    ("stored", "expected"), [("true", True), (True, True), ("false", False), ("", False)]
)
def test_alert_action_sends_verify_ssl_as_a_boolean(monkeypatch, stored, expected):
    connection = {"name": "alpha", "hec_url": "https://h:8088", "hec_verify_ssl": stored}
    body = _alert_body(monkeypatch, connection, hec_token="t")
    assert body["hec"]["verify_ssl"] is expected


def test_token_belongs_to_the_connection_that_was_resolved(monkeypatch):
    """An unknown connection falls back to the default one, token included."""
    connection = {"name": "default", "hec_url": "https://h:8088"}
    body = _alert_body(monkeypatch, connection, hec_token="t", requested="missing")
    assert body["hec"]["token"] == "t"


@pytest.mark.parametrize(
    ("sent", "expected"), [(True, True), ("true", True), ("false", False), ("", False)]
)
async def test_verify_ssl_reaches_the_client(monkeypatch, sent, expected):
    """Strings and blanks are what already installed alert actions send."""
    from src.splunk import hec as hec_module

    client = MagicMock(side_effect=hec_module.httpx.ConnectError("stop"))
    monkeypatch.setattr(hec_module.httpx, "AsyncClient", client)
    path = AlertPayload(**_payload({"url": "https://h", "token": "t", "verify_ssl": sent})).hec
    with pytest.raises(hec_module.HECWriteError):
        await hec_module.ConnectionHECWriter(path).send_event({})
    assert client.call_args.kwargs["verify"] is expected


# ---------------------------------------------------------------------------
# The URL comes from the request
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "splunk:8088",
        "https://",
        "https://user:pw@h:8088",
        "https://h:8088/other/path",
        "https://h:8088?x=1",
        "https://h:8088#x",
        "https://h:99999",
        "https://allowed\\@evil:8088",
        "https://h\r\nX-Evil: 1",
    ],
)
def test_unsafe_urls_are_rejected(url):
    with pytest.raises(ValidationError):
        AlertPayload(**_payload({"url": url, "token": "t"}))


@pytest.mark.parametrize(
    ("url", "normalised"),
    [
        ("https://Splunk.Example:8088/", "https://splunk.example:8088"),
        ("https://hec.example", "https://hec.example:443"),
        ("http://[::1]:8088", "http://[::1]:8088"),
    ],
)
def test_urls_are_normalised(url, normalised):
    assert AlertPayload(**_payload({"url": url, "token": "t"})).hec.url == normalised


@pytest.mark.parametrize(
    ("url", "token", "allowed", "status"),
    [
        # Authenticated gateway with no allowlist trusts its callers.
        ("https://other:8088", "gw-token", "", 202),
        # An open gateway does not post findings wherever it is told.
        ("https://other:8088", "", "", 403),
        # Its own Splunk HEC endpoint is always fine; other ports on it are not.
        ("https://splunk.internal:8088", "", "", 202),
        ("https://splunk.internal:9200", "", "", 403),
        # The allowlist takes hosts or host:port, and binds even with a token.
        ("https://other:8088", "", "first, Other", 202),
        ("https://other:8088", "gw-token", "other:8088", 202),
        ("https://other:9999", "gw-token", "other:8088", 403),
        ("https://evil:8088", "gw-token", "other", 403),
    ],
)
async def test_return_path_host_policy(gateway, settings, url, token, allowed, status):
    module = create_drift_agent(settings, MagicMock(), AsyncMock())
    module.handle = AsyncMock()
    async with gateway(module, settings=_settings(token, allowed)) as client:
        resp = await client.post("/hooks/drift", json=_payload({"url": url, "token": "hush"}))
        await _finish_tasks()
    assert resp.status_code == status, resp.text
    assert module.handle.await_count == (1 if status == 202 else 0)
    assert "hush" not in resp.text


# ---------------------------------------------------------------------------
# The token stays private when things go wrong
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        # Pydantic reports the whole parent object as the input of a missing field.
        {"module": "drift", "search_name": "s", "hec": {"url": "https://h", "token": "hush"}},
        _payload({"url": "ftp://h", "token": "hush"}),
        _payload({"url": "https://h", "token": "hush\nhush"}),
    ],
)
async def test_validation_errors_do_not_echo_the_token(gateway, body):
    """The alert action logs the gateway's error body to index=_internal."""
    async with gateway() as client:
        resp = await client.post("/hooks/drift", json=body)
    assert resp.status_code == 422
    assert resp.json()["detail"][0]["msg"]
    assert "hush" not in resp.text


def test_token_is_masked_in_repr_and_json():
    payload = AlertPayload(**_payload({"url": "https://h", "token": "hush"}))
    assert "hush" not in repr(payload) + str(payload.model_dump()) + payload.model_dump_json()


@pytest.mark.parametrize("status", [400, 307])
def test_failed_write_is_reported_without_the_token(settings, make_hec, caplog, status):
    """No fallback to the global writer, no redirect, and no response text."""
    caplog.set_level(logging.DEBUG)
    elsewhere, server = make_hec(), make_hec()
    server.status = status
    server.location = f"{elsewhere.url}/services/collector/event" if status == 307 else ""
    module = create_drift_agent(settings, MagicMock(), AsyncMock())
    payload = AlertPayload(**_payload({"url": server.url, "token": "hush"}))

    result = _tool(module.for_payload(payload), "write_finding").call(
        {"finding_json": json.dumps(FINDING)}
    )

    assert json.loads(result)["status"] == "error"
    assert str(status) in result
    assert len(server.requests) == 1
    assert elsewhere.requests == []
    module.hec.send_finding.assert_not_awaited()
    assert "hush" not in result + caplog.text


def test_unreachable_hec_is_reported(settings):
    module = create_drift_agent(settings, MagicMock(), AsyncMock())
    payload = AlertPayload(**_payload({"url": "http://127.0.0.1:1", "token": "hush"}))
    result = _tool(module.for_payload(payload), "write_finding").call(
        {"finding_json": json.dumps(FINDING)}
    )
    assert json.loads(result)["status"] == "error"
    assert "hush" not in result
