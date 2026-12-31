"""The one path by which gateway events reach Splunk's HTTP Event Collector.

``send`` only puts an event in memory. A background thread posts batches and
retries what fails. When Splunk stays away, events move to files in the spool
folder and are sent, oldest first, once it answers again. The same folder carries
unsent events across a restart.

HEC can index a batch and still lose the reply, so a resend may create a
duplicate. Every event carries an ``event_id`` for searches to remove those with
``dedup event_id``.

Nothing here uses ``logging``: the log handler sends through this class, so a
failure report would feed itself.
"""

from __future__ import annotations

import contextlib
import http.client
import itertools
import json
import os
import pathlib
import random
import ssl
import sys
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Any

from src.config import SplunkConfig
from src.splunk.redact import redact, register_secret

_HEC_PATH = "/services/collector/event"
_NO_TOKEN = "No HEC token is configured, so events are not sent to Splunk."

# The HEC codes that blame an event. Any other HTTP 400 is about the token's setup
# or comes from something in front of HEC, so the events are worth keeping.
_BAD_EVENT_CODES = (5, 6, 12, 13, 15)

# Splunk extracts JSON fields only from about the first 10,000 characters of an
# event, so values longer than this go last, where they hide nothing else.
_LONG_VALUE = 1000


@dataclass
class _Batch:
    seq: int  # number of its first event
    lines: list[str]
    file: int | None = None  # the spool file that holds these lines


class _Spool:
    """Batches on disk, one file each, named so that they sort oldest first."""

    def __init__(self, folder: pathlib.Path, batch_max: int, max_bytes: int) -> None:
        self._folder = folder
        self._batch_max = batch_max
        self._max_bytes = max_bytes
        self._files: dict[int, tuple[int, int]] = {}  # seq -> (bytes, events)
        self._tail: int | None = None  # newest file, when this process wrote it

    @property
    def events(self) -> int:
        return sum(count for _, count in self._files.values())

    def _path(self, seq: int) -> pathlib.Path:
        return self._folder / f"{seq:020d}.jsonl"

    def load(self) -> None:
        """Take over the files an earlier process left behind."""
        for path in self._folder.glob("*.jsonl"):
            if path.stem.isdecimal():
                data = path.read_bytes()
                self._files[int(path.stem)] = (len(data), data.count(b"\n"))

    def add(self, seq: int, lines: list[str], in_use: int | None = None) -> int:
        """Store a batch. Returns how many old events were dropped to make room.

        A small batch joins the newest file, so that a long outage with little
        traffic does not leave thousands of files. The file ``in_use`` is being
        sent and will then be deleted, so it is neither extended nor dropped.
        """
        name = seq
        if self._tail is not None and self._tail != in_use and self._tail < seq:
            if self._files[self._tail][1] + len(lines) <= self._batch_max:
                name = self._tail
        size, count = self._files.get(name, (0, 0))
        data = "".join(line + "\n" for line in lines).encode()
        self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = self._path(name)
        try:
            with path.open("ab") as file:
                file.write(data)
        except OSError:
            # Leave no half-written line behind; the caller still has the events.
            # The next try gets a file of its own, in case this one is the problem.
            self._tail = None
            if path.exists():
                os.truncate(path, size)
            raise
        self._files[name] = (size + len(data), count + len(lines))
        if name == max(self._files):
            self._tail = name
        return self._make_room(in_use)

    def _make_room(self, in_use: int | None) -> int:
        dropped = 0
        used = sum(size for size, _ in self._files.values())
        for seq in sorted(self._files)[:-1]:
            if used <= self._max_bytes:
                break
            if seq != in_use:
                size, count = self._files[seq]
                self.remove(seq)
                used -= size
                dropped += count
        return dropped

    def oldest(self) -> tuple[_Batch | None, int]:
        """The oldest readable batch, and how many events were found to be gone."""
        gone = 0
        for seq in sorted(self._files):
            try:
                text = self._path(seq).read_text(encoding="ascii", errors="replace")
            except FileNotFoundError:
                text = ""  # someone cleared the folder
            except OSError:
                # Perhaps a passing problem, so the file stays for a later try. New
                # events must not join it, or they would be stuck with it.
                if seq == self._tail:
                    self._tail = None
                continue
            lines = text.splitlines()
            gone += max(0, self._files[seq][1] - len(lines))
            if lines:
                self._files[seq] = (len(text), len(lines))
                return _Batch(seq, lines, file=seq), gone
            self.remove(seq)
        return None, gone

    def shrink(self, seq: int, lines: list[str]) -> None:
        """Keep only ``lines`` of a file, or no file when none are left."""
        if not lines:
            self.remove(seq)
        elif len(lines) < self._files[seq][1]:
            data = "".join(line + "\n" for line in lines).encode()
            path = self._path(seq)
            new = path.with_suffix(".tmp")
            # Swapped in one step, so a crash leaves the old file or the new one.
            # If the disk fails, the old one stays and some events are sent twice.
            with contextlib.suppress(OSError):
                new.write_bytes(data)
                new.replace(path)
                self._files[seq] = (len(data), len(lines))

    def remove(self, seq: int) -> None:
        self._files.pop(seq, None)
        if self._tail == seq:
            self._tail = None
        with contextlib.suppress(OSError):
            self._path(seq).unlink()


