---
phase: 37-agent-communication-upgrade
plan: 01
subsystem: ui-session
tags: [chat-bubbles, tool-filtering, subprocess-hiding, sse-events]
dependency_graph:
  requires: []
  provides:
    - _SUBPROCESS_PATTERNS constant for subprocess command detection
    - _SUBPROCESS_CMD_RE combined regex for quick classification
    - Enhanced _format_tool_message with subprocess-aware formatting
    - Enhanced _is_meaningful_tool with subprocess detail-level demotion
  affects:
    - SSE tool_use events (message and level fields)
    - Chat bubble content in pipeline runner UI
tech_stack:
  added: []
  patterns:
    - Compiled regex pattern list with human-readable label tuples
    - Combined regex for quick boolean classification
key_files:
  modified:
    - agent-gateway/src/ui/session.py
decisions:
  - Subprocess patterns inserted AFTER known-script checks to preserve priority order
  - 8 patterns cover python3/python -c, bash -c, sh -c, node -e, ruby -e, perl -e, curl, wget
  - Dual approach -- _format_tool_message returns readable labels AND _is_meaningful_tool demotes to detail level
metrics:
  duration: 3m
  completed: 2026-04-16
  tasks_completed: 1
  tasks_total: 1
  files_modified: 1
---

# Phase 37 Plan 01: Subprocess Pattern Filtering Summary

Server-side filtering of subprocess invocations from chat bubbles via compiled regex patterns in _format_tool_message and detail-level demotion in _is_meaningful_tool

## What Was Done

### Task 1: Add subprocess pattern filtering to _format_tool_message and _is_meaningful_tool

**Commit:** `0416d5c`

Added two new constants near the existing `_LOW_LEVEL_TOOLS` in `agent-gateway/src/ui/session.py`:

1. **`_SUBPROCESS_PATTERNS`** -- a list of 8 `(compiled_regex, human_label)` tuples covering:
   - `python3 -c` / `python -c` -> "Running Python script"
   - `bash -c` -> "Running shell script"
   - `sh -c` -> "Running shell script"
   - `node -e` -> "Running Node script"
   - `ruby -e` / `ruby -E` -> "Running Ruby script"
   - `perl -e` / `perl -E` -> "Running Perl script"
   - `curl` -> "Making HTTP request"
   - `wget` -> "Downloading file"

2. **`_SUBPROCESS_CMD_RE`** -- a combined regex for boolean classification in `_is_meaningful_tool`

**`_format_tool_message` changes:**
- New pattern matching block inserted after the 4 existing known-script checks (validate-dashboard, deploy-dashboard, npm run build, apply-theme) and before the generic fallback
- Subprocess commands now return human-readable labels instead of "Running: python3 -c import json; ..."

**`_is_meaningful_tool` changes:**
- New check for Bash tool calls: if command matches `_SUBPROCESS_CMD_RE`, returns `False` (detail level)
- Subprocess Bash commands are now classified as "detail" instead of "action", hiding them from chat bubbles entirely

## Deviations from Plan

None -- plan executed exactly as written.

## Verification Results

- `_SUBPROCESS_PATTERNS` appears 2 times in session.py (definition + usage)
- `_SUBPROCESS_CMD_RE` appears 2 times in session.py (definition + usage)
- All 24 assertion tests passed covering:
  - 9 subprocess pattern matching tests (all 8 patterns + python variant)
  - 4 known-script preservation tests (validate, deploy, npm, apply-theme)
  - 6 subprocess detail-level demotion tests
  - 3 known-script action-level preservation tests
  - 4 low-level tool demotion tests
  - 1 pattern count verification

## Self-Check: PASSED

- [x] `agent-gateway/src/ui/session.py` -- FOUND
- [x] Commit `0416d5c` -- FOUND
