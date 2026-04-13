# Roadmap: Splunk Ninja UI

## Overview

Build a React control plane embedded in the Splunk_Ninja app so users can execute the full dashboard lifecycle from the browser. The journey: first lay the gateway and app scaffold so anything can communicate, then wire the workflow runner so users can actually kick off and interact with agents, then add the animated pipeline viewer and theme carousel as a visual layer on top of the working runner, and finally add HEC logging and the activity dashboard to close the observability loop.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation** - Gateway API skeleton + React app scaffolded inside the Splunk_Ninja app, CSP-safe, health check visible
- [ ] **Phase 2: Workflow Runner** - SSE streaming, agent execution, interactive Q&A, full run lifecycle from command selection to artifact output
- [ ] **Phase 3: Visual Layer** - Animated pipeline viewer with per-agent scenes and 3D theme carousel with live preview
- [ ] **Phase 4: Observability** - HEC logging pipeline and Dashboard Studio activity dashboard wired into Splunk

## Phase Details

### Phase 1: Foundation
**Goal**: Users can open the Splunk Ninja control plane in the browser, see a gateway health indicator, and configure the gateway endpoint and auth token from a setup page
**Depends on**: Nothing (first phase)
**Requirements**: GW-01, GW-02, GW-03, GW-10, GW-11, UI-01, UI-02, UI-03, UI-04, UI-05, UI-06
**Success Criteria** (what must be TRUE):
  1. User can navigate to the Splunk Ninja app and see a React-rendered control plane page load without CSP errors
  2. User can open the Settings view and enter a gateway URL + auth token that persists across page reloads
  3. A health indicator in the UI shows connected/disconnected/error based on a live gateway health endpoint ping
  4. All UI routes (pipeline, themes, logs, settings) are reachable via client-side navigation without full page reloads
**Plans**: 3 plans
Plans:
- [x] 01-01-PLAN.md — Gateway /ui/ APIRouter with CORS and health endpoint
- [x] 01-02-PLAN.md — React + Vite scaffold, Mako template, XML view, nav and KV Store schema
- [x] 01-03-PLAN.md — UI shell with sidebar, routing, health indicator, and settings form
**UI hint**: yes

### Phase 2: Workflow Runner
**Goal**: Users can select any dashboard command, fill its parameters, run the workflow, watch step-level progress in real time, answer agent questions from the UI, and receive the output artifact with a deploy button
**Depends on**: Phase 1
**Requirements**: GW-04, GW-05, GW-06, GW-07, GW-08, GW-09, WF-01, WF-02, WF-03, WF-04, WF-05, WF-06, WF-07, WF-08, WF-09, WF-10, WF-11, WF-12, WF-13, WF-14
**Success Criteria** (what must be TRUE):
  1. User can browse all available dashboard commands in a command palette and see dynamically discovered parameters for each
  2. User can kick off a workflow and watch real-time step-level status update as the agent moves through the pipeline stages
  3. When an agent pauses to ask a question, the UI presents a form (dropdown, checkbox, or text input) and resumes the workflow when the user submits an answer
  4. User can abort a running workflow and see it cleanly cancelled
  5. When a workflow completes, user sees the output file paths and can trigger a one-click deploy that surfaces a link to the live dashboard
**Plans**: 6 plans
Plans:
- [x] 02-01-PLAN.md — Gateway session manager, agent/command introspection, KV Store schema
- [x] 02-02-PLAN.md — React state infrastructure: shadcn components, workflowStore, SSE hook, KV Store helpers
- [x] 02-03-PLAN.md — Gateway REST and SSE endpoints wired to session manager and introspection
- [x] 02-04-PLAN.md — UI components: CommandPalette, ArgumentInput, StepList, LogTerminal
- [x] 02-05-PLAN.md — UI components: QuestionForm, AbortDialog, OutputCard, DeployButton, RunHistory
- [x] 02-06-PLAN.md — WorkflowRunner orchestrator, PipelineView update, production build, visual verification
**UI hint**: yes

### Phase 3: Visual Layer
**Goal**: Users can watch animated per-agent scenes activate in the pipeline as each stage runs, and can browse and preview themes in a 3D carousel that integrates with the Theme Builder's Q&A prompt
**Depends on**: Phase 2
**Requirements**: PV-01, PV-02, PV-03, PV-04, PV-05, PV-06, TH-01, TH-02, TH-03, TH-04
**Success Criteria** (what must be TRUE):
  1. The pipeline DAG displays all agent nodes with idle/running/complete/error states that update live during a workflow run
  2. When an agent enters "running" state its node plays a themed animation (construction site, blueprint review, paint studio, etc.) and shows an info bubble with the current action
  3. User can open the theme browser, spin the 3D carousel, and see each theme card's actual palette colors
  4. When the Theme Builder agent asks the user to choose a theme, the carousel appears as the question form and the selected theme is submitted as the answer
**Plans**: 4 plans
Plans:
- [x] 03-01-PLAN.md — Install framer-motion, extend workflowStore, add /ui/themes endpoint, utility hooks
- [x] 03-02-PLAN.md — Pipeline DAG: PipelineNode, NodeConnector, InfoBubble, PipelineDAG container
- [x] 03-03-PLAN.md — Theme Carousel: PaletteSwatch, MiniDashPreview, ThemeCard, ThemeCarousel container
- [x] 03-04-PLAN.md — CarouselInline Q&A integration, QuestionForm theme detection, production build, visual verification
**UI hint**: yes

### Phase 4: Observability
**Goal**: All agent activity is captured to Splunk via HEC, and users can view an activity dashboard inside the Splunk Ninja app showing run counts, error rates, average duration, and LLM token usage
**Depends on**: Phase 3
**Requirements**: LOG-01, LOG-02, LOG-03, LOG-04, LOG-05
**Success Criteria** (what must be TRUE):
  1. Every workflow event (start, step, question, answer, error, complete) appears as a structured JSON event in Splunk with session_id, agent_name, step_name, status, timestamp, and duration_ms
  2. LLM gateway calls are logged with model, token counts, latency, and success/failure alongside workflow events
  3. User can open the Splunk Ninja app nav and find an Activity dashboard showing agent run counts, error rates, average duration, and LLM token usage trends over time
**Plans**: 2 plans
Plans:
- [ ] 04-01-PLAN.md — HEC dual-write pipeline, LLM metric extraction, Splunk user identity pass-through
- [ ] 04-02-PLAN.md — Activity dashboard (Dashboard Studio), LogsView summary card, nav entry, production build
**UI hint**: yes

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation | 3/3 | Complete | 2026-04-13 |
| 2. Workflow Runner | 0/6 | Not started | - |
| 3. Visual Layer | 0/4 | Not started | - |
| 4. Observability | 0/2 | Not started | - |