class EventDelivery:
    """Sends events to Splunk without ever blocking or failing its caller.

    The keyword arguments are timings and limits, in seconds, events and bytes.
    """

    def __init__(
        self,
        config: SplunkConfig,
        spool_dir: pathlib.Path,
        index: str = "ninja",
        *,
        batch_max: int = 100,
        flush_interval: float = 1.0,
        spool_after: float = 10.0,
        backoff_min: float = 0.5,
        backoff_max: float = 30.0,
        http_timeout: float = 10.0,
        queue_max: int = 10_000,
        spool_max_bytes: int = 50 * 1024 * 1024,
        notice_interval: float = 60.0,
    ) -> None:
        self._host, self._port = config.host, config.hec_port
        self._token = config.hec_token
        self._index = index
        self._batch_max = batch_max
        self._flush_interval = flush_interval
        self._spool_after = spool_after
        self._backoff_min = backoff_min
        self._backoff_max = backoff_max
        self._http_timeout = http_timeout
        self._queue_max = queue_max
        self._notice_interval = notice_interval

        self._tls = ssl.create_default_context()
        if not config.verify_ssl:
            self._tls.check_hostname = False
            self._tls.verify_mode = ssl.CERT_NONE

        for secret in (config.hec_token, config.password):
            register_secret(secret)

        # One lock guards everything below. It is never held during a request.
        self._cond = threading.Condition()
        self._queue: deque[tuple[int, str]] = deque()
        self._hand: deque[_Batch] = deque()  # taken for sending, not yet confirmed
        self._spool = _Spool(pathlib.Path(spool_dir), batch_max, spool_max_bytes)
        # Starts at the clock so that file names keep their order across restarts.
        self._seq = itertools.count(time.time_ns())
        self._thread: threading.Thread | None = None
        self._closing = False
        self._closed = False

        self._sent = self._retried = self._dropped = 0
        self._last_error: str | None = None if self._token else _NO_TOKEN
        self._failures = 0  # in a row
        self._failing_since = 0.0
        self._retry_at = 0.0
        self._outage = False  # True while new events go straight to disk

        # What the next report to Splunk has to say about past trouble.
        self._held = self._lost = 0
        self._trouble: str | None = None
        self._outage_s = 0.0
        self._reported_at = self._complained_at = float("-inf")

    # -- for callers ---------------------------------------------------------

    def start(self) -> None:
        if not self._token or self._thread is not None:
            return
        with self._cond:
            try:
                self._spool.load()
            except OSError as exc:
                self._complain(f"cannot read the spool folder: {exc}")
        self._thread = threading.Thread(target=self._run, daemon=True, name="hec-delivery")
        self._thread.start()

    def send(self, sourcetype: str, event: dict, ts: float | None = None) -> None:
        if not self._token:
            return
        try:
            line = self._serialise(sourcetype, event, time.time() if ts is None else ts)
            with self._cond:
                self._queue.append((next(self._seq), line))
                if self._closed:
                    self._to_disk()
                elif len(self._queue) > self._queue_max:
                    self._spill()
                self._cond.notify_all()
        except Exception as exc:
            with self._cond:
                self._lose(1, f"an event could not be queued: {type(exc).__name__}")

    def stats(self) -> dict[str, Any]:
        """``queued`` and ``spooled`` are events waiting now, in memory and on disk.

        ``sent`` and ``dropped`` count events, ``retried`` counts failed requests,
        all since the gateway started.
        """
        with self._cond:
            in_hand = sum(len(b.lines) for b in self._hand if b.file is None)
            return {
                "queued": len(self._queue) + in_hand,
                "sent": self._sent,
                "retried": self._retried,
                "dropped": self._dropped,
                "spooled": self._spool.events,
                "failing": self._failures > 0,
                "last_error": self._last_error,
            }

    def close(self, timeout: float = 5.0) -> None:
        """Send what is queued; whatever is left after ``timeout`` goes to disk."""
        with self._cond:
            if self._closed:
                return
            self._closing = True
            self._cond.notify_all()
        if self._thread is not None:
            self._thread.join(timeout)
        with self._cond:
            self._closed = True
            self._to_disk()

    # -- the background thread -----------------------------------------------

    def _run(self) -> None:
        while True:
            try:
                with self._cond:
                    batch = self._next_batch()
                if batch is None:
                    return
                verdict, detail = self._post(batch.lines)
                with self._cond:
                    if self._closed:
                        return  # close() gave up waiting and stored this batch
                    self._settle(batch, verdict, detail)
            except Exception as exc:
                self._complain(f"unexpected {type(exc).__name__}: {exc}")
                time.sleep(self._flush_interval)

    def _next_batch(self) -> _Batch | None:
        """Wait for the next batch to post. None means the thread should end."""
        while True:
            if self._closing and (self._failures or not (self._hand or self._queue)):
                return None
            if self._outage:
                self._to_disk()
            pause = self._retry_at - time.monotonic()
            if pause > 0:
                self._cond.wait_for(lambda: self._closing, min(pause, self._flush_interval))
                continue
            if self._hand:
                return self._hand[0]
            if not self._closing:
                stored, gone = self._spool.oldest()
                if gone:
                    self._lose(gone, "files in the spool folder were deleted")
                if stored:
                    self._hand.append(stored)
                    return stored
            if not self._queue:
                unread = self._spool.events
                if unread:
                    self._complain(f"cannot read {unread} event(s) in the spool folder yet")
                self._cond.wait_for(
                    lambda: self._closing or self._queue, self._backoff_max if unread else None
                )
                continue
            self._cond.wait_for(
                lambda: self._closing or len(self._queue) >= self._batch_max,
                self._flush_interval,
            )
            if self._queue:
                self._hand.append(self._take())
                return self._hand[0]

    def _take(self) -> _Batch:
        """Move the oldest queued events into a batch."""
        taken = [self._queue.popleft() for _ in range(min(self._batch_max, len(self._queue)))]
        return _Batch(taken[0][0], [line for _, line in taken])

    def _post(self, lines: list[str]) -> tuple[str, str]:
        """POST one batch. Returns ("ok" | "rejected" | "retry", detail)."""
        conn = http.client.HTTPSConnection(
            self._host, self._port, timeout=self._http_timeout, context=self._tls
        )
        try:
            conn.request(
                "POST", _HEC_PATH, body="\n".join(lines).encode(),
                headers={
                    "Authorization": f"Splunk {self._token}",
                    "Content-Type": "application/json",
                },
            )
            response = conn.getresponse()
            status, body = response.status, response.read(4096)
        except (OSError, http.client.HTTPException, ValueError) as exc:
            return "retry", f"no answer from Splunk ({type(exc).__name__})"
        finally:
            conn.close()

        if status in (200, 201):
            return "ok", ""
        try:
            code = json.loads(body)["code"]
        except (ValueError, KeyError, TypeError):
            code = None
        detail = f"Splunk answered HTTP {status}" + ("" if code is None else f", HEC code {code}")
        if status == 413 or (status == 400 and code in _BAD_EVENT_CODES):
            return "rejected", detail
        return "retry", detail

    def _settle(self, batch: _Batch, verdict: str, detail: str) -> None:
        if verdict == "retry":
            now = time.monotonic()
            if not self._failures:
                self._failing_since = now
            self._failures += 1
            self._retried += 1
            self._last_error = detail
            delay = min(self._backoff_max, self._backoff_min * 2 ** min(self._failures - 1, 16))
            self._retry_at = now + delay * random.uniform(0.5, 1.0)
            if now - self._failing_since >= self._spool_after:
                self._outage = True
                self._trouble = detail
            self._complain(detail)
            return

        # Any other answer proves that Splunk is there.
        if self._outage:
            self._outage_s += time.monotonic() - self._failing_since
        self._failures = 0
        self._retry_at = 0.0
        self._outage = False
        self._last_error = None

        self._hand.popleft()
        if verdict == "ok":
            self._sent += len(batch.lines)
            self._report()
        elif len(batch.lines) == 1:
            self._lose(1, f"an event was refused: {detail}")
        else:
            # Halve until the refused event stands alone.
            middle = len(batch.lines) // 2
            self._hand.appendleft(_Batch(batch.seq + middle, batch.lines[middle:], batch.file))
            self._hand.appendleft(_Batch(batch.seq, batch.lines[:middle], batch.file))
        if batch.file is not None:
            unsettled = [line for b in self._hand if b.file == batch.file for line in b.lines]
            self._spool.shrink(batch.file, unsettled)

    # -- moving events to disk -----------------------------------------------

    def _to_disk(self) -> None:
        """Move everything in memory to the spool, or keep it when that fails."""
        try:
            while self._hand or self._queue:
                if not self._hand:
                    self._hand.append(self._take())
                if self._hand[0].file is None:
                    self._store(self._hand[0])
                self._hand.popleft()  # only now: a failure above must not lose it
        except Exception as exc:
            self._complain(f"cannot write to the spool folder: {type(exc).__name__}: {exc}")

    def _spill(self) -> None:
        """Make room in a full queue. Runs in the caller's thread, so one small write."""
        batch = self._take()
        try:
            self._store(batch)
        except Exception as exc:
            why = f"{type(exc).__name__}: {exc}"
            self._lose(len(batch.lines), f"the queue is full and the disk failed: {why}")

    def _store(self, batch: _Batch) -> None:
        in_use = next((b.file for b in self._hand if b.file is not None), None)
        dropped = self._spool.add(batch.seq, batch.lines, in_use)
        self._held += len(batch.lines)
        if dropped:
            self._lose(dropped, "the spool folder is full")

    # -- telling people about trouble ----------------------------------------

    def _lose(self, count: int, why: str) -> None:
        self._dropped += count
        self._lost += count
        self._last_error = self._trouble = why
        self._complain(f"dropped {count} event(s): {why}")

    def _complain(self, message: str) -> None:
        """Print to stderr, at most once per ``notice_interval``."""
        now = time.monotonic()
        if now - self._complained_at >= self._notice_interval:
            self._complained_at = now
            print(f"Splunk event delivery: {redact(message)}", file=sys.stderr, flush=True)

    def _report(self) -> None:
        """Once Splunk answers again, leave a record there of what went wrong."""
        now = time.monotonic()
        if self._trouble is None or now - self._reported_at < self._notice_interval:
            return
        self._reported_at = now
        self.send("ninja:gateway:log", {
            "level": "ERROR" if self._lost else "WARNING",
            "logger": "ninja.delivery",
            "message": f"Sending events to Splunk had trouble: {self._trouble}. "
                       f"{self._held} kept on disk, {self._lost} lost.",
            "outage_s": round(self._outage_s, 1),
            "held": self._held,
            "dropped": self._lost,
        })
        self._trouble, self._held, self._lost, self._outage_s = None, 0, 0, 0.0

    def _serialise(self, sourcetype: str, event: dict, ts: float) -> str:
        fields = {"event_id": uuid.uuid4().hex, **redact(event)}
        payload = {
            "time": round(ts, 6),
            "index": self._index,
            "sourcetype": sourcetype,
            "event": dict(sorted(
                fields.items(),
                key=lambda kv: isinstance(kv[1], (str, list, dict))
                and len(json.dumps(kv[1])) > _LONG_VALUE,
            )),
        }
        try:
            return json.dumps(payload, allow_nan=False)
        except ValueError:
            # NaN and Infinity are not JSON, and one would spoil its whole batch.
            clean = json.loads(json.dumps(payload), parse_constant=lambda _: None)
            return json.dumps(clean)
