"""Service behaviour: hang protection, readiness checks, and the access log."""

from __future__ import annotations

import asyncio
import logging
import time

import httpx
import pytest

from src import readiness as readiness_mod
from src.config import SplunkConfig
from src.main import _AccessLogFilter
from src.readiness import Readiness
from src.watchdog import Watchdog


async def test_watchdog_fires_when_the_loop_freezes():
    hangs: list[float] = []
    dog = Watchdog(limit_s=0.3, check_every_s=0.05, on_hang=hangs.append)
    dog.start()
    await asyncio.sleep(0.05)
    time.sleep(0.6)  # freeze the event loop on purpose
    dog.stop()
    assert hangs and hangs[0] > 0.3


async def test_watchdog_stays_quiet_while_the_loop_runs():
    hangs: list[float] = []
    dog = Watchdog(limit_s=1.5, check_every_s=0.05, on_hang=hangs.append)
    dog.start()
    await asyncio.sleep(2.0)
    dog.stop()
    assert hangs == []


def _splunk(monkeypatch, handler):
    real = httpx.AsyncClient

    def client(**kw):
        kw.pop("verify", None)
        return real(transport=httpx.MockTransport(handler), **kw)

    monkeypatch.setattr(readiness_mod.httpx, "AsyncClient", client)


@pytest.fixture
def ready(monkeypatch):
    r = Readiness(SplunkConfig(host="splunk.test", password="x"),
                  delivery_stats=lambda: {"sent": 5, "dropped": 0, "failing": False})

    async def signed_in():
        return {"state": "ok", "required": True, "message": "Claude is signed in.", "fix": None}

    monkeypatch.setattr(r, "_ask_claude", signed_in)
    return r


def _kv(status):
    return lambda req: httpx.Response(200, json={"entry": [{"content": {"current": {"status": status}}}]})


async def test_ready_when_everything_is_up(ready, monkeypatch):
    _splunk(monkeypatch, _kv("ready"))
    report = await ready.report()
    assert report["ready"] is True
    assert {c["state"] for c in report["checks"].values()} == {"ok"}


async def test_kv_store_down_blocks_builds_and_says_how_to_fix_it(ready, monkeypatch):
    _splunk(monkeypatch, _kv("failed"))
    report = await ready.report()
    assert report["ready"] is False
    kv = report["checks"]["kv_store"]
    assert kv["state"] == "error" and kv["required"]
    assert "splunk restart" in kv["fix"]
    assert report["checks"]["splunk"]["state"] == "ok"


async def test_splunk_unreachable_blocks_builds(ready, monkeypatch):
    def refuse(req):
        raise httpx.ConnectError("refused", request=req)

    _splunk(monkeypatch, refuse)
    report = await ready.report()
    assert report["ready"] is False
    assert report["checks"]["splunk"]["state"] == "error"


async def test_failing_log_delivery_warns_but_does_not_block(ready, monkeypatch):
    _splunk(monkeypatch, _kv("ready"))
    ready._delivery_stats = lambda: {"sent": 1, "dropped": 0, "failing": True}
    report = await ready.report()
    assert report["ready"] is True
    assert report["checks"]["log_delivery"]["state"] == "warn"


def test_access_log_hides_the_stream_token_and_drops_health_checks():
    def record(path):
        return logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                                 ("127.0.0.1:1", "GET", path, "1.1", 200), None)

    keep = record("/ui/stream/abc?token=s3cret&after=0")
    assert _AccessLogFilter().filter(keep) is True
    assert "s3cret" not in keep.getMessage()
    assert "token=***&after=0" in keep.getMessage()
    assert _AccessLogFilter().filter(record("/ui/health")) is False
