"""EventDelivery against a real HTTPS server that behaves like Splunk's HEC."""

from __future__ import annotations

import json
import logging
import pathlib
import shutil
import ssl
import subprocess
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from src.config import SplunkConfig
from src.splunk import redact as redact_module
from src.splunk.delivery import EventDelivery
from src.splunk.hec_logging import HECLoggingHandler
from src.splunk.redact import redact, register_secret

TOKEN = "11111111-2222-3333-4444-555555555555"
FAST = dict(flush_interval=0.05, spool_after=0.2, backoff_min=0.02, backoff_max=0.1,
            http_timeout=2.0)


@pytest.fixture(scope="module")
def tls(tmp_path_factory):
    """A server context with a throwaway self-signed certificate, like Splunk's own."""
    if not shutil.which("openssl"):
        pytest.skip("needs the openssl command")
    folder = tmp_path_factory.mktemp("tls")
    cert, key = folder / "cert.pem", folder / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", "/CN=localhost", "-keyout", str(key), "-out", str(cert)],
        check=True, capture_output=True,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    return context


class FakeHEC:
    """Indexes what it accepts. ``status`` is the answer to every request."""

    def __init__(self, context, port=0):
        self.status, self.code = 200, 0
        self.requests: list[int] = []  # events per request
        self.tokens: set[str] = set()
        self.events: list[dict] = []
        self.hold = threading.Event()  # cleared: requests wait before the answer
        self.hold.set()
        self._context, self.port = context, port
        self.up()

    def up(self):
        hec = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"])).decode()
                payloads = [json.loads(line) for line in body.split("\n")]
                hec.requests.append(len(payloads))
                hec.tokens.add(self.headers["Authorization"])
                hec.hold.wait(5)
                status, code = hec.status, hec.code
                if status == 200 and any(p["event"].get("poison") for p in payloads):
                    status, code = 400, 6
                if status == 200:
                    hec.events.extend(payloads)
                self.send_response(status)
                self.end_headers()
                self.wfile.write(json.dumps({"text": "x", "code": code}).encode())

            def log_message(self, *_):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self._server.handle_error = lambda *_: None
        self.port = self._server.server_address[1]
        self._server.socket = self._context.wrap_socket(self._server.socket, server_side=True)
        threading.Thread(target=self._server.serve_forever, args=(0.01,), daemon=True).start()

    def down(self):
        self._server.shutdown()
        self._server.server_close()

    def numbers(self):
        """The ``n`` of every indexed event, in the order they arrived."""
        return [p["event"]["n"] for p in self.events if "n" in p["event"]]

    def reports(self):
        return [p["event"] for p in self.events if p["event"].get("logger") == "ninja.delivery"]


@pytest.fixture
def hec(tls):
    server = FakeHEC(tls)
    yield server
    server.hold.set()
    server.down()


@pytest.fixture
def make(hec, tmp_path, monkeypatch):
    monkeypatch.setattr(redact_module, "_known", ())
    made = []

    def build(start=True, **options):
        config = SplunkConfig(
            host="127.0.0.1", hec_port=hec.port, password="",
            hec_token=options.pop("token", TOKEN), verify_ssl=options.pop("verify_ssl", False),
        )
        delivery = EventDelivery(config, tmp_path / "spool", **{**FAST, **options})
        made.append(delivery)
        if start:
            delivery.start()
        return delivery

    yield build
    for delivery in made:
        delivery.close(timeout=1)


def wait_for(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.005)


def files(tmp_path):
    return sorted((tmp_path / "spool").glob("*.jsonl"))


def numbers_on_disk(tmp_path):
    events = [json.loads(line)["event"] for f in files(tmp_path)
              for line in f.read_text().splitlines()]
    return [event["n"] for event in events if "n" in event]


class Recorder(list):
    """A list that calls back after each batch it receives."""

    def __init__(self, callback):
        super().__init__()
        self._callback = callback

    def extend(self, items):
        super().extend(items)
        self._callback()


# -- sending ------------------------------------------------------------------


