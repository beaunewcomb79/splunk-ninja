# Requirements: Splunk Ninja UI

**Defined:** 2026-04-14
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v1.3 Requirements

### Themes Page

- [ ] **THM-10**: Scrolling through the theme carousel does not cause the page background to scroll off-screen — background stays fixed or scroll is clamped

### Dashboard Forms

- [ ] **FRM-20**: /ui/context dashboards endpoint returns populated dashboard file list and the store loads it on mount — "No Dashboards Found" is resolved
- [ ] **FRM-21**: Every file-picker command form also shows an app dropdown — whenever a dashboard is specified, the app is also specified
- [ ] **FRM-22**: Selected app and dashboard persist across command switches within the same session (sticky selections via workflowStore)
- [ ] **FRM-23**: Create form theme dropdown includes a "None" option and shows a MiniDashPreview of the selected theme
- [ ] **FRM-24**: Theme form includes a "Layout Style" dropdown with "Absolute" and "Grid" options, defaulting to "Absolute"
- [ ] **FRM-25**: Fix form shows App + Dashboard pickers (not a theme dropdown)
- [ ] **FRM-26**: Default layout argument for theme-related commands is "absolute" (not "grid")

### Settings

- [ ] **SET-10**: Settings persist across page reloads — saved gateway URL and auth token are loaded from KV Store on every page load
- [ ] **SET-11**: If gateway URL is unset, the URL field is prefilled with the user's IP as seen by the Splunk server (http://<detected-IP>:8443); if already saved, field shows the saved value

## Out of Scope

| Feature | Reason |
|---------|--------|
| ML suite UI | Deferred to v2 milestone |
| Mobile-responsive layout | Splunk is a desktop tool |
| Dynamic form generation from agent markdown | Static form registry — v1.2 decision |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| THM-10 | Phase 14 | Pending |
| FRM-20 | Phase 15 | Pending |
| FRM-21 | Phase 15 | Pending |
| FRM-22 | Phase 15 | Pending |
| FRM-23 | Phase 15 | Pending |
| FRM-24 | Phase 15 | Pending |
| FRM-25 | Phase 15 | Pending |
| FRM-26 | Phase 15 | Pending |
| SET-10 | Phase 16 | Pending |
| SET-11 | Phase 16 | Pending |

**Coverage:**
- v1.3 requirements: 10 total
- Mapped to phases: 10
- Unmapped: 0

---
*Requirements defined: 2026-04-14*
