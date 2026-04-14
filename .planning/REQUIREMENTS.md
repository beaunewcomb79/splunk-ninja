# Requirements: Splunk Ninja UI

**Defined:** 2026-04-14
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v1.4 Requirements

### Wizard Scaffold

- [ ] **WIZ-01**: Create command opens a multi-step wizard (not the old single-page form) with a visual step indicator and animated step transitions
- [ ] **WIZ-02**: Wizard state (selections from each step) persists across back/forward navigation — no data loss when going back
- [ ] **WIZ-03**: Wizard plugs into existing dispatch table — DashboardsView and gateway code unchanged

### App Step

- [ ] **WIZ-04**: App step shows a combobox dropdown of available apps from /ui/context
- [ ] **WIZ-05**: User can type a new app name inline in the combobox — the new name is used in the build arguments and scaffolded automatically

### Theme Step

- [ ] **WIZ-06**: Theme step displays a selectable grid of theme thumbnails using MiniDashPreview showing actual theme colors
- [ ] **WIZ-07**: Theme grid includes a "None" option for no theme
- [ ] **WIZ-08**: Selected theme is visually highlighted with an accent ring/border

### Layout Step

- [ ] **WIZ-09**: Layout step offers Grid and Absolute options with visual previews, defaulting to Absolute

### Prompt Step

- [ ] **WIZ-10**: Prompt step shows a large textarea with helpful placeholder text and prompt tips
- [ ] **WIZ-11**: Prompt has a minimum length gate (20 chars) before the user can proceed

### Review & Build

- [ ] **WIZ-12**: Review step shows a summary card of all selections (app, theme, layout, prompt) with edit links back to each step
- [ ] **WIZ-13**: "Build Dashboard" CTA assembles the CLI arguments string and triggers the workflow via onRun

## Out of Scope

| Feature | Reason |
|---------|--------|
| Separate AI interview session (Mode B) | Deferred to v1.5 — session management complexity; mid-run Q&A handles refinement |
| Live prompt preview while typing | Latency + uncanny valley per research |
| Modal wrapper for wizard | Breaks existing Framer Motion patterns and DAG visibility |
| Validation library (zod/react-hook-form) | Defer unless per-step validation becomes repetitive |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| WIZ-01 | Phase 17 | Pending |
| WIZ-02 | Phase 17 | Pending |
| WIZ-03 | Phase 17 | Pending |
| WIZ-04 | Phase 18 | Pending |
| WIZ-05 | Phase 18 | Pending |
| WIZ-06 | Phase 18 | Pending |
| WIZ-07 | Phase 18 | Pending |
| WIZ-08 | Phase 18 | Pending |
| WIZ-09 | Phase 17 | Pending |
| WIZ-10 | Phase 17 | Pending |
| WIZ-11 | Phase 17 | Pending |
| WIZ-12 | Phase 19 | Pending |
| WIZ-13 | Phase 19 | Pending |

**Coverage:**
- v1.4 requirements: 13 total
- Mapped to phases: 13
- Unmapped: 0

---
*Requirements defined: 2026-04-14*