def test_events_arrive_in_batches_with_their_metadata(hec, make):
    delivery = make(start=False)
    for n in range(250):
        delivery.send("ninja:run", {"n": n}, ts=1000.5 + n)
    delivery.start()
    wait_for(lambda: delivery.stats()["sent"] == 250)

    assert hec.requests == [100, 100, 50]
    assert hec.numbers() == list(range(250))
    first = hec.events[0]
    assert (first["index"], first["sourcetype"], first["time"]) == ("ninja", "ninja:run", 1000.5)
    assert hec.tokens == {f"Splunk {TOKEN}"}
    assert len({p["event"]["event_id"] for p in hec.events}) == 250
    assert delivery.stats() == {"queued": 0, "sent": 250, "retried": 0, "dropped": 0,
                                "spooled": 0, "failing": False, "last_error": None}


def test_long_values_are_written_after_short_ones(hec, make):
    make().send("ninja:tool", {"search": "x" * 5000, "rows": 7, "status": "ok"})
    wait_for(lambda: hec.events)
    assert list(hec.events[0]["event"]) == ["event_id", "rows", "status", "search"]


def test_values_that_are_not_json_do_not_spoil_the_batch(hec, make):
    make().send("ninja:run", {"n": 1, "rate": float("nan"), "where": object})
    wait_for(lambda: hec.events)
    assert hec.events[0]["event"]["rate"] is None


def test_send_never_raises_and_counts_what_it_cannot_queue(make):
    delivery = make()
    loop: dict = {}
    loop["self"] = loop
    delivery.send("ninja:run", loop)
    delivery.send("ninja:run", None)
    assert delivery.stats()["dropped"] == 2


def test_without_a_token_nothing_is_sent_or_stored(hec, make, tmp_path):
    delivery = make(token="")
    delivery.send("ninja:run", {"n": 1})
    delivery.close()
    assert "No HEC token" in delivery.stats()["last_error"]
    assert not hec.requests and not files(tmp_path)


def test_verify_ssl_is_respected(hec, make):
    delivery = make(verify_ssl=True)
    delivery.send("ninja:run", {"n": 1})
    wait_for(lambda: delivery.stats()["failing"])
    assert "SSLCertVerificationError" in delivery.stats()["last_error"]
    assert not hec.requests


# -- trouble ------------------------------------------------------------------


@pytest.mark.parametrize("status, code", [(503, 9), (429, None), (500, 8), (403, 4), (401, 2),
                                          (400, 7), (400, None), (404, None)])
def test_a_passing_problem_is_retried_and_nothing_is_dropped(hec, make, status, code):
    hec.status, hec.code = status, code
    delivery = make(spool_after=60)
    for n in range(3):
        delivery.send("ninja:run", {"n": n})
    wait_for(lambda: delivery.stats()["retried"] >= 2)
    assert delivery.stats()["failing"] and f"HTTP {status}" in delivery.stats()["last_error"]

    hec.status, hec.code = 200, 0
    wait_for(lambda: delivery.stats()["sent"] == 3)
    assert hec.numbers() == [0, 1, 2]
    assert delivery.stats()["dropped"] == 0 and not delivery.stats()["failing"]


def test_backoff_grows_between_attempts(hec, make):
    hec.status = 503
    delivery = make(spool_after=60, backoff_min=0.05, backoff_max=10)
    delivery.send("ninja:run", {"n": 1})
    time.sleep(0.7)
    # At least 0.025 + 0.05 + 0.1 + 0.2 + 0.4 s must pass before a sixth attempt.
    assert 2 <= len(hec.requests) <= 5


def test_an_outage_loses_nothing_and_keeps_the_order(hec, make, tmp_path):
    delivery = make()
    delivery.send("ninja:run", {"n": 0})
    wait_for(lambda: hec.numbers() == [0])

    hec.down()
    for n in range(1, 151):
        delivery.send("ninja:run", {"n": n})
    wait_for(lambda: delivery.stats()["spooled"] == 150)
    assert delivery.stats()["queued"] == 0 and delivery.stats()["failing"]
    for n in range(151, 260):  # still down: these go to disk as well
        delivery.send("ninja:run", {"n": n})
    wait_for(lambda: delivery.stats()["spooled"] == 259)

    hec.up()
    wait_for(lambda: len(hec.numbers()) == 260 and hec.reports())
    assert hec.numbers() == list(range(260))
    stats = delivery.stats()
    assert (stats["dropped"], stats["spooled"], stats["failing"]) == (0, 0, False)
    assert not files(tmp_path)
    [report] = hec.reports()
    assert report["level"] == "WARNING" and report["held"] >= 259 and report["dropped"] == 0


