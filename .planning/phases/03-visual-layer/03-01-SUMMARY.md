---
phase: 03-visual-layer
plan: 01
subsystem: ui
tags: [framer-motion, zustand, react-hooks, fastapi, typescript]

# Dependency graph
requires:
  - phase: 02-workflow-runner
    provides: workflowStore base, WorkflowRunner SSE handler, ui/router.py gateway

provides:
  - framer-motion v12 installed for pipeline DAG animations
  - StepState extended with actionText and runningStartedAt fields
  - ThemeData interface and themeList/setThemeList state in workflowStore
  - updateStep accepts optional actionText parameter; sets runningStartedAt on status transitions
  - WorkflowRunner passes SSE event.message as actionText to updateStep
  - useElapsedTimer hook — counts elapsed seconds from start timestamp
  - useThemeList hook — fetches /ui/themes from gateway, caches in workflowStore
  - GET /ui/themes gateway endpoint — reads themes/ directory, returns parsed JSON array
  - node-pulse and spin-ring CSS keyframe animations in index.css

affects:
  - 03-02 (PipelineDAG — uses actionText, runningStartedAt, useElapsedTimer, framer-motion)
  - 03-03 (ThemeCarousel — uses useThemeList, themeList, ThemeData interface)

# Tech tracking
tech-stack:
  added:
    - framer-motion 12.38.0 (animation library for pipeline DAG nodes)
  patterns:
    - "Hook-based data fetching with store caching: useThemeList fetches once then caches in zustand"
    - "SSE message threading: progress events propagate message to step actionText for InfoBubble display"
    - "Timestamp-driven elapsed timers: runningStartedAt set at status transition, cleared on non-running"

key-files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useElapsedTimer.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useThemeList.ts
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx
    - apps_source/Splunk_Ninja/ui-src/src/index.css
    - apps_source/Splunk_Ninja/ui-src/package.json
    - agent-gateway/src/ui/router.py

key-decisions:
  - "Use framer-motion main export (not framer-motion/react subpath) — v12 removed the /react subpath export"
  - "runningStartedAt set only on first running transition (s.status !== 'running') to avoid timestamp reset on repeated progress events"
  - "useThemeList skips fetch if themeList.length > 0 — single-fetch caching pattern prevents redundant API calls"
  - "Gateway list_themes uses session_manager._project_root to locate themes/ directory — app.state.project_root is not set directly"

patterns-established:
  - "actionText threading: SSE progress message → updateStep(step, running, undefined, message) → StepState.actionText → InfoBubble display"
  - "Elapsed timer pattern: runningStartedAt in store + useElapsedTimer hook = decoupled timer with no component-level state"

requirements-completed: [PV-04, PV-05, PV-06, TH-01]

# Metrics
duration: 18min
completed: 2026-04-13
---

# Phase 03 Plan 01: Visual Layer Foundation Summary

**framer-motion v12 installed, workflowStore extended with actionText/runningStartedAt/ThemeData, /ui/themes gateway endpoint, and useElapsedTimer/useThemeList hooks — all foundation pieces for the Pipeline DAG and Theme Carousel**

## Performance

- **Duration:** ~18 min
- **Started:** 2026-04-13T05:55:00Z
- **Completed:** 2026-04-13T06:13:00Z
- **Tasks:** 2
- **Files modified:** 7 (4 modified, 2 created, 1 updated with new dep)

## Accomplishments

- Installed framer-motion v12 and confirmed main export works for React animations
- Extended workflowStore StepState with `actionText` and `runningStartedAt` for InfoBubble + elapsed timer support; added ThemeData interface and themeList/setThemeList
- Created useElapsedTimer and useThemeList hooks; added authenticated `/ui/themes` GET endpoint to the FastAPI gateway

## Task Commits

1. **Task 1: Install framer-motion, extend workflowStore, add CSS keyframes** - `acbfcc8` (feat)
2. **Task 2: Create useElapsedTimer and useThemeList hooks, add /ui/themes gateway endpoint** - `8ff7b81` (feat)

## Files Created/Modified

- `apps_source/Splunk_Ninja/ui-src/package.json` - Added framer-motion ^12.38.0 dependency
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` - ThemeData interface, StepState extended, updateStep signature updated, themeList/setThemeList added
- `apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx` - Progress SSE handler passes event.message as actionText
- `apps_source/Splunk_Ninja/ui-src/src/index.css` - node-pulse and spin-ring keyframe animations appended
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useElapsedTimer.ts` - Created: setInterval-based elapsed seconds counter
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useThemeList.ts` - Created: fetches /ui/themes once, caches in workflowStore
- `agent-gateway/src/ui/router.py` - Added GET /ui/themes endpoint authenticated via _verify_ui_token

## Decisions Made

- Used `framer-motion` main import rather than `framer-motion/react` — the v12 package removed the `/react` subpath export; `motion` is available from the main entry point. Plan referenced a non-existent export path.
- `runningStartedAt` is set only when transitioning into `running` from a non-running state (`s.status !== 'running'`) — prevents timestamp reset from repeated progress events for the same step.
- `useThemeList` uses a single-fetch caching pattern (`themeList.length > 0` guard) — no refetch mechanism needed for v1 since themes don't change at runtime.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Used `framer-motion` main import instead of non-existent `framer-motion/react` subpath**
- **Found during:** Task 1 (Install framer-motion)
- **Issue:** Plan specified `import { motion } from 'framer-motion/react'` but framer-motion v12 exports map shows no `/react` subpath — only `.`, `./client`, `./dom`, `./mini`, etc. The `/react` path existed in older v11 docs but was removed in v12.
- **Fix:** The main `framer-motion` export provides `motion` directly. Future plan-02 components should use `import { motion } from 'framer-motion'`.
- **Files modified:** No file change needed — this affects import paths in future components, not this plan's files
- **Verification:** `node -e "require('framer-motion')"` returns motion as a function; TypeScript compiles cleanly
- **Committed in:** acbfcc8 (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (1 bug — incorrect subpath export reference in plan)
**Impact on plan:** Minimal — affects import path guidance for downstream plans only. All deliverables for this plan are unaffected.

## Issues Encountered

None beyond the framer-motion subpath deviation documented above.

## Known Stubs

None — this plan delivers data layer infrastructure with no UI rendering stubs.

## Next Phase Readiness

- Plan 02 (Pipeline DAG) can now import `framer-motion`, read `actionText`/`runningStartedAt` from steps, and use `useElapsedTimer` for InfoBubble display
- Plan 03 (Theme Carousel) can use `useThemeList` to load theme data and `ThemeData` type for type-safe rendering
- TypeScript compiles cleanly with all new types

## Self-Check: PASSED

- FOUND: apps_source/Splunk_Ninja/ui-src/src/hooks/useElapsedTimer.ts
- FOUND: apps_source/Splunk_Ninja/ui-src/src/hooks/useThemeList.ts
- FOUND: .planning/phases/03-visual-layer/03-01-SUMMARY.md
- FOUND: commit acbfcc8 (Task 1)
- FOUND: commit 8ff7b81 (Task 2)

---
*Phase: 03-visual-layer*
*Completed: 2026-04-13*
