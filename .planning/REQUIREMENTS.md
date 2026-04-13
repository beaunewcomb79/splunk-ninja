# Requirements: Splunk Ninja UI

**Defined:** 2026-04-12
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v1 Requirements

### Gateway Infrastructure

- [ ] **GW-01**: Gateway API extends existing FastAPI with `/ui/` router prefix for all UI endpoints
- [ ] **GW-02**: Bearer token authentication on all `/ui/` endpoints with configurable token
- [ ] **GW-03**: Setup page in Splunk app where users configure gateway endpoint URL and auth token
- [ ] **GW-04**: SSE streaming endpoint per session with multiplexed event types (progress, question, tool_use, heartbeat, complete, error)
- [ ] **GW-05**: Heartbeat keepalive every 15 seconds to prevent proxy timeouts
- [ ] **GW-06**: Session manager tracks active workflows with session_id → queue + subprocess handle + pending question state
- [ ] **GW-07**: Cancel endpoint sends SIGTERM to agent subprocess and cleans up session state
- [ ] **GW-08**: Event buffering with `Last-Event-ID` support for reconnect replay (max 500 events per session)
- [ ] **GW-09**: Watchdog task detects hung agent subprocesses (no output for N seconds) and auto-terminates
- [ ] **GW-10**: CORS middleware configured for Splunk Web origin
- [ ] **GW-11**: Gateway health endpoint returns liveness status for the UI health indicator

### React Scaffolding

- [ ] **UI-01**: React 19 + TypeScript + Vite project scaffolded in `apps_source/Splunk_Ninja/ui-src/`
- [ ] **UI-02**: Build output deploys to `apps_source/Splunk_Ninja/appserver/static/ui/` with no inline scripts or styles (CSP-safe)
- [ ] **UI-03**: Splunk XML view (`control_plane.xml`) mounts the React app via external `<script>` tag
- [ ] **UI-04**: React app loads standalone — no RequireJS/SplunkJS SDK integration
- [ ] **UI-05**: Client-side routing between views (pipeline, themes, logs, settings) via React Router
- [ ] **UI-06**: Gateway connection state managed globally with health indicator (connected/disconnected/error)

### Workflow Runner

- [ ] **WF-01**: Agent introspection reads `.claude/agents/*.md` at gateway startup and caches structured metadata (name, description, capabilities)
- [ ] **WF-02**: Command introspection reads `.claude/commands/**/*.md` and exposes structured metadata (name, path, description, parameters)
- [ ] **WF-03**: Command palette UI displays all available dashboard commands with descriptions
- [ ] **WF-04**: Run trigger generates a parameter form dynamically from command introspection metadata
- [ ] **WF-05**: User can kick off a workflow by selecting a command and filling the parameter form
- [ ] **WF-06**: Real-time step-level status shows which pipeline stage is active (planning, building, optimizing, tuning, theming, validating, deploying)
- [ ] **WF-07**: Streaming log output displays agent activity line-by-line during execution
- [ ] **WF-08**: Interactive Q&A presents agent `AskUserQuestion` calls as UI form components (dropdowns, checkboxes, text inputs)
- [ ] **WF-09**: User answers route back to the gateway via REST POST, resuming the agent workflow
- [ ] **WF-10**: Abort button cancels a running workflow with confirmation
- [ ] **WF-11**: Error surfacing shows errors inline at the pipeline node that failed with context
- [ ] **WF-12**: Run history lists past workflow executions with status badge, timestamp, duration, and command name
- [ ] **WF-13**: Output artifact display shows produced file paths (JSON/XML) with copy button
- [ ] **WF-14**: One-click deploy button triggers dashboard deployment to Splunk and surfaces a link to the live dashboard

### Pipeline Viewer

- [ ] **PV-01**: Pipeline DAG visualization shows the dashboard lifecycle: Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy
- [ ] **PV-02**: Each pipeline node has status indicators: idle, running, complete, error
- [ ] **PV-03**: Animated agent scenes — each node has a themed visual metaphor (construction site for Builder, blueprint review for Optimizer, paint studio for Theme Builder, etc.)
- [ ] **PV-04**: Animations activate when an agent enters "running" state and deactivate on completion
- [ ] **PV-05**: Info bubbles pop up on active nodes showing current action ("Running SPL query...", "Testing base search...", "Assigning theme colors...")
- [ ] **PV-06**: Framer Motion state transitions between idle, running, complete, and error states

### Theme Browser

- [ ] **TH-01**: 3D carousel displays all available themes from `themes/*.json` with visual cards
- [ ] **TH-02**: Each theme card shows the color palette (series colors, status colors, backgrounds)
- [ ] **TH-03**: Theme preview renders sample dashboard panels (KPI, chart, table) with the selected theme's actual colors
- [ ] **TH-04**: User can select a theme from the carousel when the Theme Builder agent asks for a theme choice