def test_a_quiet_outage_does_not_leave_a_file_per_event(hec, make, tmp_path):
    hec.status = 503
    delivery = make(spool_after=0)
    for n in range(8):
        delivery.send("ninja:run", {"n": n})
        wait_for(lambda: delivery.stats()["spooled"] == n + 1)
    assert len(files(tmp_path)) <= 2


def test_only_the_refused_event_is_dropped(hec, make):
    delivery = make(start=False)
    for n in range(100):
        delivery.send("ninja:run", {"n": n, "poison": n in (37, 99)})
    delivery.start()
    wait_for(lambda: delivery.stats()["sent"] >= 98 and hec.reports())
    assert hec.numbers() == [n for n in range(100) if n not in (37, 99)]
    assert delivery.stats()["dropped"] == 2
    assert hec.reports()[0]["level"] == "ERROR"


def test_a_refused_event_from_disk_is_isolated_too(hec, make, tmp_path):
    hec.status = 503
    delivery = make(spool_after=0)
    for n in range(10):
        delivery.send("ninja:run", {"n": n, "poison": n == 4})
    wait_for(lambda: delivery.stats()["spooled"] == 10)
    hec.status = 200
    wait_for(lambda: len(hec.numbers()) == 9)
    assert hec.numbers() == [0, 1, 2, 3, 5, 6, 7, 8, 9]
    wait_for(lambda: not files(tmp_path))


def test_a_file_is_kept_until_its_last_event_is_settled(hec, make, tmp_path):
    hec.status = 503
    delivery = make(spool_after=0)
    for n in range(10):
        delivery.send("ninja:run", {"n": n, "poison": n == 9})
    wait_for(lambda: delivery.stats()["spooled"] == 10)

    # Let the first half through, then stop answering in the middle of the split.
    hec.events = Recorder(lambda: setattr(hec, "status", 503))
    hec.status = 200
    wait_for(lambda: hec.numbers() and delivery.stats()["failing"])
    assert hec.numbers() == [0, 1, 2, 3, 4]
    assert numbers_on_disk(tmp_path) == [5, 6, 7, 8, 9]
    delivery.close()

    hec.events, hec.status = list(hec.events), 200
    second = make()
    wait_for(lambda: second.stats()["dropped"] == 1)
    assert hec.numbers() == list(range(9))
    wait_for(lambda: not files(tmp_path))


