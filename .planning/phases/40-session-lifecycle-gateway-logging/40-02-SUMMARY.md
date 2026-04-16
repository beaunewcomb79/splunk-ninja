---
phase: 40-session-lifecycle-gateway-logging
plan: 02
subsystem: agent-gateway
tags: [logging, hec, observability, gateway]
dependency_graph:
  requires: []
  provides: [ninja-logger-hierarchy, sdk-hec-wiring]
  affects: [agent-gateway/src/main.py, agent-gateway/src/router.py, agent-gateway/src/ui/interview.py]
tech_stack:
  added: []
  patterns: [ninja.* logger namespace for HEC propagation]
key_files:
  created:
    - agent-gateway/tests/test_gateway_logging.py
  modified:
    - agent-gateway/src/main.py
    - agent-gateway/src/router.py
    - agent-gateway/src/ui/interview.py
decisions:
  - "Attach HECLoggingHandler to ninja parent logger (not per-module) for single-point propagation"
  - "SDK logger wired at DEBUG level to capture retries and connection events"
  - "interview.py gets logger for operational visibility; does not change behavior"
metrics:
  duration: 179s
  completed: "2026-04-16T19:44:50Z"
  tasks_completed: 1
  tasks_total: 1
  files_changed: 4
---

# Phase 40 Plan 02: Gateway Module Logging Summary

All gateway Python modules wired to ninja.* logger hierarchy with HECLoggingHandler propagation; Claude Agent SDK logger attached at DEBUG level for full observability in Splunk.

## What Was Done

### Task 1: Fix gateway module logger names and wire SDK logger to HEC (TDD)

**RED phase:** Created `agent-gateway/tests/test_gateway_logging.py` with 9 tests covering GW-01 (logger naming) and GW-02 (SDK logger wiring). 7 failed, 2 passed (session.py and introspect.py already correct).

**GREEN phase:**
1. **main.py**: Renamed logger from `__name__` (`src.main`) to `"ninja.main"`
2. **main.py lifespan**: Added HECLoggingHandler attachment to `logging.getLogger("ninja")` at DEBUG level -- all `ninja.*` child loggers now propagate to HEC via Python's logger hierarchy
3. **main.py lifespan**: Added `logging.getLogger("claude_agent_sdk")` wired to HECLoggingHandler at DEBUG level
4. **router.py**: Renamed logger from `__name__` (`src.router`) to `"ninja.router"`
5. **interview.py**: Added `import logging` and `logger = logging.getLogger("ninja.ui.interview")` -- was completely missing a logger

**Commits:**
- `d83677f`: RED -- failing tests for logger naming and HEC wiring
- `525e872`: GREEN -- implementation making all tests pass

## Logger Name Map (After)

| Module | Logger Name | Status |
|--------|-------------|--------|
| main.py | ninja.main | Fixed (was `src.main`) |
| router.py | ninja.router | Fixed (was `src.router`) |
| session.py | ninja.ui.session | Already correct |
| introspect.py | ninja.ui.introspect | Already correct |
| interview.py | ninja.ui.interview | Added (was missing) |

## HEC Propagation Path

```
logging.getLogger("ninja")  <-- HECLoggingHandler attached here
  |-- ninja.main             (main.py)
  |-- ninja.router           (router.py)
  |-- ninja.ui.session       (session.py)
  |-- ninja.ui.introspect    (introspect.py)
  |-- ninja.ui.interview     (interview.py)

logging.getLogger("claude_agent_sdk")  <-- HECLoggingHandler attached separately
```

## Deviations from Plan

None -- plan executed exactly as written.

## Decisions Made

1. **Hierarchy-level attachment over per-module**: Attaching HECLoggingHandler to the `"ninja"` parent logger means any future `ninja.*` loggers automatically propagate to HEC without code changes.
2. **Source-file-reading tests over import-based**: Tests for main.py use file reading instead of `inspect.getsource()` to avoid triggering `get_settings()` which requires env vars.

## Verification

All 9 tests pass:
```
tests/test_gateway_logging.py::TestGW01ModuleLoggerNames::test_main_logger_name_is_ninja_main PASSED
tests/test_gateway_logging.py::TestGW01ModuleLoggerNames::test_router_logger_name_is_ninja_router PASSED
tests/test_gateway_logging.py::TestGW01ModuleLoggerNames::test_interview_has_ninja_ui_interview_logger PASSED
tests/test_gateway_logging.py::TestGW01ModuleLoggerNames::test_session_logger_name_is_ninja_ui_session PASSED
tests/test_gateway_logging.py::TestGW01ModuleLoggerNames::test_introspect_logger_name_is_ninja_ui_introspect PASSED
tests/test_gateway_logging.py::TestGW01ModuleLoggerNames::test_all_five_modules_use_ninja_prefix PASSED
tests/test_gateway_logging.py::TestGW01HECHierarchyAttachment::test_lifespan_attaches_hec_to_ninja_logger PASSED
tests/test_gateway_logging.py::TestGW02SDKLoggerWiring::test_lifespan_contains_claude_agent_sdk_logger PASSED
tests/test_gateway_logging.py::TestGW02SDKLoggerWiring::test_lifespan_wires_both_ninja_and_sdk PASSED
```