### System Logs & Observability

- [ ] **LOG-01**: HEC logging pipeline captures all agent execution events (start, step, question, answer, error, complete) as structured JSON to Splunk
- [ ] **LOG-02**: Each event includes: session_id, agent_name, step_name, status, timestamp, duration_ms
- [ ] **LOG-03**: LLM gateway calls are logged with: model, token count (input/output), latency, success/failure
- [ ] **LOG-04**: Activity dashboard (Dashboard Studio) visualizes: agent run counts, error rates, average duration, LLM token usage over time
- [ ] **LOG-05**: Activity dashboard is accessible from the Splunk Ninja app navigation

## v2 Requirements

### ML Suite UI

- **ML-01**: ML module status and configuration UI
- **ML-02**: Drift monitor management (create, view, delete)
- **ML-03**: Data quality check viewer
- **ML-04**: Model lifecycle UI (train, version, score)
- **ML-05**: ES enrichment viewer

### Advanced Features

- **ADV-01**: Multi-user session isolation (separate concurrent users)
- **ADV-02**: Workflow templates (save and replay common configurations)
- **ADV-03**: Diff view for optimizer/validator output (before/after JSON comparison)
- **ADV-04**: Agent definition editor (markdown editor for `.claude/agents/` files)
- **ADV-05**: Token cost accounting per workflow run

## Out of Scope

| Feature | Reason |
|---------|--------|
| Mobile-responsive layout | Splunk is a desktop tool; no mobile users |
| OAuth/SSO for gateway auth | Token-based auth sufficient for v1; adds complexity |
| Custom agent creation from UI | Agents are complex markdown files; UI editor adds risk without reliability |
| Drag-and-drop pipeline reordering | Pipeline is a fixed sequence defined in CLAUDE.md; reordering breaks contracts |
| Full LLM observability (traces, evals) | LangSmith/Langfuse do this better; aggregate metrics in activity dashboard suffice |
| Embedded SPL editor | Splunk's Search & Reporting app handles this; building a second SPL editor is a separate product |
| Embedded Dashboard Studio editor | Studio editor is only available inside Dashboard Studio, not in custom React apps |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| GW-01 | Phase 1 | Pending |
| GW-02 | Phase 1 | Pending |
| GW-03 | Phase 1 | Pending |
| GW-04 | Phase 2 | Pending |
| GW-05 | Phase 2 | Pending |
| GW-06 | Phase 2 | Pending |
| GW-07 | Phase 2 | Pending |
| GW-08 | Phase 2 | Pending |
| GW-09 | Phase 2 | Pending |
| GW-10 | Phase 1 | Pending |
| GW-11 | Phase 1 | Pending |
| UI-01 | Phase 1 | Pending |
| UI-02 | Phase 1 | Pending |
| UI-03 | Phase 1 | Pending |
| UI-04 | Phase 1 | Pending |
| UI-05 | Phase 1 | Pending |
| UI-06 | Phase 1 | Pending |
| WF-01 | Phase 2 | Pending |
| WF-02 | Phase 2 | Pending |
| WF-03 | Phase 2 | Pending |
| WF-04 | Phase 2 | Pending |
| WF-05 | Phase 2 | Pending |
| WF-06 | Phase 2 | Pending |
| WF-07 | Phase 2 | Pending |
| WF-08 | Phase 2 | Pending |
| WF-09 | Phase 2 | Pending |
| WF-10 | Phase 2 | Pending |
| WF-11 | Phase 2 | Pending |
| WF-12 | Phase 2 | Pending |
| WF-13 | Phase 2 | Pending |
| WF-14 | Phase 2 | Pending |
| PV-01 | Phase 3 | Pending |
| PV-02 | Phase 3 | Pending |
| PV-03 | Phase 3 | Pending |
| PV-04 | Phase 3 | Pending |
| PV-05 | Phase 3 | Pending |
| PV-06 | Phase 3 | Pending |
| TH-01 | Phase 3 | Pending |
| TH-02 | Phase 3 | Pending |
| TH-03 | Phase 3 | Pending |
| TH-04 | Phase 3 | Pending |
| LOG-01 | Phase 4 | Pending |
| LOG-02 | Phase 4 | Pending |
| LOG-03 | Phase 4 | Pending |
| LOG-04 | Phase 4 | Pending |
| LOG-05 | Phase 4 | Pending |

**Coverage:**
- v1 requirements: 46 total
- Mapped to phases: 46
- Unmapped: 0 ✓

---
*Requirements defined: 2026-04-12*
*Last updated: 2026-04-12 after roadmap creation — all 46 v1 requirements mapped*
