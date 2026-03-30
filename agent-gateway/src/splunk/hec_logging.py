"""
HEC-based logging handler for the Agent Gateway.

Sends Python ``logging`` records to Splunk via HEC as structured events.
This supplements (not replaces) stdout logging — the gateway logs to both
the console and Splunk simultaneously so operators can ``docker logs``
for quick checks while Splunk gets the full structured stream.

Usage::

    from src.splunk.hec_logging import HECLoggingHandler

    handler = HECLoggingHandler(config)
    logging.getLogger().addHandler(handler)

Events land in ``index=ml_analytics sourcetype=ninja:gateway:log``.
"""

from __future__ import annotations

import json
import logging
import ssl
import time
import urllib.request
import urllib.error
from queue import Queue, Full
from threading import Thread
from typing import Any

from src.config import SplunkConfig


class HECLoggingHandler(logging.Handler):
    """
    Logging handler that ships log records to Splunk via HEC.

    Uses a background thread with a bounded queue to avoid blocking
    the async event loop.  Records that arrive faster than they can
    be shipped are dropped with a stderr warning (never back-pressure
    the application).

    Parameters
    ----------
    config:
        SplunkConfig with HEC connection details.
    index:
        Destination Splunk index.
    sourcetype:
        Sourcetype for gateway log events.
    max_queue:
        Maximum queued records before dropping.
    flush_interval:
        Seconds between flush attempts when the queue is not full.
    """

    def __init__(
        self,
        config: SplunkConfig,
        index: str = "ml_analytics",
        sourcetype: str = "ninja:gateway:log",
        max_queue: int = 500,
        flush_interval: float = 2.0,
    ) -> None:
        super().__init__()
        self._url = f"https://{config.host}:{config.hec_port}/services/collector/event"
        self._token = config.hec_token
        self._verify = config.verify_ssl
        self._index = index
        self._sourcetype = sourcetype
        self._queue: Queue[dict[str, Any]] = Queue(maxsize=max_queue)
        self._flush_interval = flush_interval
        self._closed = False

        # Background flush thread
        self._thread = Thread(target=self._flush_loop, daemon=True, name="hec-log-flusher")
        self._thread.start()

    def emit(self, record: logging.LogRecord) -> None:
        """Queue a log record for async delivery to Splunk."""
        if self._closed:
            return

        event = {
            "event": {
                "level": record.levelname,
                "logger": record.name,
                "message": self.format(record),
                "module": record.module,
                "funcName": record.funcName,
                "lineno": record.lineno,
                "timestamp": record.created,
            },
            "index": self._index,
            "sourcetype": self._sourcetype,
            "time": record.created,
        }

        # Add exception info if present
        if record.exc_info and record.exc_info[1]:
            event["event"]["exception"] = str(record.exc_info[1])
            event["event"]["exception_type"] = type(record.exc_info[1]).__name__

        try:
            self._queue.put_nowait(event)
        except Full:
            pass  # Drop — never block the app

    def _flush_loop(self) -> None:
        """Background thread: drain queue and POST batches to HEC."""
        while not self._closed:
            batch: list[dict[str, Any]] = []
            # Drain up to 50 records per flush
            while len(batch) < 50:
                try:
                    batch.append(self._queue.get(timeout=self._flush_interval))
                except Exception:
                    break  # timeout or queue empty

            if batch:
                self._send_batch(batch)

    def _send_batch(self, batch: list[dict[str, Any]]) -> None:
        """POST a batch of HEC payloads."""
        body = "\n".join(json.dumps(ev) for ev in batch)

        ctx = ssl.create_default_context()
        if not self._verify:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

        req = urllib.request.Request(
            self._url,
            data=body.encode("utf-8"),
            headers={
                "Authorization": f"Splunk {self._token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, context=ctx, timeout=10):
                pass
        except Exception:
            pass  # Best-effort — never crash the app for logging

    def close(self) -> None:
        """Flush remaining records and stop the background thread."""
        self._closed = True
        # Drain any remaining records
        batch: list[dict[str, Any]] = []
        while not self._queue.empty():
            try:
                batch.append(self._queue.get_nowait())
            except Exception:
                break
        if batch:
            self._send_batch(batch)
        super().close()
