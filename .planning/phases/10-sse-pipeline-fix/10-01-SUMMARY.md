---
phase: 10-sse-pipeline-fix
plan: "01"
subsystem: agent-gateway/ui
tags: [sse, pipeline, step-detection, session-management]
dependency_graph:
  requires: []
  provides: [structured-step-detection, step-field-in-sse-events]
  affects: [apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts]
tech_stack:
  added: []
  patterns: [SUBAGENT_TO_STEP allowlist lookup, multi-field tool_input inspection]
key_files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py
decisions:
  - "SUBAGENT_TO_STEP uses exact-match dict (allowlist) — prevents injection from arbitrary tool_input values"
  - "Check four field names (subagent_type, agent_type, command_name, name) plus tool_name itself — handles Claude CLI version variance"
  - "Text-scan fallback preserved — both mechanisms set session.current_step; tool_use detection fires on structured events which is more reliable"
metrics:
  duration_minutes: 5
  completed_date: "2026-04-14"
  tasks_completed: 1
  tasks_total: 1
  files_changed: 1
---

# Phase 10 Plan 01: SSE Pipeline Fix — Step Detection Summary

## One-liner

Added `SUBAGENT_TO_STEP` allowlist dict and structured `tool_use` input inspection to session.py so pipeline DAG nodes receive reliable `step` field values in all SSE event payloads.

## What Was Built

### SUBAGENT_TO_STEP constant (session.py line 48)

A 6-entry dict mapping sub-agent display names to canonical pipeline step names:

```python
SUBAGENT_TO_STEP: dict[str, str] = {
    "Dashboard Builder":   "Builder",
    "Dashboard Optimizer": "Optimizer",
    "Dashboard Viz Tuner": "Viz Tuner",
    "Theme Builder":       "Theme Builder",
    "Dashboard Validator": "Validator",
    "Dashboard Deploy":    "Deploy",
}
```

Values are drawn exclusively from `PIPELINE_STEPS` — the same strings the frontend uses for DAG node matching.

### Structured tool_use detection (session.py — tool_use branch)

Before the `AskUserQuestion` check, the code now inspects `tool_input` for four candidate field names (`subagent_type`, `agent_type`, `command_name`, `name`) and checks `tool_name` itself. Any exact match against `SUBAGENT_TO_STEP` sets `session.current_step` and emits a debug log. This fires on structured events, making it more reliable than the keyword scan on free-form text.

### step field in all event payloads

All four SSE event types that the frontend consumes now carry `step`:

| Event type | step field before | step field after |
|------------|------------------|-----------------|
| progress   | present (unchanged) | present |
| tool_use   | absent | `session.current_step` |
| error      | absent | `session.current_step` |
| complete   | absent | `session.current_step` |

### Text-scan fallback preserved

The existing `for step in PIPELINE_STEPS: if step in text_content` block in the `text` branch remains unchanged. Both detection paths write to `session.current_step`; whichever fires last wins. This is intentional — the text scan still provides coverage for agents that emit step keywords in their output text.

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| Task 1 | `539af3b` | feat(10-01): add SUBAGENT_TO_STEP detection and step field to SSE event payloads |

## Verification Results

```
SYNTAX OK
"step": session.current_step  → 4 matches (progress, tool_use, error, complete)
SUBAGENT_TO_STEP              → 5 references (definition + detection loop + tool_name check + debug log)
Dashboard Builder             → FOUND in SUBAGENT_TO_STEP
Step detected via tool_use    → FOUND (debug log)
for step in PIPELINE_STEPS    → FOUND (text-scan fallback preserved)
```

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None.

## Threat Flags

No new network endpoints, auth paths, file access patterns, or schema changes introduced. The `step` field added to SSE payloads contains only values from the `SUBAGENT_TO_STEP` allowlist — the same 6 pipeline stage names already present in `progress` events. T-10-01 and T-10-02 mitigations are in place (allowlist lookup, no eval, truncation at 200 chars).

## Self-Check: PASSED

- [x] `agent-gateway/src/ui/session.py` — exists and modified
- [x] Commit `539af3b` — verified via `git rev-parse --short HEAD`
- [x] Syntax OK — `python3 -c "import ast; ast.parse(...)"` passes
- [x] 4 occurrences of `"step": session.current_step`
- [x] SUBAGENT_TO_STEP dict with 6 mappings
- [x] Text-scan fallback preserved
