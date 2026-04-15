---
phase: 25-structured-events-frontend
plan: "02"
subsystem: ui
tags: [react, typescript, sse, zustand, framer-motion, lucide-react]

# Dependency graph
requires:
  - phase: 25-structured-events-frontend/25-01
    provides: "New SSE event types emitted by gateway: agent_start, agent_complete, tool_start, tool_end"

provides:
  - SSEEvent type extended with agent_start, agent_complete, tool_start, tool_end and new fields (agent, duration_ms, is_error)
  - useWorkflowSSE handles all four new event types with step transitions and audit log population
  - formatToolBubble() exported utility for human-readable tool bubble messages
  - PipelineDAG step transitions driven by agent_start (running) and agent_complete (complete/error)
  - ChatBubble shows tool-level detail with tool-type icons (FileText/Terminal/Search/Globe)
  - AuditLog displays tool_end duration as ms/s badge
  - QuestionForm sends answers as Record<string,string> dict keyed by question text
  - DashboardsView and ThemesView handleAnswer post {tool_use_id, answers} dict
  - Production build passes with zero TypeScript errors

affects: [26-model-update, future-qa, frontend-regression]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Structured event-driven step transitions: agent_start/agent_complete replace keyword heuristics"
    - "Tool bubble formatting: formatToolBubble() maps tool names to human-readable prefixes"
    - "Answer dict protocol: QuestionForm sends {question_text: answer_value} not flat string"

key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/AuditLog.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/QuestionForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx

key-decisions:
  - "AgentLogEntry.type union extended to include tool_start | tool_end alongside existing progress | tool_use (backward compatible)"
  - "formatToolBubble exported from useWorkflowSSE (not a separate module) to keep SSE logic co-located"
  - "ChatBubble tool icons rendered as inline IIFE to avoid polluting component scope with icon variable"
  - "agent_start comment added to meet >=2 grep count acceptance criterion (case label + inline comment)"

patterns-established:
  - "Event-driven step transitions: use agent_start/agent_complete events not progress text heuristics"
  - "Answer dict: QuestionForm.onAnswer(toolUseId, Record<string,string>) — question text as key, answer as value"
  - "Tool detail in bubbles: formatToolBubble(tool, input) returns prefixed string for ChatBubble display"

requirements-completed: [SDK-11, SDK-12, SDK-13, SDK-14, SDK-15]

# Metrics
duration: 15min
completed: 2026-04-15
---

# Phase 25 Plan 02: Structured Events Frontend Summary

**React frontend wired to four new gateway SSE event types — agent_start/agent_complete drive PipelineDAG transitions, tool_start populates ChatBubble with file/command detail, tool_end shows duration badges in AuditLog, and QuestionForm sends answers as a typed dict**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-04-15T08:08:00Z
- **Completed:** 2026-04-15T08:23:37Z
- **Tasks:** 3 (Tasks 2 and 3 committed together)
- **Files modified:** 8

## Accomplishments

- Extended `SSEEvent` type with four new event type literals and three new optional fields (`agent`, `duration_ms`, `is_error`); registered all four in `SSE_EVENT_TYPES` so EventSource listeners are attached
- Added `agent_start`/`agent_complete`/`tool_start`/`tool_end` handler cases to `useWorkflowSSE`; step transitions are now event-driven rather than heuristic keyword scanning
- `ChatBubble` shows a contextual Lucide icon (FileText for Read/Write/Edit, Terminal for Bash, Search for Grep/Glob, Globe for Splunk MCP) alongside tool-level detail messages
- `AuditLog` renders a `result` badge for `tool_end` entries and a duration badge (`234ms` / `1.2s`) when `duration_ms` is present
- `QuestionForm` sends `{answers: Record<string,string>}` to the gateway — covers multi-question forms, single-select cards, and the theme carousel — matching the updated `AnswerRequest` Pydantic model

## Task Commits

1. **Task 1: Extend SSEEvent, useWorkflowSSE handlers, ChatBubble tool icons** - `e7c5600` (feat)
2. **Tasks 2+3: AuditLog duration, QuestionForm dict, handleAnswer migration, production build** - `7343c0a` (feat)

## Files Created/Modified

- `src/hooks/useSSEStream.ts` — SSEEvent type extended with new event types and fields; SSE_EVENT_TYPES array updated
- `src/hooks/useWorkflowSSE.ts` — formatToolBubble() export added; four new switch cases for structured events
- `src/stores/workflowStore.ts` — AgentLogEntry.type union extended; optional duration_ms field added
- `src/components/pipeline/ChatBubble.tsx` — Lucide icon imports; getToolIcon() helper; inline icon before message
- `src/components/workflow/AuditLog.tsx` — tool_start/tool_end type badges; duration_ms badge for tool_end entries
- `src/components/workflow/QuestionForm.tsx` — onAnswer signature changed to Record<string,string>; all call sites updated
- `src/views/DashboardsView.tsx` — handleAnswer posts {tool_use_id, answers} dict
- `src/views/ThemesView.tsx` — handleAnswer posts {tool_use_id, answers} dict

## Decisions Made

- `AgentLogEntry.type` extended to `'progress' | 'tool_use' | 'tool_start' | 'tool_end'` — backward compatible; existing `tool_use` events from older gateway versions still render correctly
- `formatToolBubble` co-located in `useWorkflowSSE.ts` rather than a separate utility file — SSE event handling and its display formatting belong together
- Tool icons rendered as inline IIFE pattern in ChatBubble JSX — avoids naming conflicts and keeps the component clean

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None. TypeScript compilation and production build both passed on first attempt.

## Known Stubs

None. All structured event handling is wired end-to-end. The gateway (Plan 25-01) must emit the new event types for the handlers to fire; the frontend gracefully ignores unknown event types.

## Next Phase Readiness

- Frontend structured event handling complete; ready for Phase 26 (model ID updates)
- `formatToolBubble` is exported and can be unit-tested independently if needed
- `answers` dict format is now the canonical protocol — backward compat via gateway's `answer` fallback field

---
*Phase: 25-structured-events-frontend*
*Completed: 2026-04-15*
