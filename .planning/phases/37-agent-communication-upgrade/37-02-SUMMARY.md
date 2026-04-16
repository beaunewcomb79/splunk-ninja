---
phase: 37-agent-communication-upgrade
plan: 02
subsystem: ui-session-hooks
tags: [sdk-hooks, sse-events, pipeline-lifecycle, terminal-cleanup]
dependency_graph:
  requires: [37-01]
  provides: [subagent-lifecycle-hooks, terminal-cleanup]
  affects: [agent-gateway/src/ui/session.py, apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts]
tech_stack:
  added: []
  patterns: [factory-closure-hooks, terminal-sweep]
key_files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
decisions:
  - "Hook callbacks receive plain dicts, not typed SDK classes -- no new imports needed"
  - "PreToolUse placeholder preserved in hooks dict for future use"
  - "Terminal cleanup uses 'complete' status for complete handler and 'error' status for error handler"
metrics:
  duration: 160s
  completed: 2026-04-16T05:34:55Z
  tasks: 2/2
  files_modified: 2
---

# Phase 37 Plan 02: SDK Hooks and Terminal Cleanup Summary

SubagentStart/SubagentStop SDK hooks wired via _make_hooks factory to emit agent_start/agent_complete SSE events, with frontend terminal cleanup sweeping any still-running steps on session end.

## Changes Made

### Task 1: _make_hooks factory and ClaudeAgentOptions wiring
**Commit:** 85cbe31

Added `_make_hooks(session)` factory function to `session.py` following the same closure pattern as `_make_can_use_tool`. The factory creates two async hook callbacks:

- **on_subagent_start**: Maps `agent_type` from SDK input to pipeline step name via `SUBAGENT_TO_STEP` (with case-insensitive fallback), sets `session.current_step`, emits `agent_start` SSE event.
- **on_subagent_stop**: Same mapping logic, emits `agent_complete` SSE event with `is_error: False`.

Both callbacks return `{}` immediately after the quick `_enqueue_event` call (T-37-02 mitigation -- never block the SDK event loop).

The returned hooks dict includes `SubagentStart`, `SubagentStop`, and `PreToolUse` (empty placeholder preserved). This replaces the hardcoded placeholder in `_run_agent_task`.

Keyword heuristics in `_route_sdk_message` remain untouched as fallback per STATE.md constraint.

### Task 2: Frontend terminal cleanup in complete/error handlers
**Commit:** 5be2a21

Added a terminal cleanup pass at the beginning of both the `complete` and `error` case handlers in `useWorkflowSSE.ts`:

- **Complete handler**: Iterates all steps, marks any with `status === 'running'` as `'complete'` before calling `completeSession()`.
- **Error handler**: Same sweep but marks running steps as `'error'` before calling `failSession()`.

This is the safety net for cases where SubagentStop does not fire on abnormal exit -- no pipeline steps get stuck in "running" status.

## Deviations from Plan

None -- plan executed exactly as written.

## Decisions Made

1. **No new imports needed**: Hook callbacks receive plain dicts from the SDK, not typed `SubagentStartHookInput`/`SubagentStopHookInput` classes. This avoids unnecessary coupling to SDK internals.
2. **PreToolUse placeholder preserved**: The hooks dict keeps an empty `PreToolUse` entry for future use, matching the original placeholder behavior.
3. **Error vs complete in terminal cleanup**: The complete handler marks orphaned running steps as `'complete'` (normal termination), while the error handler marks them as `'error'` (abnormal termination).

## Verification Results

- Python AST parse: PASS (valid syntax)
- `_make_hooks` function found with inner functions `on_subagent_start`, `on_subagent_stop`
- `SubagentStart` key present in hooks dict (3 references in file)
- `SubagentStop` key present in hooks dict (4 references in file)
- `agent_start` SSE event emitted in `on_subagent_start`
- `agent_complete` SSE event emitted in `on_subagent_stop`
- `hooks = _make_hooks(session)` call site in `_run_agent_task`
- Old placeholder `hooks={"PreToolUse": ...}` removed
- `_route_sdk_message` keyword heuristics intact (lines 455, 459)
- Terminal cleanup appears in both complete (line 231) and error (line 285) handlers
- Cleanup runs BEFORE `completeSession`/`failSession` calls
- `s.status === 'running'` condition present in both cleanup loops

## Commits

| Task | Commit  | Description |
|------|---------|-------------|
| 1    | 85cbe31 | feat(37-02): create _make_hooks factory with SubagentStart/SubagentStop SDK hooks |
| 2    | 5be2a21 | feat(37-02): add terminal cleanup for running steps in complete/error handlers |
