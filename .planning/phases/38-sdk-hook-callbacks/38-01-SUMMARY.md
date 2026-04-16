---
phase: 38-sdk-hook-callbacks
plan: 01
subsystem: agent-gateway/session
tags: [hooks, hec, telemetry, timing, sdk]
dependency_graph:
  requires: []
  provides: [_hec_write_hook, 9-hook-callbacks, tool-timing, step-timing]
  affects: [agent-gateway/src/ui/session.py]
tech_stack:
  added: []
  patterns: [fire-and-forget-hec, closure-timing-dicts, tool-use-id-pairing]
key_files:
  created:
    - agent-gateway/tests/test_hook_callbacks.py
  modified:
    - agent-gateway/src/ui/session.py
decisions:
  - "_hec_write_hook placed at module level (not inside _make_hooks) for testability and reuse"
  - "Timing dicts (tool_start_times, subagent_start_times) scoped inside _make_hooks closure per-session"
  - "asyncio.create_task wraps inner async _send() rather than direct send_event call for exception isolation"
metrics:
  duration: 357s
  completed: "2026-04-16"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 2
  lines_added: ~646
---

# Phase 38 Plan 01: SDK Hook Callbacks Summary

All 9 SDK hook callbacks implemented in _make_hooks factory with per-tool timing (HOOK-02), per-step timing (HOOK-03), and fire-and-forget HEC telemetry writes as sourcetype="ninja:agent:hook".

## What Was Done

### Task 1: Implement _hec_write_hook helper and expand _make_hooks

Added `_hec_write_hook` as a module-level synchronous function that constructs a structured HEC event and spawns it via `asyncio.create_task(_send())` -- never blocking SSE delivery. The inner `_send()` coroutine catches all exceptions to prevent event loop disruption.

Expanded `_make_hooks` from 3 hooks (SubagentStart, SubagentStop, empty PreToolUse) to all 9 SDK hooks:

| Hook | Purpose | Key Fields |
|------|---------|------------|
| PreToolUse | Records tool start time | tool_name, tool_use_id, tool_input_preview (500 char), tool_input_size |
| PostToolUse | Computes tool_duration_ms via tool_use_id pairing | tool_response_preview (500 char), tool_response_size, tool_duration_ms |
| PostToolUseFailure | Computes duration + captures error | error, is_interrupt, tool_duration_ms |
| SubagentStart | SSE agent_start + records step start time | subagent_id, subagent_type, pipeline_step |
| SubagentStop | SSE agent_complete + computes step_duration_ms | subagent_transcript_path, step_duration_ms |
| PreCompact | Logs context compaction | trigger, custom_instructions |
| Stop | Logs session stop intent | stop_hook_active |
| Notification | Logs CLI notifications | notification_type, title, message |
| UserPromptSubmit | Logs initial prompt | prompt_preview (500 char), prompt_length |

**Commits:** `36be0ca` (RED: failing tests), `d2dcbf8` (GREEN: implementation)

### Task 2: Comprehensive tests for hook callbacks and timing logic

19 tests across 4 test classes covering all 3 requirements:

- **TestHook01AllNineRegistered** (6 tests): All 9 keys present, non-empty callbacks, _hec_write_hook callable with create_task, no-op when writer is None, correct sourcetype
- **TestHook02PerToolTiming** (6 tests): pre returns {}, duration computed on post, duration None when no pre, response truncation, failure includes error, failure computes duration
- **TestHook03PerStepTiming** (4 tests): SSE agent_start preserved, SSE agent_complete preserved, step duration computed, step duration None when no start
- **TestOtherHooks** (3 tests): pre_compact trigger, notification message/type, prompt truncation

SDK mock strategy: Module-level mock of claude_agent_sdk with real HookMatcher replacement class, injected into sys.modules before session import.

**Commit:** `36be0ca` (tests written in TDD RED phase)

## Deviations from Plan

None -- plan executed exactly as written.

## Decisions Made

1. **_hec_write_hook at module level**: Placed outside _make_hooks for direct importability in tests and potential reuse by future message logging (Phase 39).
2. **Timing dicts inside closure**: `tool_start_times` and `subagent_start_times` are per-session via closure scope, garbage collected when session ends (T-38-02 accepted risk).
3. **Inner async _send()**: Wrapped `_hec_writer.send_event` in a nested coroutine with try/except to isolate HEC failures from the event loop (T-38-03 mitigation).

## Self-Check: PASSED

- FOUND: agent-gateway/src/ui/session.py
- FOUND: agent-gateway/tests/test_hook_callbacks.py
- FOUND: .planning/phases/38-sdk-hook-callbacks/38-01-SUMMARY.md
- FOUND: commit 36be0ca (test RED)
- FOUND: commit d2dcbf8 (feat GREEN)
- 19/19 tests pass
