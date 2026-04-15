---
phase: 25-structured-events-frontend
plan: "01"
subsystem: agent-gateway/ui
tags: [sse, events, session, sdk, pipeline]
dependency_graph:
  requires: []
  provides: [agent_start-event, agent_complete-event, tool_start-event, tool_end-event]
  affects: [agent-gateway/src/ui/session.py]
tech_stack:
  added: []
  patterns: [structured-sdk-events, tool-input-summarizer]
key_files:
  modified:
    - agent-gateway/src/ui/session.py
decisions:
  - "Step transitions driven by structured Agent tool input substring match, not keyword text scanning"
  - "tool_start_times dict bounded by session lifetime + MAX_CONCURRENT_AGENTS=3 semaphore (T-25-02 accepted)"
  - "_summarize_tool_input truncates all outputs to 200 chars to prevent secret exposure via SSE (T-25-01)"
metrics:
  duration: "~10 minutes"
  completed: "2026-04-15T08:19:14Z"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 1
requirements: [SDK-09, SDK-10]
---

# Phase 25 Plan 01: Structured SSE Events Summary

Replaced heuristic keyword-scanning step detection with SDK-derived structured lifecycle events in `session.py`. The SSE stream now emits `agent_start`, `agent_complete`, `tool_start`, and `tool_end` events that the React frontend can consume for accurate pipeline DAG animation without brittle text scanning.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add tool_start_times, agent_start/tool_start events, _summarize_tool_input | 8042bb4 | agent-gateway/src/ui/session.py |
| 2 | Emit agent_complete/tool_end from ToolResultBlock, remove heuristics, update cleanup | 8042bb4 | agent-gateway/src/ui/session.py |

Both tasks modified the same file in a single coordinated transformation and share one commit.

## What Changed

### New SSE Event Types

| Event | Trigger | Key Fields |
|-------|---------|------------|
| `agent_start` | Agent tool ToolUseBlock | step, agent, tool_use_id |
| `agent_complete` | Agent tool ToolResultBlock | step, agent, tool_use_id, is_error |
| `tool_start` | Any non-Agent ToolUseBlock | step, tool, tool_use_id, input (summarized) |
| `tool_end` | Any non-Agent ToolResultBlock | step, tool, tool_use_id, duration_ms, is_error |

### Removed

- `SUBAGENT_TO_STEP` dict — 8-entry display name → canonical step mapping
- `SCRIPT_TO_STEP` dict — 4-entry script pattern → step mapping
- Keyword text scanning loops in TextBlock handler (`for step in PIPELINE_STEPS`, `for display_name, canonical in SUBAGENT_TO_STEP.items()`)
- Separate Bash-specific branch that scanned `SCRIPT_TO_STEP` for step detection

### Added

- `tool_start_times: dict` field on `SessionInfo` — maps `tool_use_id` → `time.monotonic()` start
- `_summarize_tool_input(tool_name, tool_input) -> str` — tool-specific human-readable summaries, max 200 chars
- Inline step detection in Agent dispatch: substring match on structured `tool_input` fields (not freeform text)
- `tool_start_times.clear()` in `_cleanup`
- Updated module docstring and `_route_sdk_message` docstring

## Step Detection Approach

Step transitions are now set **only** when the Agent tool dispatches a subagent (ToolUseBlock with `tool_name == "Agent"`). The agent name is extracted from the structured `tool_input` dict fields (`agent_name`, `name`, `subagent_type`, `description`) and matched against `PIPELINE_STEPS` via case-insensitive substring. This is SDK-driven structured data, not freeform narrative text — the distinction matters for reliability.

## Deviations from Plan

None — plan executed exactly as written.

## Threat Mitigations Applied

| Threat | Mitigation |
|--------|------------|
| T-25-01: Information disclosure via tool inputs | `_summarize_tool_input` truncates all outputs to 200 chars; extracts file paths and commands only, no credential fields |
| T-25-02: DoS via unbounded tool_start_times dict | Accepted — dict bounded by session lifetime and MAX_CONCURRENT_AGENTS=3; cleared in `_cleanup` |

## Known Stubs

None.

## Threat Flags

None — no new network endpoints, auth paths, or trust boundary crossings introduced.

## Self-Check: PASSED

- `agent-gateway/src/ui/session.py` exists and is valid Python (AST parse confirmed)
- Commit `8042bb4` exists in git log
- All 7 verification checks from plan pass:
  1. SUBAGENT_TO_STEP count: 0
  2. SCRIPT_TO_STEP count: 0
  3. agent_start count: 3 (>= 2)
  4. agent_complete count: 3 (>= 2)
  5. tool_start count: 10 (>= 2)
  6. tool_end count: 3 (>= 2)
  7. Python syntax: OK
