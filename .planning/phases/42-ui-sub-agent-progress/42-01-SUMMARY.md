---
phase: 42-ui-sub-agent-progress
plan: 01
subsystem: ui-frontend
tags: [sse, pipeline, chat-bubbles, sub-agent, real-time]
dependency_graph:
  requires: [phase-39-message-routing-expansion]
  provides: [subagent-progress-ui-rendering]
  affects: [useSSEStream, useWorkflowSSE, workflowStore, PipelineDAG, ChatBubble]
tech_stack:
  added: []
  patterns: [variant-driven-component-styling, sse-event-type-extension]
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx
decisions:
  - "Sub-agent bubbles only render when no primary actionText exists, ensuring primary messages always take visual precedence"
  - "subagentText is stored separately from actionText to prevent rapid sub-agent heartbeats from overwriting meaningful primary messages"
  - "Activity icon (lucide-react) used as sub-agent fallback icon to visually distinguish from tool-specific icons"
  - "10s TTL for sub-agent bubbles (vs 30s primary) to auto-dismiss stale heartbeats faster"
metrics:
  duration_seconds: 259
  completed: "2026-04-16T20:05:19Z"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 5
---

# Phase 42 Plan 01: Wire Sub-Agent Progress SSE Events to Chat Bubbles Summary

Frontend consumes subagent_progress SSE events and renders muted italic chat bubbles showing sub-agent activity during previously-silent build periods.

## What Was Done

### Task 1: Wire subagent_progress SSE event through to chat bubbles (6f2034d)

Extended the SSE event pipeline end-to-end across four files:

- **useSSEStream.ts**: Added `subagent_progress` to the `SSEEvent` type union and `SSE_EVENT_TYPES` listener array. Added three new optional fields (`last_tool_name`, `description`, `task_id`) for the subagent payload shape.
- **useWorkflowSSE.ts**: Created `formatSubagentActivity()` helper function that prefers `description` text (truncated to 100 chars) with fallback to human-readable tool labels (e.g., "Read" -> "reading file..."). Added `case 'subagent_progress'` handler that calls `updateStep` with the 5th `subagentText` parameter, preserving primary `actionText`. Appends detail-level agent log entry for audit trail.
- **workflowStore.ts**: Added `subagentText` field to `StepState` interface. Extended `updateStep` with 5th `subagentText` parameter. Clear logic: subagentText clears when step leaves running state; persists when `subagentText` param is `undefined`. Added `subagentText: undefined` to both `startSession` and `reset` step maps.
- **PipelineDAG.tsx**: Added secondary ChatBubble render block that shows sub-agent bubble only when `!step.actionText && step.subagentText && step.status === 'running'`. Passes `variant="subagent"` and `ttl={10000}`. Updated stagger offset calculation to account for sub-agent bubbles.

### Task 2: Add secondary visual style to ChatBubble for sub-agent activity (cce68a8)

Added variant-driven styling to ChatBubble component:

- **ChatBubble.tsx**: Added `variant` prop (`'primary' | 'subagent'`, default `'primary'`). Subagent variant renders with: `var(--color-muted-foreground)` border/name color, 11px agent name, 12px italic message text, 220px max-width (vs 280px), 0.85 opacity. Imported `Activity` icon from lucide-react as subagent fallback icon (size 10) when no tool-specific icon matches. Primary variant renders identically to previous behavior.

## Deviations from Plan

None - plan executed exactly as written.

## Verification Results

1. TypeScript compiles with zero errors (`npx tsc --noEmit` exits 0)
2. All key integrations verified via grep:
   - `subagent_progress` appears in useSSEStream.ts (type union + array) -- 3 matches
   - `subagent_progress` appears in useWorkflowSSE.ts (case handler) -- 2 matches
   - `subagentText` appears in workflowStore.ts (StepState field + updateStep) -- 9 matches
   - `variant` appears in ChatBubble.tsx (prop definition + usage) -- 5 matches
   - `variant.*subagent` appears in PipelineDAG.tsx (passed to ChatBubble) -- 1 match
3. All existing SSE event handlers (progress, tool_use, agent_start, complete, error) verified unchanged

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| 1 | 6f2034d | feat(42-01): wire subagent_progress SSE event through to chat bubbles |
| 2 | cce68a8 | feat(42-01): add secondary visual style to ChatBubble for sub-agent activity |
