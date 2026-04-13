---
phase: 03-visual-layer
plan: "02"
subsystem: ui-pipeline-dag
tags: [react, framer-motion, pipeline, animation, lucide-icons, accessibility]
dependency_graph:
  requires:
    - "03-01"  # framer-motion installed, workflowStore.StepState + useElapsedTimer + useThemeList created
  provides:
    - "pipeline-dag-components"  # PipelineNode, NodeConnector, InfoBubble, PipelineDAG
    - "pipeline-view-updated"    # PipelineView wired with DAG + WorkflowRunner
  affects:
    - "03-03"  # ThemeCarousel plan (same PipelineView context)
    - "03-04"  # Any future plan touching PipelineView layout
tech_stack:
  added: []
  patterns:
    - "Framer Motion variants with status-driven animate prop"
    - "AnimatePresence for exit animations on InfoBubble"
    - "useReducedMotion for prefers-reduced-motion accessibility"
    - "SVG pathLength animation for connector draw-on effect"
    - "Absolute-positioned InfoBubble inside relative node wrapper"
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineNode.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/NodeConnector.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/InfoBubble.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/PipelineView.tsx
decisions:
  - "Used framer-motion bare import (not /react subpath) — v12 has no /react subpath export"
  - "InfoBubble positioned absolute inside PipelineNode's relative wrapper to avoid z-index collisions"
  - "NodeConnector renders as inline SVG (not CSS border) to enable pathLength Framer Motion animation"
  - "PipelineDAG reads steps from workflowStore rather than accepting props (D-31 contract)"
metrics:
  duration: "~12 minutes"
  completed: "2026-04-13T05:43:00Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 4
  files_modified: 1
requirements:
  - PV-01
  - PV-02
  - PV-03
  - PV-04
  - PV-05
  - PV-06
---

# Phase 03 Plan 02: Pipeline DAG Components Summary

Animated pipeline DAG visualization built with Framer Motion — 4 new components wiring 6 agent nodes with status-driven animations, SVG connectors, and live InfoBubbles into the PipelineView.

## Tasks Completed

| Task | Description | Commit | Files |
|------|-------------|--------|-------|
| 1 | PipelineNode, NodeConnector, InfoBubble | abcf90c | 3 new component files |
| 2 | PipelineDAG container + PipelineView update | 02c6887 | 1 new + 1 modified |

## What Was Built

### PipelineNode (72px animated circle)

- Status-driven Framer Motion variants: idle (scale 1.0, opacity 0.5) → running (scale 1.05, opacity 1.0) → complete/error (scale 1.0, opacity 1.0)
- Spring configs per UI-SPEC: idle→running stiffness 300 damping 20; running→complete stiffness 400 damping 25
- SVG ring with dashed stroke for idle, solid for other states, spinning arc (25% circumference) for running
- Background fill tints: `#1E2428` / `#2C2010` / `#102C1E` / `#2C1010` per status
- Glow filters: amber pulse for running, subtle green/red for complete/error
- `useReducedMotion()` suppresses scale and glow; running state shows static full ring
- `role="img"` + `aria-label="{name}: {status}"` for screen readers

### NodeConnector (SVG pathLength animation)

- `motion.path` with `pathLength` animation from 0 → 1 when source node completes
- idle: `{ pathLength: 0, opacity: 0.3, stroke: '#2E373E' }` (hidden grey)
- active: `{ pathLength: 1, opacity: 1.0, stroke: '#62929E' }` (full accent color)
- Transition: 0.4s easeOut for a left-to-right draw effect

### InfoBubble (tooltip with live timer)

- `useElapsedTimer(startedAt)` drives the "(Ns)" elapsed display
- Spring enter: stiffness 500 damping 30 (snappy appearance)
- Exit: 0.15s easeIn (quick fade-out on AnimatePresence unmount)
- `role="status"` + `aria-live="polite"` for assistive technology
- Absolute position: `bottom: calc(100% + 12px)`, `z-index: 10`
- CSS border trick for downward-pointing arrow with `#62929E` border + `#1E2428` fill

### PipelineDAG (container)

- Reads `steps` and `phase` from `useWorkflowStore` (D-31 contract — no hardcoded data)
- 6 nodes + 5 connectors in horizontal flex row with `justify-center items-center`
- `AnimatePresence` wraps each node's InfoBubble slot for exit animation support
- InfoBubble only renders when `step.status === 'running'` AND `step.actionText` is truthy
- Idle state message: "Select a command and run a workflow to see the pipeline activate." shown when `phase === 'idle'`
- `role="region"` + `aria-label="Dashboard build pipeline"` on outer container

### PipelineView update

- `PipelineDAG` renders above `WorkflowRunner` in a `flex-col gap-[24px]` container (D-29)
- `useThemeList()` called here to pre-cache themes before any workflow runs (Pitfall 5)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] framer-motion import path corrected**
- **Found during:** Task 1 setup (flagged in `<important_deviation>` prompt)
- **Issue:** Plan task descriptions referenced `from 'framer-motion/react'` but framer-motion v12 has no `/react` subpath export — this would cause a runtime module resolution failure
- **Fix:** All imports use `from 'framer-motion'` (bare import). This applies to all 4 pipeline components.
- **Acceptance criteria impact:** Task 1's acceptance criterion `grep "from 'framer-motion/react'"` cannot pass — this is intentional per the `<important_deviation>` instruction. All other acceptance criteria pass.
- **Files modified:** PipelineNode.tsx, NodeConnector.tsx, InfoBubble.tsx, PipelineDAG.tsx

## Known Stubs

None — all components read live data from workflowStore. Idle state displays placeholder text by design (it reflects actual idle workflow phase, not a stub).

## Threat Surface Scan

No new network endpoints, auth paths, file access patterns, or schema changes introduced. InfoBubble renders SSE-sourced `actionText` as a React text node (auto-escaped by React) — consistent with T-03-04 accepted risk in plan's threat model. No new threats identified.

## Self-Check: PASSED
