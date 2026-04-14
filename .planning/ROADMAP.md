# Roadmap: Splunk Ninja UI

## Milestones

- ✅ **v1.0 Splunk Ninja UI** — Phases 1-4 (shipped 2026-04-13)
- ✅ **v1.1 Polish & Refinement** — Phases 5-9 (shipped 2026-04-14)
- 🚧 **v1.2 Smart Forms & Live Pipeline** — Phases 10-13 (in progress)

## Phases

<details>
<summary>✅ v1.0 Splunk Ninja UI (Phases 1-4) — SHIPPED 2026-04-13</summary>

- [x] Phase 1: Foundation (3/3 plans) — completed 2026-04-13
- [x] Phase 2: Workflow Runner (6/6 plans) — completed 2026-04-13
- [x] Phase 3: Visual Layer (4/4 plans) — completed 2026-04-13
- [x] Phase 4: Observability (2/2 plans) — completed 2026-04-13

</details>

<details>
<summary>✅ v1.1 Polish & Refinement (Phases 5-9) — SHIPPED 2026-04-14</summary>

- [x] Phase 5: Tech Debt & Settings (2/2 plans) — completed 2026-04-14
- [x] Phase 6: Glass Neumorphism Design System (4/4 plans) — completed 2026-04-14
- [x] Phase 7: Dashboards Page Restructure (4/4 plans) — completed 2026-04-14
- [x] Phase 8: Themes Page Restructure (3/3 plans) — completed 2026-04-14
- [x] Phase 9: Activity Dashboard Re-theme (1/1 plans) — completed 2026-04-14

</details>

### v1.2 Smart Forms & Live Pipeline (In Progress)

**Milestone Goal:** Fix pipeline DAG icon animation so nodes light up correctly during real agent execution, replace the generic command form with per-command smart form interfaces, restructure the Themes page with Browse/Create tabs, and add a clean per-agent audit log.

- [x] **Phase 10: SSE Pipeline Fix** - Fix step detection so DAG icons animate correctly, extract shared SSE hook, remove dead code (completed 2026-04-14)
- [x] **Phase 11: Audit Log** - Add per-agent accordion audit log below the pipeline DAG (completed 2026-04-14)
- [x] **Phase 12: Smart Command Forms** - Replace generic CommandForm with per-command intelligent form interfaces (completed 2026-04-14)
- [x] **Phase 13: Themes Page Restructure** - Move carousel to Browse tab, build prompt-driven Create tab (completed 2026-04-14)

## Phase Details

### Phase 10: SSE Pipeline Fix
**Goal**: Pipeline DAG icons animate with correct status transitions during real agent execution, and duplicated SSE logic is consolidated into a single reusable hook
**Depends on**: Phase 9
**Requirements**: PIP-01, PIP-02, PIP-03, PIP-05
**Success Criteria** (what must be TRUE):
  1. During a real dash:studio workflow run, each pipeline DAG node lights up (running/complete/error) as the corresponding agent executes — no nodes remain permanently idle
  2. When a new agent step starts, the previous node automatically transitions to the complete state without manual intervention
  3. The final pipeline node turns green (complete) when the workflow finishes
  4. DashboardsView and ThemesView both source their SSE event handling from a single useWorkflowSSE hook — no duplicated handler code exists in either view file
  5. WorkflowRunner.tsx, InfoBubble.tsx, and useElapsedTimer.ts are absent from the codebase
**Plans**: 2 plans
Plans:
- [x] 10-01-PLAN.md — Gateway SUBAGENT_TO_STEP detection + step field on all SSE events
- [x] 10-02-PLAN.md — Extract useWorkflowSSE hook, wire views, delete dead code
**UI hint**: yes

### Phase 11: Audit Log
**Goal**: A clean, readable per-agent audit log is displayed below the pipeline DAG, showing what each agent did during workflow execution grouped by agent
**Depends on**: Phase 10
**Requirements**: PIP-04
**Success Criteria** (what must be TRUE):
  1. After a workflow run completes, an audit log section appears below the pipeline DAG with one accordion entry per agent that executed
  2. Each accordion section is labeled with the agent name and shows timestamped activity entries in chronological order
  3. Expanding an agent's accordion reveals its specific actions, tool calls, and outputs in a readable format — not raw SSE JSON
