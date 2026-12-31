"""Copies the gateway's log records to Splunk, next to the console output.

Records arrive as ``sourcetype=ninja:gateway:log``. Attach one handler to the root
logger: every other logger passes its records up to it, and a second handler
lower down would record them twice.
"""

from __future__ import annotations

import logging
from typing import Any

from src.splunk.delivery import EventDelivery

SOURCETYPE = "ninja:gateway:log"

# The clients that carry records to Splunk, and the SDK's HTTP traffic. Recording
# them would make every delivery produce another record to deliver.
_NEVER_RECORDED = ("src.splunk", "httpx", "httpcore", "urllib3")


class HECLoggingHandler(logging.Handler):
    """Hands each log record to :class:`EventDelivery`, which never blocks."""

    def __init__(self, delivery: EventDelivery, level: int = logging.INFO) -> None:
        super().__init__(level)
        self._delivery = delivery

    def filter(self, record: logging.LogRecord) -> bool | logging.LogRecord:
        if any(_belongs_to(record.name, parent) for parent in _NEVER_RECORDED):
            return False
        # Below INFO the SDK logs every message it exchanges with Claude.
        if record.levelno < logging.INFO and _belongs_to(record.name, "claude_agent_sdk"):
            return False
        return super().filter(record)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._delivery.send(SOURCETYPE, _fields(record), ts=record.created)
        except Exception:
            self.handleError(record)


def _belongs_to(name: str, parent: str) -> bool:
    return name == parent or name.startswith(parent + ".")


def _fields(record: logging.LogRecord) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "level": record.levelname,
        "logger": record.name,
        "message": record.getMessage(),
        "module": record.module,
        "funcName": record.funcName,
        "lineno": record.lineno,
    }
    run_id = getattr(record, "run_id", None)
    if run_id is not None:
        fields["run_id"] = run_id
    if record.exc_info and record.exc_info[1]:
        fields["exception_type"] = type(record.exc_info[1]).__name__
        fields["exception"] = logging.Formatter().formatException(record.exc_info)
    return fields
