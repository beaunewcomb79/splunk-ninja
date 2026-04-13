---
phase: 07
plan: 03
subsystem: ui
tags: [react, framer-motion, sse, pipeline, chat-bubbles, log-panel, question-form]
dependency_graph:
  requires: ["07-02"]
  provides: ["DB-06", "DB-07", "DB-08", "DB-09", "DB-10"]
  affects: ["DashboardsView", "PipelineDAG", "PipelineNode", "QuestionForm"]
tech_stack:
  added: []
  patterns:
    - "ChatBubble: below-node absolute positioning with upward triangle pointer (borderBottom)"
    - "SSE event parsing split into parseBubbleMessage (bubble display) and formatLogLine (log terminal)"
    - "Single-select Q&A: click-to-submit glass-panel button cards instead of Select dropdown"
    - "LogPanel: collapsible wrapper pattern with useState(true) default-expanded"
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/LogPanel.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineNode.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/QuestionForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
decisions:
  - "ChatBubble positioned below node (top: calc(100% + 8px)) with upward triangle pointer (borderBottom) — opposite geometry from InfoBubble which was above with downward pointer"
  - "parseBubbleMessage and formatLogLine are module-level pure functions outside the component — no closure over store state, easy to test"
  - "hasSingleSelectOnly guard hides Submit button only when ALL questions in payload are single-select — mixed payloads still show Submit"
  - "pageState='running' persists after workflow completes — Back button appears on complete/error/idle phase to return to grid"
metrics:
  duration: "~25 minutes"
  completed: "2026-04-13T17:36:00Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 2
  files_modified: 4
---

# Phase 7 Plan 03: Running State & Chat Bubbles Summary

ChatBubble below pipeline nodes, LogPanel collapsible wrapper, QuestionForm glass-panel button cards, and full DashboardsView SSE wiring — Phase 7 feature-complete.

## What Was Built

### Task 1: ChatBubble + PipelineNode slot + PipelineDAG swap

**ChatBubble.tsx** — new component that renders as an animated tooltip below its parent `PipelineNode`. Key differences from `InfoBubble`:
- Positioned below node: `top: calc(100% + 8px)` vs InfoBubble's `bottom: calc(100% + 12px)`
- Triangle pointer faces UP (toward the node above) using `borderBottom` vs InfoBubble's downward `borderTop`
- Props: `agentName` + `message` vs InfoBubble's `actionText` + `startedAt` (no elapsed timer)
- Agent name displayed as 12px semibold header in `var(--color-link-blue)`
- Framer Motion variants: `y: -8` initial (slides down into position from above)

**PipelineNode.tsx** — moved `{children}` slot from before the `<motion.div>` circle to after the `<span>` label. Updated slot comment from "InfoBubble slot — renders above" to "ChatBubble slot — renders below". The children use `position: absolute` so they don't affect the flex layout of sibling nodes.

**PipelineDAG.tsx** — swapped `InfoBubble` import for `ChatBubble`, updated props from `actionText`/`startedAt` to `agentName`/`message`. InfoBubble.tsx file untouched (may be used elsewhere).

### Task 2: LogPanel + QuestionForm upgrade + DashboardsView running state

**LogPanel.tsx** — collapsible `glass-panel` wrapper around existing `LogTerminal`. Default expanded. Toggle button with `ChevronUp`/`ChevronDown` and "Collapse"/"Expand" label. Section heading "Agent Log" at 18px semibold. Passes `dimmed` prop through to `LogTerminal` for paused-state visual feedback.

**QuestionForm.tsx** — replaced single-select `<Select>` dropdown with glass-panel button cards per DB-10. Each option is a `<button type="button">` with `glass-panel rounded-md p-[8px]` styling and `hover:border-[var(--color-link-blue)]`. Clicking immediately calls `onAnswer` — no intermediate state. Removed unused `Select`/`SelectContent`/`SelectItem`/`SelectTrigger`/`SelectValue` imports and `singleSelects` state. Submit button conditionally hidden via `hasSingleSelectOnly` guard.

**DashboardsView.tsx** — replaced the "Running state placeholder" div with the full running state. Absorbed all SSE/answer/abort logic from `WorkflowRunner` into the view. Key additions:
- `parseBubbleMessage()` — extracts display text for chat bubbles from `progress`/`tool_use` events
- `formatLogLine()` — formats events as `[HH:MM:SS] [AgentName] message` for the log terminal
- `handleSSEEvent` callback wired via `useSSEStream`
- `handleAnswer` — POSTs to `/ui/answer/:sessionId`, clears question on success
- `handleAbort` — POSTs to `/ui/cancel/:sessionId`, saves cancelled run history
- Running state renders: back button (on complete/error/idle), PipelineDAG, QuestionForm (when currentQuestion), LogPanel, AbortButton (when running/paused), OutputCard (on complete with files), error display

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — all components render live data from workflowStore and SSE stream.

## Threat Surface Scan

All threats in the plan's threat register (T-07-06 through T-07-10) were addressed:
- SSE message content rendered via React JSX text nodes (auto-escaped, no dangerouslySetInnerHTML)
- `parseBubbleMessage` uses only `.replace()` and `.slice()` — no eval or DOM manipulation
- Answer submitted as JSON string body, not shell-executed
- Log line accumulation bounded by existing 5000-line cap in workflowStore

No new threat surface beyond what was planned.

## Self-Check: PASSED

- `/opt/projects/splunk-ninja/.claude/worktrees/agent-ad4d5a0d/apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx` — FOUND
- `/opt/projects/splunk-ninja/.claude/worktrees/agent-ad4d5a0d/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/LogPanel.tsx` — FOUND
- Task 1 commit `e01f8c3` — FOUND
- Task 2 commit `16999da` — FOUND
- `npx tsc --noEmit` — exits 0 (no output)
