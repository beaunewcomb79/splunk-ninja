"""
Tests for the gateway's logger names and for the handler that copies its log to Splunk.

main.py is read as text, because importing it needs environment variables.
"""

from __future__ import annotations

import logging
import pathlib

import pytest

from src.splunk.hec_logging import HECLoggingHandler

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_SRC_ROOT = pathlib.Path(__file__).resolve().parent.parent / "src"


def _read_source(rel_path: str) -> str:
    """Read a source file relative to agent-gateway/src/."""
    return (_SRC_ROOT / rel_path).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Module logger names (ninja.* namespace)
# ---------------------------------------------------------------------------


class TestModuleLoggerNames:
    """Verify all 5 gateway modules use ninja.* logger names."""

    def test_main_logger_name_is_ninja_main(self):
        """main.py module-level logger uses 'ninja.main' not __name__."""
        source = _read_source("main.py")
        assert 'getLogger("ninja.main")' in source, (
            "main.py should use logging.getLogger('ninja.main'), not __name__"
        )

    def test_router_logger_name_is_ninja_router(self):
        """router.py module-level logger uses 'ninja.router' not __name__."""
        source = _read_source("router.py")
        assert 'getLogger("ninja.router")' in source, (
            "router.py should use logging.getLogger('ninja.router'), not __name__"
        )

    def test_interview_has_ninja_ui_interview_logger(self):
        """interview.py has a logger named 'ninja.ui.interview'."""
        source = _read_source("ui/interview.py")
        assert 'getLogger("ninja.ui.interview")' in source, (
            "interview.py should have logging.getLogger('ninja.ui.interview')"
        )

    def test_session_logger_name_is_ninja_ui_session(self):
        """session.py logger is already 'ninja.ui.session' (verify unchanged)."""
        from src.ui import session
        assert session.logger.name == "ninja.ui.session", (
            f"session.py logger.name should be 'ninja.ui.session', got '{session.logger.name}'"
        )

    def test_introspect_logger_name_is_ninja_ui_introspect(self):
        """introspect.py logger is already 'ninja.ui.introspect' (verify unchanged)."""
        from src.ui import introspect
        assert introspect.logger.name == "ninja.ui.introspect", (
            f"introspect.py logger.name should be 'ninja.ui.introspect', got '{introspect.logger.name}'"
        )

    def test_all_five_modules_use_ninja_prefix(self):
        """Consistency check: all 5 gateway module logger names start with 'ninja.'."""
        from src.ui import session, introspect

        main_source = _read_source("main.py")
        router_source = _read_source("router.py")
        interview_source = _read_source("ui/interview.py")

        # Check main uses ninja.main
        assert 'getLogger("ninja.main")' in main_source, "main.py missing ninja.main logger"
        # Check router uses ninja.router
        assert 'getLogger("ninja.router")' in router_source, "router.py missing ninja.router logger"
        # Check session (direct attribute)
        assert session.logger.name.startswith("ninja."), (
            f"session.py logger should start with 'ninja.', got '{session.logger.name}'"
        )
        # Check introspect (direct attribute)
        assert introspect.logger.name.startswith("ninja."), (
            f"introspect.py logger should start with 'ninja.', got '{introspect.logger.name}'"
        )
        # Check interview via source inspection
        assert 'getLogger("ninja.ui.interview")' in interview_source, (
            "interview.py missing ninja.ui.interview logger"
        )


# ---------------------------------------------------------------------------
# What the HEC handler records
# ---------------------------------------------------------------------------


class RecordingDelivery:
    """Stands in for EventDelivery and keeps what it is given."""

    def __init__(self) -> None:
        self.events: list[tuple[str, dict, float]] = []

    def send(self, sourcetype: str, event: dict, ts: float | None = None) -> None:
        self.events.append((sourcetype, event, ts))


def _record(name: str, level: int = logging.INFO, **extra) -> logging.LogRecord:
    return logging.getLogger(name).makeRecord(
        name, level, __file__, 42, "hello %s", ("world",), None, "some_function", extra
    )


@pytest.fixture
def delivery() -> RecordingDelivery:
    return RecordingDelivery()


class TestHECLoggingHandler:
    def test_sends_the_documented_fields(self, delivery):
        record = _record("ninja.main")
        HECLoggingHandler(delivery).handle(record)
        assert delivery.events == [("ninja:gateway:log", {
            "level": "INFO", "logger": "ninja.main", "message": "hello world",
            "module": "test_gateway_logging", "funcName": "some_function", "lineno": 42,
        }, record.created)]

    def test_includes_the_run_id_when_there_is_one(self, delivery):
        HECLoggingHandler(delivery).handle(_record("ninja.pipeline", run_id="r1"))
        assert delivery.events[0][1]["run_id"] == "r1"

    @pytest.mark.parametrize("name", [
        "src.splunk.hec", "src.splunk.delivery", "httpx", "httpcore.http11",
        "urllib3.connectionpool",
    ])
    def test_never_records_its_own_delivery(self, delivery, name):
        HECLoggingHandler(delivery).handle(_record(name, logging.ERROR))
        assert delivery.events == []

    def test_records_the_sdk_from_info_up(self, delivery):
        handler = HECLoggingHandler(delivery, level=logging.DEBUG)
        handler.handle(_record("claude_agent_sdk._internal.query", logging.DEBUG))
        handler.handle(_record("claude_agent_sdk._internal.query", logging.INFO))
        assert [event["level"] for _, event, _ in delivery.events] == ["INFO"]

    def test_a_similar_logger_name_is_still_recorded(self, delivery):
        HECLoggingHandler(delivery).handle(_record("httpx_helper"))
        assert len(delivery.events) == 1

    def test_a_broken_record_does_not_reach_the_caller(self, delivery, capsys):
        record = _record("ninja.main")
        record.args = ("too", "many")
        HECLoggingHandler(delivery).handle(record)
        assert delivery.events == []


class TestLifespanWiring:
    def test_main_sends_its_log_through_the_shared_delivery(self):
        source = _read_source("main.py")
        assert "EventDelivery(" in source
        assert "HECLoggingHandler(delivery" in source
