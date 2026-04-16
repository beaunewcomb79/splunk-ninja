---
phase: 40-session-lifecycle-gateway-logging
plan: 01
subsystem: agent-gateway/ui
tags: [telemetry, lifecycle, hec, session, observability]
dependency_graph:
  requires: [phase-38-hook-callbacks, phase-39-message-routing]
  provides: [session-start-event, session-end-event, context-usage-event, lifecycle-sourcetype]
  affects: [agent-gateway/src/ui/session.py]
tech_stack:
  added: []
  patterns: [fire-and-forget-hec-write, session-lifecycle-bookends, cumulative-token-tracking]
key_files:
  created:
    - agent-gateway/tests/test_lifecycle_events.py
  modified:
    - agent-gateway/src/ui/session.py
key_decisions:
  - "_hec_write_lifecycle uses event_type as discriminator (not hook or message_type) to distinguish from Phase 38/39 helpers"
  - "context_usage emitted only on step transitions (on_subagent_stop) not on timer -- max ~6 events per session (T-40-02 mitigation)"
  - "num_turns added to session._usage dict alongside cost/tokens for session_end completeness"
  - "TaskProgressMessage total_tokens accumulated into input bucket since it lacks input/output split"
metrics:
  duration: 5m
  completed: 2026-04-16
  tasks_completed: 1
  tasks_total: 1
  test_count: 18
  files_modified: 2
---

# Phase 40 Plan 01: Session Lifecycle Events Summary

**TL;DR:** Fire-and-forget _hec_write_lifecycle helper emitting session_start/session_end bookends and context_usage snapshots to sourcetype=ninja:agent:lifecycle, with cumulative token tracking on SessionInfo.

## What Was Done

### Task 1: Add _hec_write_lifecycle helper and session_start/session_end/context_usage emissions (TDD)

**RED:** Created test_lifecycle_events.py with 18 tests covering all LIFE-01, LIFE-02, LIFE-03 requirements. Tests verified import failure (function did not exist).

**GREEN:** Modified session.py with the following additions:

1. **_hec_write_lifecycle helper** (after _hec_write_message): Same fire-and-forget pattern as Phase 38/39 helpers. Uses `event_type` as the discriminator field and `sourcetype="ninja:agent:lifecycle"`. No-ops when `_hec_writer is None`.

2. **_get_sdk_version helper**: Attempts `import claude_agent_sdk` and reads `__version__`, returns `"unknown"` on failure.

3. **SessionInfo tracking fields**: Added `_steps_completed: list` (tracks completed pipeline steps) and `_cumulative_tokens: dict` (running input/output token totals).

4. **session_start emission**: In `WorkflowSessionManager.create_session()`, after SessionInfo creation and before SDK task spawn. Includes command, arguments, gateway_version, sdk_version, model.

5. **session_end emission**: In `_cleanup()`, inside the `finished_at is None` guard. Includes final_status, total_duration_ms, total_cost_usd, total_input_tokens, total_output_tokens, num_turns, steps_completed, error_message. Does not double-emit on repeated cleanup calls.

6. **context_usage emission**: In `on_subagent_stop` hook, after step completion tracking. Computes utilization_pct from cumulative input+output tokens vs 200000 context window.

7. **Token accumulation**: ResultMessage handler accumulates input_tokens and output_tokens. TaskProgressMessage handler accumulates total_tokens (into input bucket since no split available).

8. **Step tracking**: on_subagent_stop appends the resolved step name to `session._steps_completed`.

## Commits

| Hash | Type | Description |
|------|------|-------------|
| ccd1344 | test | RED: add 18 failing tests for session lifecycle events |
| 75d4357 | feat | GREEN: implement _hec_write_lifecycle, session_start, session_end, context_usage |

## Test Results

- 18 new lifecycle tests: ALL PASS
- 19 existing Phase 38 hook tests: ALL PASS
- 20 existing Phase 39 message routing tests: ALL PASS
- **57 total telemetry tests: ALL PASS**

## Verification

```
_hec_write_lifecycle occurrences in session.py: 4 (def + 3 emission calls)
ninja:agent:lifecycle sourcetype: 1 (in helper)
session_start references: 3
session_end references: 4
context_usage references: 4
_steps_completed references: 3 (field def + append + list())
_cumulative_tokens references: 5 (field def + 3 accumulations + usage read)
test functions: 18 (exceeds minimum 12)
```

## Deviations from Plan

None -- plan executed exactly as written.

## Known Stubs

None.

## Self-Check: PASSED
