# Requirements: Splunk Ninja UI

**Defined:** 2026-04-17
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v3.3 Requirements

### Build List Sync

- [ ] **SYNC-01**: Every completed dashboard build is automatically deployed as a Splunk view in the Splunk_Ninja app (XML copied to local/data/ui/views, permissions fixed, views reloaded)
- [ ] **SYNC-02**: A newly completed build appears in the builds list within 2 seconds without requiring a page refresh
- [ ] **SYNC-03**: The builds list fetch merges Splunk view registry with KV Store metadata — any view in the app is represented

### Project Management

- [ ] **PROJ-01**: Gateway exposes `POST /ui/projects` endpoint that creates a new project directory with skeleton subdirs (`dashboards/`, `themes/`, `lookups/`, `plans/`)
- [ ] **PROJ-02**: Creating a new project from the wizard calls the new endpoint before returning — filesystem state reflects UI state
- [ ] **PROJ-03**: Create page re-fetches the project list from gateway on every load (not just first mount)
- [ ] **PROJ-04**: After a new project is successfully created, it is auto-selected in the project dropdown
- [ ] **PROJ-05**: Project dropdown closes immediately after selecting an existing project (no stuck-open state)

### Create Form

- [ ] **FORM-01**: Dashboard name input field is present at the top of the Create form, right of the project dropdown
- [ ] **FORM-02**: Dashboard name is included in wizard context and in the final prompt sent to the agent
- [ ] **FORM-03**: Selecting "No Theme" in the theme picker adds `--theme none` (or equivalent) to the CLI args so the agent does not ask about theme later

### Build-time UI Polish

- [ ] **UI-01**: Animated construction preview renders below the agent progress icons (does not obstruct icons or chat bubbles during build)
- [ ] **UI-02**: Agent chat bubbles use collision detection to stack or offset when they would overlap each other
- [ ] **UI-03**: Agent question modal renders centered on screen at the top z-index, with proper layout (not buried behind overlay elements)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Wizard data analysis on initial prompt | Deferred to v3.4 — bigger feature needing Splunk search integration |
| Wizard smart prompt generation (not a dump of responses) | Deferred to v3.4 — pairs with data analysis feature |
| Deep gateway telemetry (per-component HEC logging) | Deferred to v3.4 — needs design research on hooks |
| Chat bubble redesign for long messages | Collision avoidance covers most cases — redesign can wait |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SYNC-01 | Phase 43 | Pending |
| SYNC-02 | Phase 43 | Pending |
| SYNC-03 | Phase 43 | Pending |
| PROJ-01 | Phase 44 | Pending |
| PROJ-02 | Phase 44 | Pending |
| PROJ-03 | Phase 44 | Pending |
| PROJ-04 | Phase 44 | Pending |
| PROJ-05 | Phase 44 | Pending |
| FORM-01 | Phase 45 | Pending |
| FORM-02 | Phase 45 | Pending |
| FORM-03 | Phase 45 | Pending |
| UI-01 | Phase 46 | Pending |
| UI-02 | Phase 46 | Pending |
| UI-03 | Phase 46 | Pending |

**Coverage:**
- v3.3 requirements: 14 total
- Mapped to phases: 14
- Unmapped: 0

---
*Requirements defined: 2026-04-17 — roadmap mapped 2026-04-17*