@pytest.mark.parametrize("every_file", [False, True])
def test_a_file_that_cannot_be_read_is_sent_later(hec, make, tmp_path, monkeypatch, every_file):
    hec.status = 503
    delivery = make(spool_after=0)
    for n in range(5):
        delivery.send("ninja:run", {"n": n})
    wait_for(lambda: delivery.stats()["spooled"] == 5)

    unreadable = files(tmp_path)
    failed = threading.Event()
    read_text = pathlib.Path.read_text

    def read(path, *args, **kwargs):
        if every_file or path in unreadable:
            failed.set()
            raise OSError(24, "Too many open files")
        return read_text(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(pathlib.Path, "read_text", read)
        assert failed.wait(5)
        hec.status = 200
        for n in range(5, 50):
            delivery.send("ninja:run", {"n": n})
        if every_file:
            wait_for(lambda: delivery.stats()["spooled"] == 50)
        else:
            wait_for(lambda: hec.numbers() == list(range(5, 50)))
    wait_for(lambda: delivery.stats()["spooled"] == 0)
    assert sorted(hec.numbers()) == list(range(50))
    assert delivery.stats()["dropped"] == 0


def test_files_deleted_during_an_outage_are_counted_and_delivery_goes_on(hec, make, tmp_path):
    hec.status = 503
    delivery = make(spool_after=0)
    for n in range(5):
        delivery.send("ninja:run", {"n": n})
    wait_for(lambda: delivery.stats()["spooled"] == 5)
    shutil.rmtree(tmp_path / "spool")
    wait_for(lambda: delivery.stats()["dropped"] == 5)

    for n in range(5, 300):
        delivery.send("ninja:run", {"n": n})
    hec.status = 200
    wait_for(lambda: len(hec.numbers()) == 295)
    assert hec.numbers() == list(range(5, 300))
    assert delivery.stats()["dropped"] == 5


def test_an_unexpected_spool_error_loses_nothing(hec, make, monkeypatch):
    hec.status = 503
    delivery = make(spool_after=0)

    def broken(*_):
        raise KeyError("bug")

    monkeypatch.setattr(delivery._spool, "add", broken)
    for n in range(150):
        delivery.send("ninja:run", {"n": n})
    wait_for(lambda: delivery.stats()["retried"] >= 3)
    assert delivery.stats()["queued"] == 150
    hec.status = 200
    wait_for(lambda: len(hec.numbers()) == 150)
    assert hec.numbers() == list(range(150))


# -- restarts and limits ------------------------------------------------------


def test_close_sends_what_is_queued(hec, make):
    delivery = make(flush_interval=30)
    for n in range(250):
        delivery.send("ninja:run", {"n": n})
    started = time.monotonic()
    delivery.close()
    assert time.monotonic() - started < 3
    assert hec.numbers() == list(range(250))


def test_unsent_events_survive_a_restart(hec, make, tmp_path):
    hec.down()
    first = make()
    for n in range(120):
        first.send("ninja:run", {"n": n})
    first.close()
    first.send("ninja:run", {"n": 120})  # a late log line, after close
    assert first.stats()["spooled"] == 121

    hec.up()
    second = make()
    second.send("ninja:run", {"n": 121})
    wait_for(lambda: len(hec.numbers()) == 122)
    assert hec.numbers() == list(range(122))
    assert not files(tmp_path)


def test_close_does_not_wait_for_a_server_that_hangs(hec, make, tmp_path):
    hec.hold.clear()
    delivery = make(http_timeout=10)
    delivery.send("ninja:run", {"n": 1})
    wait_for(lambda: hec.requests)
    delivery.send("ninja:run", {"n": 2})
    started = time.monotonic()
    delivery.close(timeout=0.1)
    assert time.monotonic() - started < 1
    assert sorted(numbers_on_disk(tmp_path)) == [1, 2]


def test_a_full_queue_spills_to_disk(hec, make):
    hec.hold.clear()
    delivery = make(queue_max=50, batch_max=10)
    for n in range(500):
        delivery.send("ninja:run", {"n": n})
    stats = delivery.stats()
    assert stats["queued"] <= 60 and stats["spooled"] >= 440
    hec.hold.set()
    wait_for(lambda: len(hec.numbers()) == 500)
    assert Counter(hec.numbers()) == Counter(range(500))


def test_events_stored_while_a_file_is_being_sent_are_kept(hec, make):
    hec.status = 503
    delivery = make(spool_after=0, queue_max=3, batch_max=10)
    delivery.send("ninja:run", {"n": 0})
    wait_for(lambda: delivery.stats()["spooled"] == 1)
    hec.hold.clear()
    before = len(hec.requests)
    wait_for(lambda: len(hec.requests) > before)  # the stored file is now on its way
    hec.status = 200
    for n in range(1, 20):
        delivery.send("ninja:run", {"n": n})
    hec.hold.set()
    wait_for(lambda: len(set(hec.numbers())) == 20)
    assert sorted(hec.numbers()) == list(range(20))


def test_a_full_disk_allowance_drops_the_oldest(hec, make, tmp_path):
    hec.status = 503
    delivery = make(spool_after=0, batch_max=10, spool_max_bytes=5000)
    for n in range(100):
        delivery.send("ninja:run", {"n": n})
    wait_for(lambda: delivery.stats()["queued"] == 0)
    stats = delivery.stats()
    assert sum(f.stat().st_size for f in files(tmp_path)) <= 5000
    assert stats["dropped"] > 0 and stats["dropped"] + stats["spooled"] == 100
    hec.status = 200
    wait_for(lambda: len(hec.numbers()) == stats["spooled"])
    assert hec.numbers() == list(range(stats["dropped"], 100))


def test_events_stay_in_memory_when_the_disk_fails(hec, make, tmp_path):
    (tmp_path / "spool").write_text("a file where the folder should be")
    hec.status = 503
    delivery = make(spool_after=0)
    for n in range(5):
        delivery.send("ninja:run", {"n": n})
    wait_for(lambda: delivery.stats()["retried"] >= 3)
    hec.status = 200
    wait_for(lambda: len(hec.numbers()) == 5)
    assert hec.numbers() == list(range(5))


def test_own_failures_are_printed_once_and_never_logged(hec, make, capsys, caplog):
    hec.status = 503
    delivery = make()
    delivery.send("ninja:run", {"n": 1})
    wait_for(lambda: delivery.stats()["retried"] >= 4)
    assert capsys.readouterr().err.count("Splunk event delivery") == 1
    assert not caplog.records


# -- secrets ------------------------------------------------------------------


def test_every_event_is_redacted(hec, make):
    register_secret("hunter2-live")
    make().send("ninja:tool", {
        "search": "| rest /x password=abc123", "note": f"used hunter2-live and {TOKEN}",
        "auth_token": "abc", "input_tokens": 12,
    })
    wait_for(lambda: hec.events)
    event = hec.events[0]["event"]
    assert event["search"] == "| rest /x password=***"
    assert event["note"] == "used *** and ***"
    assert event["auth_token"] == "***" and event["input_tokens"] == 12


@pytest.mark.parametrize("key", [
    "password", "SPLUNK_PASSWORD", "passwd", "token", "hec_token", "gatewayToken", "client_secret",
    "Authorization", "api_key", "apiKey", "x-api-key", "Set-Cookie", "credentials", "session_key",
    "splunk_pass", "pass", "pwd", "auth", "proxyAuth",
])
def test_secret_keys(key):
    assert redact({"a": [{key: "abc"}]}) == {"a": [{key: "***"}]}


@pytest.mark.parametrize("argv, clean", [
    (["curl", "--password", "hunter2", "-k"], ["curl", "--password", "***", "-k"]),
    (["x", "--hec-token", "abc"], ["x", "--hec-token", "***"]),
    (["x", "--max-tokens", "500", "-p"], ["x", "--max-tokens", "500", "-p"]),
])
def test_a_secret_after_its_flag_in_an_argument_list(argv, clean):
    assert redact({"argv": argv}) == {"argv": clean}


def test_ordinary_keys_are_kept():
    event = {"passed": "3", "bypass": "no", "author": "x", "cwd": "/opt", "compass": "n"}
    assert redact(event) == event


def test_counts_grouped_under_a_token_key_are_kept_but_its_text_is_not():
    usage = {"token_usage": {"input_tokens": 3, "by_model": [{"n": 1}]}, "tokenUsage": {"in": 3}}
    assert redact(usage) == usage
    assert redact({"token": {"value": "abc", "ttl": 60}}) == {"token": {"value": "***", "ttl": 60}}


def test_token_counts_are_kept():
    usage = {"input_tokens": 1, "output_tokens": 2, "cache_read_tokens": 3,
             "cache_write_tokens": 4, "total_input_tokens": 5, "token": 6,
             "note": "input_tokens=12 output_tokens: 3", "has_password": True}
    assert redact(usage) == usage


@pytest.mark.parametrize("text, clean", [
    ("Authorization: Bearer abc.def-123", "Authorization: Bearer ***"),
    ("{'Authorization': 'Basic YWJjOmRlZg=='}", "{'Authorization': 'Basic ***'}"),
    (f"header Splunk {TOKEN} sent", "header Splunk *** sent"),
    ("key sk-ant-api03-AbC_d-9 end", "key *** end"),
    ("https://admin:p%40ss@splunk:8089/x", "https://admin:***@splunk:8089/x"),
    ("curl -k -u admin:pw https://h", "curl -k -u *** https://h"),
    ("curl -u 'admin:p w' https://h", "curl -u *** https://h"),
    ('curl -u "admin:p w" https://h', "curl -u *** https://h"),
    ("password=abc&x=1", "password=***&x=1"),
    ("GET /ui/stream/1?token=abc HTTP/1.1", "GET /ui/stream/1?token=*** HTTP/1.1"),
    ('{"token": "abc", "n": 1}', '{"token": ***, "n": 1}'),
    (r'{\"password\": \"abc\", \"n\": 1}', r'{\"password\": ***, \"n\": 1}'),
    ("export NINJA_HEC_TOKEN=abc", "export NINJA_HEC_TOKEN=***"),
    ("SPLUNK_PASS='a b' run", "SPLUNK_PASS=*** run"),
    ("tool --api-key abc run", "tool --api-key *** run"),
    ("tool --hec-token abc run", "tool --hec-token *** run"),
    ("tool --password 'a b' run", "tool --password *** run"),
    (r'password="a\"bcd" x', "password=*** x"),
    (r'{\"password\": \"a\\\"bcd\", \"n\": 1}', r'{\"password\": ***, \"n\": 1}'),
    ('password="cut off here', "password=***"),
    ("password=ab,cd;ef&gh)ij x", "password=*** x"),
    ("f(password=abc, n=1)", "f(password=***, n=1)"),
    ("password=abc,user=bob;n=1", "password=***,user=bob;n=1"),
    ("Pwd=abc;Server=h", "Pwd=***;Server=h"),
    ("https://admin:p@ss@splunk:8089/x", "https://admin:***@splunk:8089/x"),
    ("https://admin:p/s@s@splunk:8089/x", "https://admin:***@splunk:8089/x"),
    ("Cookie: a=b; splunkd_8000=abc", "Cookie: ***"),
    ('Set-Cookie: a="b c"; d=e\nHost: h', "Set-Cookie: ***\nHost: h"),
    ("curl -H 'Cookie: a=b; c=d' https://h", "curl -H 'Cookie: ***' https://h"),
    ('{"Cookie": "a=b; c=d", "n": 1}', '{"Cookie": ***, "n": 1}'),
])
def test_secrets_inside_text(text, clean):
    assert redact(text) == clean


@pytest.mark.parametrize("text", [
    "index=_internal sourcetype=splunkd earliest=-24h@h | stats count by component",
    "2026-12-31 09:28:49 INFO https://splunk:8089/services/search/jobs",
    "| timechart span=1h count(eval(status>=500)) as errors by host",
    "| eval pass=if(status<400, 1, 0)",
    "https://splunk:8089/servicesNS/me@example.com/search",
])
def test_ordinary_text_is_untouched(text):
    assert redact(text) == text


def test_known_secrets_are_hidden_in_every_form(monkeypatch):
    monkeypatch.setattr(redact_module, "_known", ())
    register_secret('p@ss"word')
    register_secret("abc")  # too short to hide safely
    assert redact('raw p@ss"word') == "raw ***"
    assert redact("url p%40ss%22word") == "url ***"
    assert redact(json.dumps({"x": 'p@ss"word'})) == '{"x": "***"}'
    assert redact("abc") == "abc"


def test_redaction_is_fast_on_hostile_input():
    started = time.perf_counter()
    for piece in ("a-", "a:", "token ", "-u ", "x@", "password", 'password="', "password=a,",
                  "://a:", "://a:b/@", 'cookie: ="', "\\", "--", ",a", '\\"'):
        redact(piece * 20_000)
        redact("password=" + piece * 20_000)
    assert time.perf_counter() - started < 2


# -- the log handler ----------------------------------------------------------


def test_log_records_reach_splunk_with_run_id_and_traceback(hec, make):
    log = logging.getLogger("ninja.test_delivery")
    handler = HECLoggingHandler(make())
    log.addHandler(handler)
    try:
        try:
            raise ValueError("bad theme")
        except ValueError:
            log.error("stage %s failed", "theme", exc_info=True, extra={"run_id": "r1"})
        wait_for(lambda: hec.events)
    finally:
        log.removeHandler(handler)
    payload = hec.events[0]
    event = payload["event"]
    assert payload["sourcetype"] == "ninja:gateway:log"
    assert event["message"] == "stage theme failed" and event["run_id"] == "r1"
    assert event["level"] == "ERROR" and event["logger"] == "ninja.test_delivery"
    assert event["exception_type"] == "ValueError"
    assert event["exception"].startswith("Traceback") and "bad theme" in event["exception"]
