# Requirements: Splunk Ninja UI

**Defined:** 2026-04-13
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v1.1 Requirements

### Tech Debt

- [ ] **TD-01**: Run history records include accurate `duration_ms` computed from session start/end timestamps
- [ ] **TD-02**: `/ui/agents` endpoint data is consumed and displayed somewhere in the React UI
- [ ] **TD-03**: `DeployButton.commandName` dead prop is removed
- [ ] **TD-04**: CORS configuration is environment-aware — wildcard for dev, specific origins configurable for production via `GATEWAY_CORS_ORIGINS` env var

### Visual Redesign

- [ ] **VR-01**: UI uses glass neumorphism style with frosted glass panels, subtle shadows, and translucent surfaces
- [ ] **VR-02**: Color palette uses gradients of black, gray, ocean blue, and light gray throughout all views
- [ ] **VR-03**: All existing components (sidebar, health dot, buttons, cards, inputs) updated to match the new glass neumorphism aesthetic

### Dashboards Page

- [ ] **DB-01**: Pipeline page renamed to "Dashboards" in sidebar nav and route
- [ ] **DB-02**: All dash:studio commands displayed as individual buttons laid out across the page without the `dash:studio:` prefix
- [ ] **DB-03**: Clicking a command button causes all buttons to fly out (animation) and get replaced with a form specific to that command
- [ ] **DB-04**: Back button at top-left returns from command form to the command grid
- [ ] **DB-05**: Command forms have contextual inputs — dropdowns and text fields auto-filled based on available context (e.g., app names, index names, theme names)
- [ ] **DB-06**: Pipeline DAG icons light up and animate during workflow execution with visible status changes
- [ ] **DB-07**: Chat bubbles or tooltips pop up over agent icons as new messages arrive from that agent
- [ ] **DB-08**: UI parses the SSE communication JSON from agents and presents messages in a clean, readable format (not raw JSON)
- [ ] **DB-09**: Agent icons show important/meaningful chat messages while a detailed formatted log appears at the bottom of the page
- [ ] **DB-10**: Agent questions presented elegantly with clickable proposed answer buttons
- [ ] **DB-11**: "Recent Runs" section removed from Dashboards page

### Themes Page

- [ ] **TH-05**: Theme carousel is significantly larger with bigger preview thumbnails showing more dashboard elements
- [ ] **TH-06**: Theme metadata displayed below the carousel — original prompt (if exists), stats, and metadata about the theme
- [ ] **TH-07**: Theme commands displayed as buttons (same pattern as Dashboards page) — first buttons are "Create" and "Browse"
- [ ] **TH-08**: Theme page command forms inspect the create command and theme agent definitions to construct intelligent workflow forms in React

### Settings Page

- [ ] **SET-01**: Settings actually persist across page reloads
- [ ] **SET-02**: KV Store entries keyed by Splunk username so each user's settings are independent

### Activity Dashboard

- [ ] **ACT-01**: Activity logs Splunk dashboard re-themed with Modern Slate theme and Absolute layout

## Out of Scope

| Feature | Reason |
|---------|--------|
| ML suite UI | Deferred to v2 milestone |
| Mobile-responsive layout | Splunk is a desktop tool |
| Multi-user collaboration | Single-user control plane |
| OAuth/SSO for gateway | Token-based auth sufficient |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| TD-01 | Phase 5 | Pending |
| TD-02 | Phase 5 | Pending |
| TD-03 | Phase 5 | Pending |
| TD-04 | Phase 5 | Pending |
| SET-01 | Phase 5 | Pending |
| SET-02 | Phase 5 | Pending |
| VR-01 | Phase 6 | Pending |
| VR-02 | Phase 6 | Pending |
| VR-03 | Phase 6 | Pending |
| DB-01 | Phase 7 | Pending |
| DB-02 | Phase 7 | Pending |
| DB-03 | Phase 7 | Pending |
| DB-04 | Phase 7 | Pending |
| DB-05 | Phase 7 | Pending |
| DB-06 | Phase 7 | Pending |
| DB-07 | Phase 7 | Pending |
| DB-08 | Phase 7 | Pending |
| DB-09 | Phase 7 | Pending |
| DB-10 | Phase 7 | Pending |
| DB-11 | Phase 7 | Pending |
| TH-05 | Phase 8 | Pending |
| TH-06 | Phase 8 | Pending |
| TH-07 | Phase 8 | Pending |
| TH-08 | Phase 8 | Pending |
| ACT-01 | Phase 9 | Pending |

**Coverage:**
- v1.1 requirements: 25 total
- Mapped to phases: 25
- Unmapped: 0

---
*Requirements defined: 2026-04-13*
*Last updated: 2026-04-13 after roadmap creation*
