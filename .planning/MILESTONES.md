# Milestones

## v3.4 Dashboard Lifecycle & Polish Completion (Shipped: 2026-04-23)

**Phases completed:** 12 phases, 21 plans, 43 tasks

**Key accomplishments:**

- RED phase:
- TL;DR:
- RED phase:
- 1. [Rule 3 - Blocking] Fixed test_message_routing.py mock_hec_writer fixture
- Every completed build (including partial error-path builds) now auto-deploys to Splunk with correct permissions, reloads the views registry, and refreshes the frontend builds list within 2 seconds — no gateway restart, no page reload.
- bumpBuildListVersion action exposed on workflowStore + useWorkflowSSE handles deploy_complete SSE events and bumps on error-with-outputs, closing the SYNC-02 reactive-refetch loop including Pitfall 7.
- Wave 1 source changes are now observable in production: bundle.js rebuilt and invalidated, gateway restarted on new PID, live end-to-end test proves per-build permission self-heal + views reload + three-source builds list merge all work. All three SYNC requirements PASS.
- Location:
- Location:
- Location:
- Before (L9):
- Location:
- None — plan executed exactly as written.
- Gateway cold-boot no longer force-pushes filesystem XML views to Splunk; `_auto_deploy_to_splunk` in `session.py` is the sole XML write path, and the lookup-CSV startup deploy is preserved to keep dropdown population searches working.
- Authenticated `POST /ui/projects` endpoint scaffolding `projects/<name>/{dashboards,themes,lookups,plans}/` with regex-gated name validation, `Path.resolve().is_relative_to()` ancestry check, and 409 on existing workspaces — plus 14-test pytest suite covering the full ROADMAP SC 4 adversarial enumeration and defense-in-depth bypass.
- Sortable Cost column between Date and Project with null-last 3-way comparator, backed by a shared `formatCost` helper in `src/lib/format.ts` consumed by both the new table cell and the existing BuildDetailPopup.
- One-liner:
- One-liner:
- One-liner:

---

## v3.0 Comprehensive Agent Telemetry (Shipped: 2026-04-17)

**Phases completed:** 5 phases, 6 plans, 9 tasks

**Key accomplishments:**

- RED phase:
- TL;DR:
- RED phase:
- 1. [Rule 3 - Blocking] Fixed test_message_routing.py mock_hec_writer fixture

---

## v2.3 Projects, Sync, Live Preview & Polish (Shipped: 2026-04-16)

**Phases completed:** 4 phases, 10 plans, 20 tasks

**Key accomplishments:**

- 1. [Rule 1 - Bug] Stale docstring references in router.py
- DashboardsView.tsx:
- Updated 22 files across agent commands, agent instructions, CLAUDE.md, .gitignore, and scripts, then renamed apps/ to projects/ via git mv
- 1. [Rule 3 - Blocking] Added httpx import to session.py
- Commit:
- Commit:
- Pure state machine with 5 construction phases (SKELETON through COMPLETE) plus GPU-composited CSS shimmer animation
- 5-panel skeleton dashboard preview with CSS-only phase transitions, wired into DashboardsView blurred background layer
- Commit:
- Commit:

---

## v2.2 Dashboard Builds & Lifecycle (Shipped: 2026-04-16)

**Phases completed:** 25 phases, 44 plans, 39 tasks

**Key accomplishments:**

