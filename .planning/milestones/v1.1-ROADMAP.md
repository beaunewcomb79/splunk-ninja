# Roadmap: Splunk Ninja UI

## Milestones

- ✅ **v1.0 Splunk Ninja UI** — Phases 1-4 (shipped 2026-04-13)
- 🚧 **v1.1 Polish & Refinement** — Phases 5-9 (in progress)

## Phases

<details>
<summary>✅ v1.0 Splunk Ninja UI (Phases 1-4) — SHIPPED 2026-04-13</summary>

- [x] Phase 1: Foundation (3/3 plans) — completed 2026-04-13
- [x] Phase 2: Workflow Runner (6/6 plans) — completed 2026-04-13
- [x] Phase 3: Visual Layer (4/4 plans) — completed 2026-04-13
- [x] Phase 4: Observability (2/2 plans) — completed 2026-04-13

</details>

### 🚧 v1.1 Polish & Refinement (In Progress)

**Milestone Goal:** Redesign the UI with glass neumorphism aesthetic, restructure Dashboards and Themes pages with command grids and animated transitions, improve agent communication UX, fix settings persistence, and re-theme the activity dashboard.

- [ ] **Phase 5: Tech Debt & Settings** - Fix duration_ms, wire /ui/agents, remove dead props, env-aware CORS, and persist settings per user via KV Store
- [ ] **Phase 6: Glass Neumorphism Design System** - Apply frosted glass aesthetic with ocean blue / black / gray palette across all components
- [ ] **Phase 7: Dashboards Page Restructure** - Command grid with fly-out animation, contextual forms, enhanced pipeline DAG with chat bubbles and formatted agent messages
- [ ] **Phase 8: Themes Page Restructure** - Larger carousel with metadata display and command buttons matching the Dashboards page pattern
- [ ] **Phase 9: Activity Dashboard Re-theme** - Re-theme the activity Splunk dashboard with Modern Slate + Absolute layout

## Phase Details

### Phase 5: Tech Debt & Settings
**Goal**: Foundational code health issues from the v1.0 audit are resolved and settings persist correctly per user
**Depends on**: Phase 4
**Requirements**: TD-01, TD-02, TD-03, TD-04, SET-01, SET-02
**Success Criteria** (what must be TRUE):
  1. Run history records display a non-null elapsed time that matches the actual session duration
  2. The /ui/agents endpoint data is visible somewhere in the React UI (agents list or sidebar detail)
  3. DeployButton no longer has a commandName prop in source or any call site
  4. Gateway reads GATEWAY_CORS_ORIGINS env var in production; wildcard only applies when that var is unset
  5. Settings saved on one page load are present on the next page load, keyed to the logged-in Splunk username
**Plans:** 2 plans
Plans:
- [x] 05-01-PLAN.md — Fix duration_ms null, remove DeployButton dead prop, env-aware CORS
- [x] 05-02-PLAN.md — Per-user settings persistence via KV Store, wire /ui/agents to React UI

### Phase 6: Glass Neumorphism Design System
**Goal**: A unified visual language — frosted glass panels, depth shadows, and ocean blue / black / gray gradients — is applied consistently across all UI surfaces
**Depends on**: Phase 5
**Requirements**: VR-01, VR-02, VR-03
**Success Criteria** (what must be TRUE):
  1. Every major surface (sidebar, cards, inputs, buttons, health dot) renders with a frosted glass / translucent appearance
  2. The color palette is visibly black, gray, ocean blue, and light gray — no legacy purple, green, or mismatched colors remain
  3. Opening each page (Dashboards, Themes, Settings, Logs) shows the new aesthetic without any unstyled or legacy-styled elements
**Plans:** 4 plans
Plans:
- [x] 06-01-PLAN.md — CSS infrastructure: glass.css utilities, ocean blue token overrides, card.tsx ring removal
- [x] 06-02-PLAN.md — Hex replacement in layout, health, views, and settings components (10 files)
- [x] 06-03-PLAN.md — Hex replacement in workflow components (14 files)
- [x] 06-04-PLAN.md — Hex replacement in pipeline and theme components (8 files)
**UI hint**: yes

