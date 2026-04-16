---
phase: 41-verbosity-control
plan: 01
subsystem: agent-gateway
tags: [hec, verbosity, config, telemetry]
dependency_graph:
  requires: []
  provides: [GatewayConfig.hec_verbose, D-33 verbose guard]
  affects: [agent-gateway/src/config.py, agent-gateway/src/ui/session.py]
tech_stack:
  added: []
  patterns: [env-var-toggle, guard-clause]
key_files:
  created:
    - agent-gateway/tests/test_verbosity_control.py
  modified:
    - agent-gateway/src/config.py
    - agent-gateway/src/ui/session.py
    - agent-gateway/tests/test_message_routing.py
decisions:
  - Used alias="HEC_VERBOSE" (bare env var) matching existing pattern for LOG_LEVEL, MAX_CONCURRENT_AGENTS
  - Source inspection tests for structured telemetry independence (avoids asyncio.create_task event loop issues in sync tests)
metrics:
  duration: 296s
  completed: 2026-04-16T19:57:57Z
  tasks: 2/2
  files_changed: 4
---

# Phase 41 Plan 01: HEC Verbosity Control Summary

Configurable D-33 dual-write via `hec_verbose` boolean on GatewayConfig -- off by default, structured telemetry always flows.

## What Was Done

### Task 1: Add hec_verbose field to GatewayConfig and write tests (TDD)
- **Commit:** `4042fe5`
- Added `hec_verbose: bool = Field(default=False, alias="HEC_VERBOSE")` to `GatewayConfig`
- Created `test_verbosity_control.py` with 11 tests covering:
  - Config defaults (False), env var true/false parsing
  - D-33 dual-write suppression when verbose=False
  - D-33 dual-write activation when verbose=True
  - Structured telemetry (`_hec_write_hook`, `_hec_write_message`) independence from hec_verbose

### Task 2: Guard D-33 dual-writes behind hec_verbose setting
- **Commit:** `faab73d`
- Modified `_enqueue_event` D-33 block: `if _hec_writer is not None and get_settings().gateway.hec_verbose:`
- Modified LLM usage dual-write block: same guard pattern
- Both sites annotated with `(VERB-01: configurable)` comment
- Structured telemetry helpers (`_hec_write_hook`, `_hec_write_message`) left untouched

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Fixed test_message_routing.py mock_hec_writer fixture**
- **Found during:** Task 2
- **Issue:** The `get_settings()` call in the guarded D-33 block triggered `ValidationError` for missing `SPLUNK_PASSWORD`/`SPLUNK_HEC_TOKEN` env vars in 3 existing tests that mock `_hec_writer` but did not mock `get_settings`.
- **Fix:** Added `get_settings` mock (with `hec_verbose=True`) to `mock_hec_writer` fixture in `test_message_routing.py`, restoring original D-33 behavior for those tests.
- **Files modified:** `agent-gateway/tests/test_message_routing.py`
- **Commit:** `faab73d`

## Verification

- 50 tests pass across `test_verbosity_control.py`, `test_hook_callbacks.py`, `test_message_routing.py`
- `hec_verbose` appears in config.py (field definition + alias)
- `hec_verbose` appears in session.py only in D-33 guard lines (2 occurrences)
- `_hec_write_hook` and `_hec_write_message` function bodies contain zero references to `hec_verbose`

## Self-Check: PASSED

- All 4 key files exist on disk
- Both task commits (4042fe5, faab73d) found in git log
- 50/50 tests passing
