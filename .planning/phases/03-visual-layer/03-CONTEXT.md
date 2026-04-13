# Phase 3: Visual Layer - Context

**Gathered:** 2026-04-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Animated pipeline DAG visualization with per-agent status animations (idle/running/complete/error), info bubbles showing current action during execution, and a 3D theme carousel with mini dashboard previews that integrates with the Theme Builder's Q&A flow. Extends the Phase 2 WorkflowRunner and ThemesView placeholder.

</domain>

<decisions>
## Implementation Decisions

### Pipeline Animation Design
- **D-21:** Abstract status animations per pipeline node — pulsing glow, spinning icon, progress ring for "running" state. Fits dark dev-tool aesthetic without heavy illustration.
- **D-22:** Horizontal DAG layout — left-to-right flow matching pipeline order (Builder→Optimizer→Viz Tuner→Theme Builder→Validator→Deploy). Fits wide content area.
- **D-23:** Info bubbles show current action text + elapsed time during running state — e.g., "Running SPL query... (12s)". Derived from SSE `progress` events.
- **D-24:** Framer Motion for all animations — layout transitions, status state changes (idle→running→complete→error), info bubble enter/exit. Matches PV-06 requirement.

### 3D Theme Carousel
- **D-25:** CSS perspective transforms for 3D effect — `rotateY` + `translateZ` card rotation with depth. Pure CSS, no WebGL. Runs everywhere.
- **D-26:** Theme cards show mini dashboard previews — mock KPI single value, line chart, and table panels rendered with the theme's actual colors from `themes/*.json`. Shows how dashboards will look.
- **D-27:** Carousel replaces QuestionForm dropdown when Theme Builder agent asks "choose a theme" — selected theme submitted as the answer via existing Q&A flow (POST /ui/answer).
- **D-28:** Drag/swipe + arrow key interaction — natural touch/mouse drag to spin carousel, left/right arrows for keyboard navigation, click card to select.

### View Integration
- **D-29:** Pipeline DAG lives in top section of PipelineView — above existing WorkflowRunner components. Always visible; log terminal and details below.
- **D-30:** Theme carousel lives in ThemesView (replaces placeholder) as primary content. Also appears inline in PipelineView when Theme Builder Q&A triggers.
- **D-31:** Pipeline DAG reads from existing `workflowStore` — same `steps` array that StepList uses, rendered as visual nodes. No new state needed.
- **D-32:** Idle state shows all 6 pipeline nodes greyed out with agent names — visual preview of the pipeline before any workflow starts.

### Claude's Discretion
- Node shape and size (circles, rounded rects, hexagons)
- Exact Framer Motion spring/tween configs
- Info bubble positioning (above, below, or beside node)
- Theme card dimensions and spacing in carousel
- How many cards are visible at once in the carousel
- Mini dashboard preview layout within each card
- CSS perspective distance and rotation angles

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — PV-01 through PV-06 (pipeline viewer), TH-01 through TH-04 (theme browser)

### Project context
- `.planning/PROJECT.md` — Visual Layer requirements still active
- `.planning/ROADMAP.md` §Phase 3 — Success criteria (4 items)

### Phase 2 foundation (extend these)
- `apps_source/Splunk_Ninja/ui-src/src/views/PipelineView.tsx` — Currently renders WorkflowRunner; add pipeline DAG above
- `apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx` — Placeholder to replace with theme carousel
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — Steps array, SSE event dispatching, workflow state
- `apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx` — Orchestrator to integrate with DAG
- `apps_source/Splunk_Ninja/ui-src/src/components/workflow/StepList.tsx` — Reference for step status rendering
- `apps_source/Splunk_Ninja/ui-src/src/components/workflow/QuestionForm.tsx` — Replace with carousel for theme questions

### Theme data
- `themes/*.json` — Theme JSON files with series colors, status colors, backgrounds, text colors

### Design system
- `.planning/phases/02-workflow-runner/02-UI-SPEC.md` — Color palette, typography, spacing scale (inherit for Phase 3)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `workflowStore.ts`: Steps array with idle/running/complete/error states — directly drives DAG node colors
- `useSSEStream.ts`: SSE hook — progress events carry step name and action text for info bubbles
- `StepItem.tsx`: Step status badge colors — reuse the same semantic color map for DAG nodes
- `QuestionForm.tsx`: Q&A integration point — carousel replaces it for theme-type questions
- `themes/*.json`: 8+ theme files with structured JSON (series_colors, status, backgrounds, text)

### Established Patterns
- Zustand for global state (no new stores needed — extend workflowStore if needed)
- Tailwind CSS v4 for styling (dark theme, utility classes)
- ShadCN UI for component primitives
- Phase 1/2 color palette: #141A1E dominant, #1E2428 secondary, #62929E accent

### Integration Points
- `PipelineView.tsx` — add DAG component above WorkflowRunner
- `ThemesView.tsx` — replace placeholder with carousel
- `workflowStore.ts` — add theme list state if needed for carousel
- `App.tsx` routes — /themes route already exists

</code_context>

<specifics>
## Specific Ideas

- Mini dashboard previews on theme cards should look like actual Dashboard Studio output — KPI number, sparkline, column chart pattern, table rows — all colored with the theme's palette
- Pipeline DAG should feel "alive" during a run — not just status dots but visible energy/motion
- When Theme Builder asks a question, the carousel should smoothly appear where the QuestionForm would be

</specifics>

<deferred>
## Deferred Ideas

- User feedback from Phase 2: Drop `dash:studio:` prefix from command names, animated expand/collapse on command selection, show in-progress run status — these are Phase 2 refinements, not Phase 3 scope

</deferred>
