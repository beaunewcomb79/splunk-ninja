# Phase 7: Dashboards Page Restructure - Context

**Gathered:** 2026-04-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Restructure the Pipeline page into a Dashboards page with a command grid, animated fly-out transitions to contextual forms, enhanced pipeline DAG with chat bubbles showing parsed agent messages, clickable proposed-answer buttons for agent questions, and a formatted log terminal. Remove the Recent Runs sidebar entirely.

</domain>

<decisions>
## Implementation Decisions

### Command Grid & Fly-Out Pattern
- CSS Grid with auto-fill, ~200px min per card — adapts to screen width naturally
- Buttons scale down & fade out simultaneously while form fades in + slides up from below — smooth Framer Motion AnimatePresence transition
- Parse command names at render time: split on `:` and take last segment (e.g., "create", "deploy", "optimize") to strip `dash:studio:` prefix
- Free-text argument input (per D-15 decision from PROJECT.md) with optional contextual dropdowns for app names, index names, and theme names when detectable from gateway context

### Agent Communication & Chat Bubbles
- Chat bubbles float BELOW the active pipeline node icon, anchored with a CSS triangle pointer — Framer Motion entry animation (fade + slide down)
- Parse SSE JSON: extract `type`, `content`, `tool_name` fields; format as readable text with agent name header and monospace for code/paths
- 1 most recent bubble visible per node (stacks replace, not accumulate) — full message history goes to the log terminal below
- Agent questions rendered as glass-panel buttons with label + description — clicking sends the answer via the existing SSE answer mechanism (per DB-10)

### Page Structure & Navigation
- React state machine: `'grid' | 'form' | 'running'` — AnimatePresence wraps each state for exit/enter animations
- Formatted log terminal below the pipeline DAG in a collapsible panel — auto-scrolls, shows parsed messages with timestamps and agent names
- Remove Recent Runs pane entirely — no relocation; the Logs page and Activity Dashboard already cover run history
- Pipeline DAG centered on the page above the log, same position as v1.0 but with chat bubbles layered below node icons

### Claude's Discretion
- Exact grid card styling (icon size, label placement, description text)
- Log terminal message formatting details (timestamp format, color per message type)
- Form field sizing and layout within the command form view
- Animation timing curves and durations for fly-out transitions

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `PipelineView.tsx` — current Pipeline page (rename to DashboardsView)
- `PipelineDAG.tsx`, `PipelineNode.tsx`, `NodeConnector.tsx`, `InfoBubble.tsx` — pipeline visualization components
- `CommandPalette.tsx`, `CommandItem.tsx` — existing command discovery and display
- `WorkflowRunner.tsx` — workflow execution controller
- `ArgumentInput.tsx` — text input for command arguments
- `StepList.tsx`, `StepItem.tsx` — step status display
- `LogTerminal.tsx` — log output panel
- `QuestionForm.tsx` — agent question handling with options
- `RunHistory.tsx`, `RunHistoryItem.tsx` — to be removed
- `useSSEStream.ts` — SSE event handling hook
- `workflowStore.ts` — Zustand store for workflow state
- Framer Motion already installed for animations
- Glass design system (Phase 6) — glass-panel, glass-input, bg-app-gradient utilities

### Established Patterns
- SSE streaming via EventSource with typed event listeners
- Zustand stores for state management
- Framer Motion AnimatePresence for enter/exit animations
- shadcn/ui components with glass design system tokens
- Gateway `/ui/commands` endpoint for command discovery
- Gateway `/ui/themes` endpoint for theme listing

### Integration Points
- Sidebar.tsx — rename "Pipeline" label and route to "Dashboards"
- App.tsx — update route from `/pipeline` to `/dashboards`
- Gateway API — `/ui/commands`, `/ui/agents`, `/ui/themes`, `/ui/stream/{session_id}`

</code_context>

<specifics>
## Specific Ideas

- Chat bubbles appear BELOW pipeline node icons (user-specified direction, not above)
- Recent Runs removed entirely — Logs page and Activity Dashboard already cover this
- Free-text argument input per D-15 decision — no full structured forms
- Contextual dropdowns auto-populated from gateway endpoints (app names, themes, indexes)

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>
