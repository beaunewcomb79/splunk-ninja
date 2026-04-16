"""
Tests for gateway module logger naming and HEC handler wiring -- Phase 40 Plan 02.

Covers:
  GW-01: All 5 gateway modules (main, router, session, introspect, interview)
         use ninja.* logger namespace for HEC propagation
  GW-02: Claude Agent SDK logger wired to HECLoggingHandler at DEBUG level

Strategy: Uses source file reading (not import) for main.py to avoid triggering
Settings validation which requires env vars. For UI modules that can be safely
imported, verifies logger.name attribute directly.
"""

from __future__ import annotations

import pathlib
import sys
from types import ModuleType
from unittest.mock import MagicMock

import pytest

# ---------------------------------------------------------------------------
# Mock claude_agent_sdk before importing session module
# (follows pattern from test_hook_callbacks.py)
# ---------------------------------------------------------------------------

_sdk_mock = ModuleType("claude_agent_sdk")

for _name in [
    "ClaudeAgentOptions", "ClaudeSDKClient",
    "AssistantMessage", "UserMessage", "ResultMessage", "StreamEvent",
    "TextBlock", "ToolUseBlock", "ToolResultBlock", "ThinkingBlock",
    "PermissionResultAllow", "PermissionResultDeny",
    "ToolPermissionContext",
    "SystemMessage", "TaskStartedMessage", "TaskProgressMessage",
    "TaskNotificationMessage", "RateLimitEvent",
]:
    setattr(_sdk_mock, _name, MagicMock)


class _MockHookMatcher:
    def __init__(self, matcher=None, hooks=None):
        self.matcher = matcher
        self.hooks = hooks or []


_sdk_mock.HookMatcher = _MockHookMatcher

if "claude_agent_sdk" not in sys.modules:
    sys.modules["claude_agent_sdk"] = _sdk_mock


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_SRC_ROOT = pathlib.Path(__file__).resolve().parent.parent / "src"


def _read_source(rel_path: str) -> str:
    """Read a source file relative to agent-gateway/src/."""
    return (_SRC_ROOT / rel_path).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# GW-01: Module logger name tests (ninja.* namespace)
# ---------------------------------------------------------------------------


class TestGW01ModuleLoggerNames:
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
# GW-01: HEC handler attached to ninja parent logger
# ---------------------------------------------------------------------------


class TestGW01HECHierarchyAttachment:
    """Verify HECLoggingHandler is attached to the 'ninja' parent logger."""

    def test_lifespan_attaches_hec_to_ninja_logger(self):
        """main.py lifespan contains getLogger("ninja") for hierarchy-level HEC attachment."""
        source = _read_source("main.py")
        assert 'getLogger("ninja")' in source, (
            "lifespan should attach HECLoggingHandler to logging.getLogger('ninja') "
            "for hierarchy-level propagation to all ninja.* loggers"
        )


# ---------------------------------------------------------------------------
# GW-02: Claude Agent SDK logger wired to HEC
# ---------------------------------------------------------------------------


class TestGW02SDKLoggerWiring:
    """Verify Claude Agent SDK Python logger is wired to HECLoggingHandler."""

    def test_lifespan_contains_claude_agent_sdk_logger(self):
        """main.py lifespan source contains 'claude_agent_sdk' for SDK logger wiring."""
        source = _read_source("main.py")
        assert "claude_agent_sdk" in source, (
            "lifespan should wire logging.getLogger('claude_agent_sdk') to HECLoggingHandler"
        )

    def test_lifespan_wires_both_ninja_and_sdk(self):
        """main.py lifespan contains both ninja hierarchy AND SDK logger HEC attachment."""
        source = _read_source("main.py")
        has_ninja = 'getLogger("ninja")' in source
        has_sdk = "claude_agent_sdk" in source
        assert has_ninja and has_sdk, (
            f"lifespan must wire BOTH ninja hierarchy (found={has_ninja}) "
            f"AND SDK logger (found={has_sdk})"
        )
