# Requirements: Splunk Ninja UI

**Defined:** 2026-04-14
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v1.2 Requirements

### Pipeline & SSE

- [ ] **PIP-01**: Pipeline DAG icons animate with correct status (idle/running/complete/error) during real agent execution — not just when step text matches keywords
- [ ] **PIP-02**: Shared SSE event handler extracted from DashboardsView and ThemesView into a reusable hook (useWorkflowSSE) that both views consume
- [ ] **PIP-03**: Step-transition logic automatically marks the previous step complete when a new step starts
- [ ] **PIP-04**: Per-agent audit log displayed below the pipeline DAG with accordion sections showing each agent's activity in a clean, readable format
- [ ] **PIP-05**: Dead code cleanup — remove WorkflowRunner.tsx, InfoBubble.tsx, useElapsedTimer.ts

### Smart Command Forms

- [ ] **FRM-01**: Dispatch table routes each command slug to a command-specific form component instead of the generic CommandForm
- [ ] **FRM-02**: DashboardFilePicker shared component provides a dropdown of existing dashboard JSON files from the gateway, used by update/deploy/optimize/validate/fix/review forms
- [ ] **FRM-03**: Create form — prompt text area + optional app dropdown + optional theme dropdown
- [ ] **FRM-04**: Update form — dashboard file picker + change description text area
- [ ] **FRM-05**: Deploy form — dashboard file picker + app dropdown + dark/light toggle
- [ ] **FRM-06**: Validate form — dashboard file picker + live validation toggle
- [ ] **FRM-07**: Optimize form — dashboard file picker
- [ ] **FRM-08**: Theme form — dashboard file picker + theme dropdown or prompt for new theme
- [ ] **FRM-09**: Pull form — app dropdown + dashboard name from Splunk
- [ ] **FRM-10**: Review form — dashboard file picker

### Themes Page

- [ ] **THM-01**: Themes page uses browse/create tab structure — carousel lives inside the Browse tab
- [ ] **THM-02**: Create tab shows an intuitive form based on the theme create command — prompt text area as the primary input, with optional seed color, style preset toggles
- [ ] **THM-03**: Live MiniDashPreview updates as user modifies theme creation parameters
- [ ] **THM-04**: Remove synthetic THEME_COMMANDS, CommandGrid, and /ui/agents fetch from ThemesView — replaced by direct tab UI

## Out of Scope

| Feature | Reason |
|---------|--------|
| ML suite UI | Deferred to v2 milestone |
| Mobile-responsive layout | Splunk is a desktop tool |
| Dynamic form generation from agent markdown parsing | Static form registry is explicit recommendation from research |
| Form field validation against agent schemas | Commands use natural language; validation is at the agent level |
| Multi-step wizard forms | Single-page forms are sufficient for dash:studio commands |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| PIP-01 | Phase 10 | Pending |
| PIP-02 | Phase 10 | Pending |
| PIP-03 | Phase 10 | Pending |
| PIP-05 | Phase 10 | Pending |
| PIP-04 | Phase 11 | Pending |
| FRM-01 | Phase 12 | Pending |
| FRM-02 | Phase 12 | Pending |
| FRM-03 | Phase 12 | Pending |
| FRM-04 | Phase 12 | Pending |
| FRM-05 | Phase 12 | Pending |
| FRM-06 | Phase 12 | Pending |
| FRM-07 | Phase 12 | Pending |
| FRM-08 | Phase 12 | Pending |
| FRM-09 | Phase 12 | Pending |
| FRM-10 | Phase 12 | Pending |
| THM-01 | Phase 13 | Pending |
| THM-02 | Phase 13 | Pending |
| THM-03 | Phase 13 | Pending |
| THM-04 | Phase 13 | Pending |

**Coverage:**
- v1.2 requirements: 19 total
- Mapped to phases: 19
- Unmapped: 0

---
*Requirements defined: 2026-04-14*
*Traceability updated: 2026-04-14*
