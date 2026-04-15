---
phase: 24-multi-stage-pipeline-cancellation
plan: "01"
subsystem: agent-gateway/ui
tags: [sdk, session, timeout, cancellation, lifecycle]
dependency_graph:
  requires: [23-01, 23-02]
  provides: [SDK-06, SDK-07, SDK-08]
  affects: [agent-gateway/src/ui/session.py, agent-gateway/src/ui/router.py]
tech_stack:
  added: []
  patterns:
    - ClaudeSDKClient async context manager (replaces standalone query())
    - asyncio.wait_for session timeout wrapper
    - Per-stage monotonic watchdog (_check_stage_timeout)
    - interrupt+drain cancellation pattern (SDK-08, Pitfall 7)
key_files:
  created:
    - agent-gateway/tests/test_session_lifecycle.py
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/ui/router.py
decisions:
  - ClaudeSDKClient context manager preferred over standalone query() for proper session lifecycle
  - SESSION_TIMEOUT=900s (15 min) overall; per-stage watchdog catches individual runaway stages
  - interrupt+drain is primary cancellation path; task.cancel() only as fallback when client=None
  - stage_started_at uses time.monotonic() to avoid wall-clock drift issues
  - _check_stage_timeout called after each message (not on a timer) to stay in asyncio event loop
metrics:
  duration: "~12 minutes"
  completed: "2026-04-15T08:07:22Z"
  tasks_completed: 2
  files_modified: 3
---

# Phase 24 Plan 01: ClaudeSDKClient Lifecycle + Timeout + Cancellation Summary

Upgraded `session.py` from standalone `query()` to `ClaudeSDKClient` context manager, added session-level and per-stage timeout protection, and implemented proper cancellation using `client.interrupt()` + drain.

## What Was Built

**ClaudeSDKClient lifecycle (SDK-06):** `_run_agent_task` now uses `async with ClaudeSDKClient(options=ClaudeAgentOptions(**options)) as client` instead of the standalone `query()` generator. The client instance is stored on `session.client` for access by `cancel_session`.

**Session timeout (SDK-07):** The full query loop is wrapped with `asyncio.wait_for(_run_query(), timeout=SESSION_TIMEOUT)` where `SESSION_TIMEOUT = 900` (15 minutes). On timeout, `client.interrupt()` + drain runs before transitioning to ERROR state.

**Per-stage watchdog (SDK-07):** `STAGE_TIMEOUTS` dict defines per-stage limits: Builder=300s, Optimizer=180s, Viz Tuner=120s, Theme Builder=120s, Validator=60s, Deploy=60s. `_check_stage_timeout()` is called after every message — it computes elapsed monotonic time against the current stage's limit and raises `asyncio.TimeoutError` if exceeded. The stage timer resets in `_route_sdk_message` whenever an Agent tool dispatch is detected.

**Interrupt+drain cancellation (SDK-08):** `cancel_session` now calls `session.client.interrupt()` then drains `client.receive_response()` until a `ResultMessage` (identified by `.subtype` + `.duration_ms` attributes). Falls back to `session.sdk_task.cancel()` only when `session.client is None` (startup edge case). Q&A Future is cancelled before interrupt to unblock the `canUseTool` callback.

## Tasks

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 | ClaudeSDKClient lifecycle + session timeout + per-stage watchdog | 2a2204e | session.py |
| 2 | Rewrite cancel_session with interrupt+drain pattern | 2447b63 | session.py, router.py |
| TDD | Failing tests (RED) committed before implementation | 99bf2b7 | tests/test_session_lifecycle.py |

## Deviations from Plan

None — plan executed exactly as written. All changes applied to the specified functions only. `_build_sdk_options`, `_make_qa_handler`, `_dummy_hook`, `_route_sdk_message` (except the one-line timer reset), `_enqueue_event`, `format_sse`, and all `WorkflowSessionManager` methods other than `cancel_session` were left unchanged.

## Verification Results

All 9 plan verification checks pass:
1. `async with ClaudeSDKClient` count = 1
2. `asyncio.wait_for` count >= 1 (actual: 3)
3. `STAGE_TIMEOUTS` count >= 2 (actual: 3)
4. `SESSION_TIMEOUT` count >= 2 (actual: 6)
5. `_check_stage_timeout` count >= 2 (actual: 4)
6. `client.interrupt` count >= 2 (actual: 3)
7. `receive_response` count >= 2 (actual: 4)
8. `stage_started_at` count >= 3 (actual: 6)
9. No top-level `from claude_agent_sdk import query` — confirmed absent

All 16 TDD tests pass (GREEN).

## Known Stubs

None. All implementation is complete. The `ClaudeSDKClient` import is a lazy local import (inside `_run_agent_task`) which will fail at runtime if the SDK is not installed — this is intentional and matches the Phase 23 pattern for the same import.

## Threat Flags

No new threat surface introduced. The timeout and cancellation paths implement mitigations for T-24-01 and T-24-02 from the plan's threat model:
- T-24-01 (DoS — indefinite hang): mitigated via `asyncio.wait_for(SESSION_TIMEOUT=900s)` + per-stage watchdog
- T-24-02 (DoS — stuck drain): mitigated via try/except wrapping interrupt+drain with fallback to task.cancel()

## Self-Check: PASSED

- `agent-gateway/src/ui/session.py` exists and contains all required patterns
- `agent-gateway/tests/test_session_lifecycle.py` exists with 16 passing tests
- `agent-gateway/src/ui/router.py` docstring updated (SIGTERM → SDK client.interrupt())
- Commits 99bf2b7, 2a2204e, 2447b63 present in git log
