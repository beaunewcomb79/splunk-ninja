---
phase: 02-workflow-runner
plan: "04"
subsystem: ui-workflow-components
tags: [react, typescript, zustand, tailwind, shadcn, workflow-runner]
dependency_graph:
  requires: [02-02, 02-03]
  provides: [workflow-ui-components]
  affects: [02-06-workflow-runner-page]
tech_stack:
  added: []
  patterns:
    - Zustand selector pattern (useWorkflowStore with per-field selectors)
    - Tailwind explicit hex utility classes (no CSS variable shorthand)
    - animate-health-pulse reuse across status indicators
    - useRef + scroll position detection for auto-scroll behavior
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/CommandPalette.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/CommandItem.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/ArgumentInput.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/StepList.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/StepItem.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/LogTerminal.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
decisions:
  - "LogTerminal implements scroll-position-aware auto-scroll using useRef directly on the scroll container div rather than shadcn ScrollArea (ScrollArea abstracts the DOM ref away, making programmatic scroll control unreliable)"
  - "CommandItem uses button element (not div + onClick) for native keyboard accessibility (Enter/Space activation without JS handler duplication)"
metrics:
  duration: "~15 minutes"
  completed: "2026-04-13"
  tasks_completed: 2
  files_created: 6
  files_modified: 1
---

# Phase 02 Plan 04: Workflow UI Components Summary

Six workflow UI components built and TypeScript-clean: command selection and run monitoring surface for the Workflow Runner page with all UI-SPEC color, spacing, typography, and accessibility contracts applied.

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 | CommandPalette, CommandItem, ArgumentInput | 5aab247 | 3 created + workflowStore.ts modified |
| 2 | StepList, StepItem, LogTerminal | d0953d9 | 3 created |

## What Was Built

### Task 1: Command Selection UI

**CommandItem.tsx** — Keyboard-accessible `<button>` row displaying namespace prefix (muted), slug (bold primary), and description. Four interaction states: default (`bg-[#1E2428]`), hover (`bg-[#272E34]`), selected (3px left border `#62929E`), disabled (opacity-50). Focus ring `2px solid #62929E`.

**CommandPalette.tsx** — Scrollable container using shadcn `ScrollArea`. Reads `commands`, `selectedCommand`, and `phase` from `useWorkflowStore`. Groups commands by namespace for future extensibility. Empty state: "No commands available. Check that the gateway is connected." Commands are disabled when `phase === 'running' || phase === 'paused'`.

**ArgumentInput.tsx** — Mono text input (`font-mono text-[13px]`) bound to `workflowStore.argumentInput`. "Run Workflow" primary CTA (`bg-[#62929E] text-[#141A1E]`) with `Loader2` spinner in running state. Disabled when argument is empty or phase is not `argument-input`. Enter key submits.

### Task 2: Workflow Monitoring UI

**StepItem.tsx** — Pipeline step row with 8px status dot (idle/running/complete/error colors), step name (muted when idle), right-aligned status badge with semantic background tints per UI-SPEC table. Running steps use `animate-health-pulse` reusing existing Phase 1 keyframe. Inline error display for `step.error` (WF-11).

**StepList.tsx** — `role="list"` container mapping over `workflowStore.steps`, renders "Pipeline Steps" heading and delegates each step to `<StepItem>`.

**LogTerminal.tsx** — `role="log" aria-live="polite"` pane with `h-[200px] bg-[#141A1E]`. Auto-scroll via `useRef` + `scrollTop` manipulation; detects user scroll-up via 10px threshold; shows "Jump to latest" pill (`ArrowDown` icon) when scrolled up. Dimmed state `opacity-40 pointer-events-none` for Q&A overlay. Lines prefixed with `[tool]` rendered in `text-[#8A9BA8]`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical Functionality] Capped logLines at 5000 entries in workflowStore**
- **Found during:** Task 2 (threat model review before implementation)
- **Issue:** Threat T-02-13 identified unbounded `logLines` array as a DoS/memory risk; `appendLogLine` had no cap
- **Fix:** Modified `appendLogLine` in `workflowStore.ts` to trim the array to the last 5000 entries when it exceeds that length
- **Files modified:** `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts`
- **Commit:** 5aab247

**2. [Rule 1 - Design Decision] LogTerminal uses direct div ref instead of shadcn ScrollArea**
- **Found during:** Task 2 implementation
- **Issue:** `ScrollArea` wraps the DOM in a Radix viewport element, making `ref.current.scrollTop = ref.current.scrollHeight` unreliable without traversing internal DOM
- **Fix:** Used a plain `<div>` with `overflow-y-auto h-full` and `useRef<HTMLDivElement>` directly, enabling reliable programmatic scroll control. `ScrollArea` still used in `CommandPalette` where programmatic scroll control is not needed.
- **Files modified:** `LogTerminal.tsx` only (plan already allowed flexibility in scroll implementation)

## Known Stubs

None — all components are fully wired to `useWorkflowStore` selectors. No placeholder data or hardcoded empty values.

## Self-Check: PASSED

All 6 created files verified present:
- `CommandPalette.tsx` — FOUND
- `CommandItem.tsx` — FOUND
- `ArgumentInput.tsx` — FOUND
- `StepList.tsx` — FOUND
- `StepItem.tsx` — FOUND
- `LogTerminal.tsx` — FOUND

Commits verified:
- `5aab247` — FOUND (feat(02-04): add CommandPalette, CommandItem, ArgumentInput components)
- `d0953d9` — FOUND (feat(02-04): add StepList, StepItem, LogTerminal monitoring components)

TypeScript: `npx tsc --noEmit` — PASSED (no errors)
CSP compliance: no `style={{` in any workflow component — PASSED