**Plans**: 2 plans
Plans:
- [x] 11-01-PLAN.md — Add agentLogs data structure to workflowStore and populate from SSE events
- [x] 11-02-PLAN.md — Build AuditLog accordion component and wire into LogPanel
**UI hint**: yes

### Phase 12: Smart Command Forms
**Goal**: Each dash:studio command opens a tailored form interface specific to that command's inputs, replacing the generic freeform arguments text box
**Depends on**: Phase 10
**Requirements**: FRM-01, FRM-02, FRM-03, FRM-04, FRM-05, FRM-06, FRM-07, FRM-08, FRM-09, FRM-10
**Success Criteria** (what must be TRUE):
  1. Selecting any dash:studio command from the command grid opens a form with fields specific to that command — the generic "ARGUMENTS" textarea no longer appears for any command
  2. Commands that operate on existing dashboard files (update, deploy, optimize, validate, theme, fix, review) show a dropdown populated with actual dashboard JSON files from the gateway rather than a blank text field
  3. The Create form has a prompt textarea, optional app selector, and optional theme selector — running it assembles a valid CLI arguments string and kicks off the workflow
  4. The Deploy form has a file picker, app selector, and dark/light mode toggle — the assembled args match what the deploy command expects
  5. Switching between commands resets the form state cleanly — no stale values from a previously selected command carry over
**Plans**: 3 plans
Plans:
- [x] 12-01-PLAN.md — Gateway /ui/context dashboards extension + DashboardFilePicker component
- [x] 12-02-PLAN.md — Build all 8 per-command smart form components
- [x] 12-03-PLAN.md — Dispatch table + wire DashboardsView to use smart forms
**UI hint**: yes

### Phase 13: Themes Page Restructure
**Goal**: The Themes page organizes into Browse and Create tabs — the carousel lives inside Browse and a structured form drives theme creation in the Create tab
**Depends on**: Phase 10
**Requirements**: THM-01, THM-02, THM-03, THM-04
**Success Criteria** (what must be TRUE):
  1. The Themes page shows two tabs (Browse and Create); the theme carousel is visible only when Browse is active
  2. Switching to the Create tab shows a form with a prompt textarea as the primary input and optional style and color fields — no generic CommandGrid or THEME_COMMANDS are present
  3. Typing in the Create form's fields causes the MiniDashPreview to update in real time, reflecting how the generated theme might look
  4. The synthetic THEME_COMMANDS array, CommandGrid usage, and /ui/agents fetch are absent from ThemesView source
**Plans**: 2 plans
Plans:
- [x] 13-01-PLAN.md — Restructure ThemesView to 2-state machine with browseTab pill toggle
- [x] 13-02-PLAN.md — Build ThemeCreateForm with live MiniDashPreview and wire into Create tab
**UI hint**: yes

## Progress

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 1. Foundation | v1.0 | 3/3 | Complete | 2026-04-13 |
| 2. Workflow Runner | v1.0 | 6/6 | Complete | 2026-04-13 |
| 3. Visual Layer | v1.0 | 4/4 | Complete | 2026-04-13 |
| 4. Observability | v1.0 | 2/2 | Complete | 2026-04-13 |
| 5. Tech Debt & Settings | v1.1 | 2/2 | Complete | 2026-04-14 |
| 6. Glass Neumorphism Design System | v1.1 | 4/4 | Complete | 2026-04-14 |
| 7. Dashboards Page Restructure | v1.1 | 4/4 | Complete | 2026-04-14 |
| 8. Themes Page Restructure | v1.1 | 3/3 | Complete | 2026-04-14 |
| 9. Activity Dashboard Re-theme | v1.1 | 1/1 | Complete | 2026-04-14 |
| 10. SSE Pipeline Fix | v1.2 | 2/2 | Complete    | 2026-04-14 |
| 11. Audit Log | v1.2 | 2/2 | Complete    | 2026-04-14 |
| 12. Smart Command Forms | v1.2 | 3/3 | Complete    | 2026-04-14 |
| 13. Themes Page Restructure | v1.2 | 2/2 | Complete    | 2026-04-14 |