### Phase 7: Dashboards Page Restructure
**Goal**: The Dashboards page presents all dash:studio commands as an interactive grid, launches contextual forms with animated transitions, and shows live agent communication as readable chat bubbles and a formatted log
**Depends on**: Phase 6
**Requirements**: DB-01, DB-02, DB-03, DB-04, DB-05, DB-06, DB-07, DB-08, DB-09, DB-10, DB-11
**Success Criteria** (what must be TRUE):
  1. Sidebar nav and route read "Dashboards" (not "Pipeline"); Recent Runs section is absent from the page
  2. All discovered dash:studio commands appear as labeled buttons on the page without the `dash:studio:` prefix
  3. Clicking a command button triggers an animated fly-out and displays a context-aware form; a Back button returns to the grid
  4. Command forms include pre-populated dropdowns for app names, indexes, and theme names sourced from live context
  5. During a workflow run, pipeline DAG icons animate with status changes and chat bubbles appear over agent icons showing parsed, human-readable messages
  6. Agent questions are presented with clickable proposed-answer buttons (not raw text options)
**Plans:** 4 plans
Plans:
- [x] 07-01-PLAN.md — Rename Pipeline to Dashboards (nav, route, redirect), create DashboardsView skeleton, delete obsolete components
- [x] 07-02-PLAN.md — Build CommandGrid, CommandCard, CommandForm with fly-out animations and contextual theme dropdown
- [x] 07-03-PLAN.md — ChatBubble below nodes, LogPanel, QuestionForm button cards, SSE parsing, complete running state
- [x] 07-04-PLAN.md — Gap closure: Add /ui/context endpoint, wire app name and index name dropdowns in CommandForm (DB-05)
**UI hint**: yes

### Phase 8: Themes Page Restructure
**Goal**: The Themes page displays a larger, richer carousel with theme metadata and exposes Create and Browse command buttons that follow the same interaction pattern as the Dashboards page
**Depends on**: Phase 7
**Requirements**: TH-05, TH-06, TH-07, TH-08
**Success Criteria** (what must be TRUE):
  1. Theme preview cards in the carousel are visibly larger and show more dashboard panel detail than the v1.0 version
  2. Below the carousel, each selected theme displays its original creation prompt (if available), stats, and metadata
  3. "Create" and "Browse" command buttons are present on the Themes page and open contextual workflow forms on click
  4. The Create form is constructed by inspecting the theme agent definition and create command, not by hardcoding fields
**Plans:** 3 plans
Plans:
- [x] 08-01-PLAN.md — ThemeScrollStrip component (Apple-style horizontal scroll snap) and enlarged ThemeCard/MiniDashPreview (340x420)
- [x] 08-02-PLAN.md — ThemeMetaPanel with animated parallax metadata, ThemeData generation field, browse icon in CommandCard
- [x] 08-03-PLAN.md — ThemesView rewrite with 3-state machine, synthetic theme commands, agent introspection, and running state
**UI hint**: yes

### Phase 9: Activity Dashboard Re-theme
**Goal**: The activity logs Splunk dashboard is re-themed with Modern Slate and rebuilt with Absolute layout so it matches the v1.1 visual direction
**Depends on**: Phase 8
**Requirements**: ACT-01
**Success Criteria** (what must be TRUE):
  1. The activity dashboard loads in Splunk and all panels render without errors using Modern Slate colors
  2. The dashboard uses Absolute layout — panels are positioned precisely with no grid artifacts
**Plans:** 1 plan
Plans:
- [x] 09-01-PLAN.md — Build Modern Slate absolute-layout dashboard, generate XML, validate, and deploy

## Progress

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 1. Foundation | v1.0 | 3/3 | Complete | 2026-04-13 |
| 2. Workflow Runner | v1.0 | 6/6 | Complete | 2026-04-13 |
| 3. Visual Layer | v1.0 | 4/4 | Complete | 2026-04-13 |
| 4. Observability | v1.0 | 2/2 | Complete | 2026-04-13 |
| 5. Tech Debt & Settings | v1.1 | 0/2 | Not started | - |
| 6. Glass Neumorphism Design System | v1.1 | 0/4 | Not started | - |
| 7. Dashboards Page Restructure | v1.1 | 3/4 | In progress | - |
| 8. Themes Page Restructure | v1.1 | 0/3 | Not started | - |
| 9. Activity Dashboard Re-theme | v1.1 | 0/1 | Not started | - |
