---
phase: 39-message-routing-expansion
plan: 01
subsystem: agent-gateway/ui
tags: [telemetry, hec, sdk-messages, sse, fire-and-forget]
dependency_graph:
  requires: [phase-38-sdk-hook-callbacks]
  provides: [_hec_write_message, expanded-_route_sdk_message, subagent_progress-SSE]
  affects: [agent-gateway/src/ui/session.py, Phase-42-UI-consumption]
tech_stack:
  added: []
  patterns: [fire-and-forget-asyncio-create-task, isinstance-subclass-ordering]
key_files:
  created:
    - agent-gateway/tests/test_message_routing.py
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/tests/test_hook_callbacks.py
decisions:
  - "_hec_write_message follows identical pattern to _hec_write_hook (fire-and-forget via asyncio.create_task)"
  - "isinstance ordering: Task subclasses before SystemMessage catch-all, RateLimitEvent after SystemMessage"
  - "TaskUsage accessed via dict .get() with isinstance guard for forward compatibility"
  - "Test mock patching: session module type references patched unconditionally to handle cross-test-file SDK mock conflicts"
metrics:
  duration_seconds: 475
  completed: "2026-04-16T19:29:13Z"
  tasks_completed: 1
  tasks_total: 1
  tests_added: 20
  tests_total_passing: 39
---

# Phase 39 Plan 01: Message Routing Expansion Summary

**_hec_write_message helper and expanded _route_sdk_message handling ThinkingBlock, ToolResultBlock, Task* messages, RateLimitEvent, and enhanced ResultMessage -- all producing structured HEC events with sourcetype=ninja:agent:message**

## What Was Done

### Task 1: Add _hec_write_message helper and expand _route_sdk_message (TDD)

**RED phase:** Created 20 failing tests in `test_message_routing.py` covering all 5 MSG requirements plus the _hec_write_message helper. Tests used real dataclass mocks (not MagicMock) for isinstance-dependent checks.

**GREEN phase:** Implemented all changes in `session.py`:

1. **Expanded imports** (line 34-42): Added `SystemMessage`, `TaskStartedMessage`, `TaskProgressMessage`, `TaskNotificationMessage`, `RateLimitEvent` to the SDK import block.

2. **Added `_hec_write_message` helper** (line 93-126): Same fire-and-forget pattern as `_hec_write_hook` from Phase 38 -- constructs event with common fields (session_id, agent_name, step_name, splunk_user, timestamp, duration_ms, message_type), merges payload, uses `asyncio.create_task()` for non-blocking HEC write with `sourcetype="ninja:agent:message"`.

3. **MSG-01 ThinkingBlock** (line 569-574): Inside AssistantMessage content block iteration, ThinkingBlock now produces HEC event with `thinking_preview` (truncated to 500 chars) and `thinking_length`. No SSE emission (HEC only).

4. **MSG-02 ToolResultBlock** (line 576-584): Both inside AssistantMessage blocks and UserMessage blocks, ToolResultBlock produces HEC event with `result_preview`, `result_size`, `is_error`. Handles `content=None` gracefully.

5. **MSG-03 TaskStartedMessage** (line 707-714): Produces HEC event with `task_id`, `description`, `task_type`, `tool_use_id`.

6. **MSG-03 TaskProgressMessage** (line 716-733): Produces HEC event with `task_id`, `description`, `last_tool_name`, and usage fields. Additionally enqueues SSE `subagent_progress` event (Phase 42 dependency).

7. **MSG-03 TaskNotificationMessage** (line 735-746): Produces HEC event with `task_id`, `task_status`, `task_summary`, `output_file`, and usage fields.

8. **SystemMessage catch-all** (line 748-751): Future-proof handler for unrecognized SystemMessage subtypes.

9. **MSG-04 RateLimitEvent** (line 753-762): Produces HEC event with `status`, `utilization`, `resets_at`, `rate_limit_type`, `overage_status`.

10. **MSG-05 ResultMessage enhancement** (line 621-633): Added `_hec_write_message` call after existing LLM usage HEC write, including `num_turns`, `stop_reason`, `total_cost_usd`, `duration_api_ms`, `input_tokens`, `output_tokens`, `model`, `permission_denials`, `errors`.

11. **UserMessage handler** (line 764-774): Iterates UserMessage content blocks for ToolResultBlock instances, producing HEC events.

12. **Updated test_hook_callbacks.py** mock setup to include new SDK type names so both test files work independently.

## Commits

| Hash | Type | Description |
|------|------|-------------|
| 4ecad39 | test | Add failing tests for message routing expansion (20 tests) |
| ce953b5 | feat | Implement all SDK message routing with _hec_write_message helper |

## Acceptance Criteria Results

| Criterion | Expected | Actual | Status |
|-----------|----------|--------|--------|
| `_hec_write_message` occurrences in session.py | >= 8 | 10 | PASS |
| `sourcetype.*ninja:agent:message` in session.py | >= 1 | 1 | PASS |
| Task message types in session.py | >= 5 | 5 | PASS |
| `RateLimitEvent` in session.py | >= 2 | 2 | PASS |
| `subagent_progress` in session.py | >= 1 | 1 | PASS |
| Enhanced ResultMessage fields | >= 3 | 3 | PASS |
| Test count in test_message_routing.py | >= 15 | 20 | PASS |
| All tests pass | exit 0 | 39 passed | PASS |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Python 3.9 type hint compatibility**
- **Found during:** Test file creation
- **Issue:** Plan used Python 3.11+ `str | None` syntax but runtime is Python 3.9
- **Fix:** Used `Optional[str]` from typing module instead
- **Files modified:** agent-gateway/tests/test_message_routing.py

**2. [Rule 3 - Blocking] Cross-test SDK mock conflicts**
- **Found during:** GREEN phase verification (running both test files together)
- **Issue:** test_hook_callbacks.py sets SDK types to MagicMock; test_message_routing.py needs real dataclasses for isinstance checks. When tests run in sequence, session module caches stale MagicMock references.
- **Fix:** Unconditionally patch session module's type references after import in test_message_routing.py; added new SDK type names to test_hook_callbacks.py mock setup.
- **Files modified:** agent-gateway/tests/test_message_routing.py, agent-gateway/tests/test_hook_callbacks.py

## Threat Surface Check

No new network endpoints, auth paths, file access patterns, or schema changes introduced. All changes are internal message routing within the existing session.py module. Thinking_preview and result_preview are truncated to 500 chars per T-39-01 mitigation.

## Self-Check: PASSED

- FOUND: agent-gateway/src/ui/session.py
- FOUND: agent-gateway/tests/test_message_routing.py
- FOUND: 39-01-SUMMARY.md
- FOUND: commit 4ecad39 (test RED phase)
- FOUND: commit ce953b5 (feat GREEN phase)