- One-liner:
- AppShell.tsx
- Commit:
- One-liner:
- Sidebar.tsx
- Glass card command grid with animated fly-out to contextual form: three new React components (CommandCard, CommandGrid, CommandForm) wired into DashboardsView's state machine with full grid-to-form-to-running flow and gateway /ui/run integration
- ChatBubble.tsx
- One-liner:
- One-liner:
- One-liner:
- One-liner:
- Absolute-layout Modern Slate re-theme of the Splunk Ninja activity dashboard — three-tier neumorphic depth with teal accent KPI row, transparent chart surfaces, and rangeValue error rate coloring
- One-liner:
- workflowStore.ts additions:
- One-liner:
- Gateway /ui/context extended with dashboards glob, workflowStore wired end-to-end, and DashboardFilePicker grouped-dropdown component built ready for 6 smart forms
- All 8 per-command smart form components built with command-specific fields, glass styling, and SmartFormProps contract — ready for dispatch table wiring in Plan 03
- Static dispatch table in forms/index.ts wires all 8 dash:studio smart forms into DashboardsView, replacing the generic ARGUMENTS textarea with command-specific interfaces.
- One-liner:
- One-liner:
- KV Store schema fixed (splunk_user added to fields_list) and gateway URL auto-detected from window.location.hostname, so settings survive page reloads and the URL field is never blank
- One-liner:
- One-liner:
- AppCombobox
- One-liner:
- One-liner:
- One-liner:
- One-liner:
- One-liner:
- `agent-gateway/pyproject.toml`
- `agent-gateway/src/ui/session.py`
- ClaudeSDKClient lifecycle (SDK-06):
- React frontend wired to four new gateway SSE event types — agent_start/agent_complete drive PipelineDAG transitions, tool_start populates ChatBubble with file/command detail, tool_end shows duration badges in AuditLog, and QuestionForm sends answers as a typed dict
- One-liner:
- "View in Splunk" link added to OutputCard using parseDashboardPath(), plus auto-save of BuildRecord to gateway /ui/builds on SSE complete event
- BuildsSection component with gateway fetch, filter bar (project/theme/date), and sortable table showing dashboard build history on the Dashboards page
- 1. [Rule 1 - Bug] Fixed duplicate identifier TS error in useWorkflowSSE

---

## v2.0 Agent SDK Migration (Shipped: 2026-04-15)

**Phases completed:** 16 phases, 26 plans, 25 tasks

**Key accomplishments:**

- One-liner:
- workflowStore.ts additions:
- One-liner:
- Gateway /ui/context extended with dashboards glob, workflowStore wired end-to-end, and DashboardFilePicker grouped-dropdown component built ready for 6 smart forms
- All 8 per-command smart form components built with command-specific fields, glass styling, and SmartFormProps contract — ready for dispatch table wiring in Plan 03
- Static dispatch table in forms/index.ts wires all 8 dash:studio smart forms into DashboardsView, replacing the generic ARGUMENTS textarea with command-specific interfaces.
- One-liner:
- One-liner:
- KV Store schema fixed (splunk_user added to fields_list) and gateway URL auto-detected from window.location.hostname, so settings survive page reloads and the URL field is never blank
- One-liner:
- One-liner:
- AppCombobox
- One-liner:
- One-liner:
- One-liner:
- One-liner:
- One-liner:
- `agent-gateway/pyproject.toml`
- `agent-gateway/src/ui/session.py`
- ClaudeSDKClient lifecycle (SDK-06):
- React frontend wired to four new gateway SSE event types — agent_start/agent_complete drive PipelineDAG transitions, tool_start populates ChatBubble with file/command detail, tool_end shows duration badges in AuditLog, and QuestionForm sends answers as a typed dict

---

## v1.5 Ninja AI Interview (Shipped: 2026-04-15)

**Phases completed:** 13 phases, 21 plans, 18 tasks

**Key accomplishments:**

- One-liner:
- workflowStore.ts additions:
- One-liner:
- Gateway /ui/context extended with dashboards glob, workflowStore wired end-to-end, and DashboardFilePicker grouped-dropdown component built ready for 6 smart forms
- All 8 per-command smart form components built with command-specific fields, glass styling, and SmartFormProps contract — ready for dispatch table wiring in Plan 03
- Static dispatch table in forms/index.ts wires all 8 dash:studio smart forms into DashboardsView, replacing the generic ARGUMENTS textarea with command-specific interfaces.
- One-liner:
- One-liner:
- KV Store schema fixed (splunk_user added to fields_list) and gateway URL auto-detected from window.location.hostname, so settings survive page reloads and the URL field is never blank
- One-liner:
- One-liner:
- AppCombobox
- One-liner:
- One-liner:
- One-liner:
- One-liner:
- One-liner:

---

## v1.4 Dashboard Create Wizard (Shipped: 2026-04-14)

**Phases completed:** 10 phases, 18 plans, 14 tasks

**Key accomplishments:**

