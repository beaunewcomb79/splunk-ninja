"""The run endpoints of EVENTS.md, over HTTP."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
from fastapi import FastAPI

from src.pipeline import events
from src.ui import router as router_mod
from tests.pipeline_fakes import ARGS, FakeSplunk, dashboard, make_manager, nothing, project, target, until, writes

AUTH = {"Authorization": "Bearer t0ken"}


class Ready:
    ok = True

    async def report(self):
        return {"ready": self.ok, "checks": {"kv_store": {"state": "ok" if self.ok else "error"}}}


@pytest.fixture
async def api(tmp_path, monkeypatch):
    root = project(tmp_path)
    settings = router_mod.get_settings()
    monkeypatch.setattr(settings.gateway, "token", "t0ken")
    manager, claude, _ = make_manager(root, [
        writes(root, dashboard()), nothing, nothing, writes(root, dashboard(colour="#112233")),
    ])
    app = FastAPI()
    app.include_router(router_mod.ui_router)
    app.state.runs, app.state.readiness, app.state.splunk = manager, Ready(), FakeSplunk()
    app.state.commands = [{"name": "dash:studio:create"}]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://gw") as client:
        client.app, client.root, client.claude = app, root, claude
        yield client
    await manager.shutdown()


async def start(api):
    res = await api.post("/ui/run", headers=AUTH, json={"command": "dash:studio:create", "arguments": ARGS})
    assert res.status_code == 200, res.text
    return res.json()["run_id"]


def frames(text):
    """Parse SSE text into (id, event, data) tuples."""
    out = []
    for block in text.split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines() if not line.startswith(":"))
        if fields:
            out.append((fields.get("id"), fields["event"], json.loads(fields["data"])))
    return out


async def test_every_run_endpoint_needs_the_token(api):
    for method, path in [
        ("POST", "/ui/run"), ("GET", "/ui/runs"), ("GET", "/ui/runs/active"), ("GET", "/ui/runs/x"),
        ("GET", "/ui/stream/x"), ("POST", "/ui/answer/x"), ("POST", "/ui/cancel/x"), ("GET", "/ui/runs/x/artifact"),
        ("POST", "/ui/runs/x/save-claim"), ("POST", "/ui/runs/x/save-result"), ("POST", "/ui/runs/x/resume"),
        ("GET", "/ui/ready"),
    ]:
        assert (await api.request(method, path)).status_code == 401, path
    assert (await api.get("/ui/stream/x?token=wrong")).status_code == 403


async def test_a_build_over_http(api):
    run_id = await start(api)
    log = api.app.state.runs.log(run_id)
    await until(lambda: log.last("artifact"))
    active = (await api.get("/ui/runs/active", headers=AUTH)).json()["run"]
    assert active["run_id"] == run_id and active["status"] == "saving"
    assert (await api.post(f"/ui/runs/{run_id}/save-claim", headers=AUTH, json={"client_id": "a"})).json() == {"granted": True}
    artifact = (await api.get(f"/ui/runs/{run_id}/artifact", headers=AUTH)).json()
    assert artifact["xml"].startswith("<dashboard") and artifact["usage"]["cost_usd"] > 0

    # The view was saved but its record was not: the run is not done, whatever "ok" says.
    half = {"client_id": "a", "ok": True, "view_saved": True, "record_saved": False, "error": "KV Store"}
    await api.post(f"/ui/runs/{run_id}/save-result", headers=AUTH, json=half)
    assert not log.finished
    await api.post(f"/ui/runs/{run_id}/save-result", headers=AUTH, json={**half, "record_saved": True, "error": None})
    await until(lambda: log.finished)
    assert (await api.get("/ui/runs/active", headers=AUTH)).json() == {"run": None}
    assert (await api.get("/ui/runs", headers=AUTH)).json()["runs"][0]["outcome"] == "success"

    everything = frames((await api.get(f"/ui/stream/{run_id}?token=t0ken")).text)
    assert [int(i) for i, _, _ in everything] == list(range(1, len(log.events) + 1))
    # Last-Event-ID, which the browser sends by itself, wins over the address.
    rest = frames((await api.get(f"/ui/stream/{run_id}?after=0", headers={**AUTH, "Last-Event-ID": "5"})).text)
    assert rest[0][0] == "6" and len(rest) == len(log.events) - 5


async def test_heartbeats_do_not_move_the_position(api, monkeypatch):
    monkeypatch.setattr(events, "HEARTBEAT_S", 0.05)
    run_id = await start(api)
    log = api.app.state.runs.log(run_id)
    await until(lambda: log.last("artifact"))
    reader = asyncio.create_task(api.get(f"/ui/stream/{run_id}", headers=AUTH))
    await asyncio.sleep(0.2)
    await api.post(f"/ui/cancel/{run_id}", headers=AUTH)
    beats = [f for f in frames((await reader).text) if f[1] == "heartbeat"]
    assert beats and all(i is None for i, _, _ in beats)


async def test_no_build_starts_while_a_required_check_fails(api):
    api.app.state.readiness.ok = False
    res = await api.post("/ui/run", headers=AUTH, json={"command": "dash:studio:create", "arguments": ARGS})
    assert res.status_code == 503 and res.json()["detail"]["error"] == "not_ready"
    assert not api.claude.prompts and not target(api.root).exists()


async def test_unknown_runs_and_paths_are_404(api):
    for run_id in ("nope", "..", "0" * 36):
        assert (await api.get(f"/ui/runs/{run_id}", headers=AUTH)).status_code == 404


async def test_the_screenshot_browser_only_opens_splunk_web(api, monkeypatch):
    from src.ui import screenshots
    api.app.include_router(screenshots.screenshots_router)
    monkeypatch.setattr(router_mod.get_settings().gateway, "cors_origins", ["http://splunk.test:8000"])
    opened = []

    async def capture(url, out_path, wait_ms):
        opened.append(url)
        out_path.write_bytes(b"png")

    monkeypatch.setattr(screenshots, "_playwright_capture", capture)
    for url in ("http://evil.test/login", "http://splunk.test:8000@evil.test/", "file:///etc/hosts"):
        res = await api.post("/ui/screenshots/playwright", headers=AUTH, json={"hash_id": "a", "url": url})
        assert res.status_code == 400, url
    res = await api.post("/ui/screenshots/playwright", headers=AUTH, json={"hash_id": "a", "url": "http://splunk.test:8000/en-US/app/x"})
    assert res.status_code == 200 and opened == ["http://splunk.test:8000/en-US/app/x"]
