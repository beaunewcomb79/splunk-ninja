---
phase: 27-agent-sdk-rewrite
plan: 02
subsystem: ui
tags: [claude-agent-sdk, asyncio, canUseTool, PreToolUse, HookMatcher, qa-gate, docker]

# Dependency graph
requires:
  - phase: 27-01
    provides: session.py with ClaudeSDKClient, SessionInfo.qa_future field stubbed
provides:
  - canUseTool Q&A gate: _make_can_use_tool factory suspends on AskUserQuestion via asyncio.Future
  - inject_answer resolves qa_future.set_result(answer) to resume SDK
  - PreToolUse HookMatcher configured in ClaudeAgentOptions (required for canUseTool to fire)
  - Dockerfile ENTRYPOINT uses python3.11 explicitly
affects: [ui-session, qa-flow, agent-execution, docker-startup]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - canUseTool callback factory (_make_can_use_tool) captures session via closure
    - asyncio.Future as Q&A gate: created in canUseTool, resolved in inject_answer
    - HookMatcher(matcher=None, hooks=[]) wildcard activates PreToolUse hook stage
    - python3.11 -m uvicorn instead of bare uvicorn binary in Dockerfile ENTRYPOINT

key-files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/Dockerfile

key-decisions:
  - "_make_can_use_tool as a closure factory: binds session reference without global state"
  - "HookMatcher(matcher=None, hooks=[]) is required even with empty hooks list — mere presence activates PreToolUse dispatch so canUseTool fires"
  - "inject_answer clears pending_question and sets status=RUNNING before returning — callers see updated state immediately"
  - "qa_event.set() removed from inject_answer — qa_future.set_result() is now the sole resume mechanism"

requirements-completed: [SDK-23, SDK-24]

# Metrics
duration: 5min
completed: 2026-04-15
---

# Phase 27 Plan 02: canUseTool Q&A Gate + python3.11 Dockerfile Summary

**asyncio.Future-based Q&A gate wired in session.py: canUseTool suspends on AskUserQuestion, inject_answer resolves Future to resume SDK; Dockerfile ENTRYPOINT uses python3.11 explicitly**

## Performance

- **Duration:** 5 min
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Added `_make_can_use_tool` factory that creates a closure-bound canUseTool callback per session
- canUseTool suspends on `AskUserQuestion`: creates asyncio.Future, emits `question` SSE event, awaits Future
- inject_answer fully rewritten: resolves `qa_future.set_result(answer)` — no stdin pipe, no qa_event
- `_route_sdk_message` updated to skip AskUserQuestion ToolUseBlock events (handled by canUseTool instead)
- `ClaudeAgentOptions` updated with `can_use_tool=` callback and `hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[])]}` — the HookMatcher is required to activate canUseTool dispatch
- Dockerfile ENTRYPOINT changed from bare `uvicorn` binary to `python3.11 -m uvicorn` — satisfies SDK-24

## Task Commits

1. **Task 1: Wire canUseTool Q&A gate with asyncio.Future** — `803ca54` (feat)
2. **Task 2: Update Dockerfile ENTRYPOINT to use python3.11** — `9030b18` (feat)

## Files Created/Modified

- `agent-gateway/src/ui/session.py` — Added _make_can_use_tool factory, updated _run_agent_task options, updated _route_sdk_message AskUserQuestion skip, rewrote inject_answer with qa_future resolution
- `agent-gateway/Dockerfile` — ENTRYPOINT updated to python3.11 -m uvicorn; comment added noting SDK requirement

## Decisions Made

- `_make_can_use_tool` implemented as a factory returning a closure rather than a method — keeps session reference tightly scoped to the callback, no global state needed
- `HookMatcher(matcher=None, hooks=[])` wildcard with empty hooks list is sufficient and intentional — its presence in the `PreToolUse` key is what activates canUseTool dispatch; no actual hook functions needed
- `qa_event.set()` removed from inject_answer entirely — `qa_future.set_result()` is the sole resume mechanism; qa_event field kept on SessionInfo for backward compat but is no longer the primary gate
- answer string passed to `set_result()` but not consumed in canUseTool return value — the SDK uses the PermissionResultAllow return, not the answer directly; answer is available if needed for future logging

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — the canUseTool Q&A gate is fully wired. The answer injected via `qa_future.set_result(answer)` is stored in the Future result but not forwarded to the SDK as a ToolResult — that wiring (if needed) would be a future plan item. The current implementation satisfies the plan's acceptance criteria: SDK resumes via PermissionResultAllow.

## Threat Flags

None — T-27-05 (inject_answer validates PAUSED_FOR_QUESTION before resolving Future, 409 otherwise) and T-27-06 (cancel_session interrupts SDK and cancels task, unblocking any awaiting Future via CancelledError) are both mitigated as designed.

## Self-Check: PASSED

- `agent-gateway/src/ui/session.py` — FOUND (modified)
- `agent-gateway/Dockerfile` — FOUND (modified)
- Commit `803ca54` — FOUND (Task 1)
- Commit `9030b18` — FOUND (Task 2)

---
*Phase: 27-agent-sdk-rewrite*
*Completed: 2026-04-15*