- One-liner:
- workflowStore.ts additions:
- One-liner:
- Gateway /ui/context extended with dashboards glob, workflowStore wired end-to-end, and DashboardFilePicker grouped-dropdown component built ready for 6 smart forms
- All 8 per-command smart form components built with command-specific fields, glass styling, and SmartFormProps contract — ready for dispatch table wiring in Plan 03
- Static dispatch table in forms/index.ts wires all 8 dash:studio smart forms into DashboardsView, replacing the generic ARGUMENTS textarea with command-specific interfaces.
- One-liner:
- One-liner:
- KV Store schema fixed (splunk_user added to fields_list) and gateway URL auto-detected from window.location.hostname, so settings survive page reloads and the URL field is never blank
- One-liner:
- One-liner:
- AppCombobox
- ThemePicker
- One-liner:
- One-liner:

---

## v1.3 Bug Fixes & UX Polish (Shipped: 2026-04-14)

**Phases completed:** 7 phases, 12 plans, 14 tasks

**Key accomplishments:**

- One-liner:
- workflowStore.ts additions:
- One-liner:
- Gateway /ui/context extended with dashboards glob, workflowStore wired end-to-end, and DashboardFilePicker grouped-dropdown component built ready for 6 smart forms
- All 8 per-command smart form components built with command-specific fields, glass styling, and SmartFormProps contract — ready for dispatch table wiring in Plan 03
- Static dispatch table in forms/index.ts wires all 8 dash:studio smart forms into DashboardsView, replacing the generic ARGUMENTS textarea with command-specific interfaces.
- One-liner:
- One-liner:
- KV Store schema fixed (splunk_user added to fields_list) and gateway URL auto-detected from window.location.hostname, so settings survive page reloads and the URL field is never blank

---

## v1.2 Smart Forms & Live Pipeline (Shipped: 2026-04-14)

**Phases completed:** 4 phases, 9 plans, 7 tasks

**Key accomplishments:**

- One-liner:
- workflowStore.ts additions:
- One-liner:
- Gateway /ui/context extended with dashboards glob, workflowStore wired end-to-end, and DashboardFilePicker grouped-dropdown component built ready for 6 smart forms
- All 8 per-command smart form components built with command-specific fields, glass styling, and SmartFormProps contract — ready for dispatch table wiring in Plan 03
- Static dispatch table in forms/index.ts wires all 8 dash:studio smart forms into DashboardsView, replacing the generic ARGUMENTS textarea with command-specific interfaces.

---

## v1.1 Polish & Refinement (Shipped: 2026-04-13)

**Phases completed:** 5 phases, 14 plans, 10 tasks

**Key accomplishments:**

- One-liner:
- AppShell.tsx
- Commit:
- One-liner:
- Sidebar.tsx
- Glass card command grid with animated fly-out to contextual form: three new React components (CommandCard, CommandGrid, CommandForm) wired into DashboardsView's state machine with full grid-to-form-to-running flow and gateway /ui/run integration
- ChatBubble.tsx
- One-liner:
- One-liner:
- One-liner:
- One-liner:
- Absolute-layout Modern Slate re-theme of the Splunk Ninja activity dashboard — three-tier neumorphic depth with teal accent KPI row, transparent chart surfaces, and rangeValue error rate coloring

---

## v1.0 Splunk Ninja UI (Shipped: 2026-04-13)

**Phases completed:** 4 phases, 15 plans, 23 tasks

**Key accomplishments:**

- One-liner:
- One-liner:
- `src/stores/gatewayStore.ts`
- One-liner:
- CommandItem.tsx
- QuestionForm
- framer-motion v12 installed, workflowStore extended with actionText/runningStartedAt/ThemeData, /ui/themes gateway endpoint, and useElapsedTimer/useThemeList hooks — all foundation pieces for the Pipeline DAG and Theme Carousel
- 1. [Rule 1 - Bug] framer-motion import path corrected
- One-liner:
- CarouselInline wrapper with Framer Motion slide-in integrates 3D theme carousel into Q&A flow; QuestionForm detects theme questions by matching option labels against loaded theme names
- One-liner:
- LogsView.tsx

---
