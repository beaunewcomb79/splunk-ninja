# Requirements: Splunk Ninja UI

**Defined:** 2026-04-16
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v2.2 Requirements

### Build Tracking Infrastructure

- [ ] **BLD-01**: Gateway SSE `complete` event includes `output_files` with dashboard JSON/XML filenames — frontend receives file paths on build completion
- [ ] **BLD-02**: Dashboard files saved to Splunk_Ninja app directory with hash in filename (e.g., `my-dash--ocean-glass--v1--a3f8b2.json`) — hash ensures uniqueness, not surfaced in UI
- [ ] **BLD-03**: KV Store `ninja_dashboard_builds` collection stores build metadata: hash_id, dashboard_name, version, theme, timestamp, project/workspace, prompt_summary, file_path, splunk_app_target
- [ ] **BLD-04**: `collections.conf` and `transforms.conf` updated with the new collection schema

### Build Completion UX

- [ ] **BLD-05**: When a build completes, the UI shows a clickable Splunk link to the deployed dashboard
- [ ] **BLD-06**: Build metadata automatically saved to KV Store on workflow completion (frontend or gateway-side)

### Builds List

- [ ] **BLD-07**: "Builds" section displayed below the command grid on the Dashboards page — shows a table/list of all dashboards built with Splunk Ninja
- [ ] **BLD-08**: Builds list is filterable by project, theme, and date range
- [ ] **BLD-09**: Builds list is sortable by name, version, theme, date
- [ ] **BLD-10**: Build rows show: dashboard name, version, theme, date, project — hash NOT visible

### Build Detail Popup

- [ ] **BLD-11**: Clicking a build row opens a glass-modal popup with Ninja hero + full metadata (name, version, theme, project, prompt summary, file path, date, Splunk link)
- [ ] **BLD-12**: Popup has 4 action buttons: View (active — opens Splunk dashboard), Update (grayed), Fix (grayed), Publish (grayed)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Screenshot previews on hover | Deferred — add in future milestone |
| Update/Fix/Publish button functionality | Grayed out — future milestone |
| Multi-user build history (per-user filtering) | Single build list for now |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| BLD-01 | Phase 30 | Pending |
| BLD-02 | Phase 30 | Pending |
| BLD-03 | Phase 30 | Pending |
| BLD-04 | Phase 30 | Pending |
| BLD-05 | Phase 31 | Pending |
| BLD-06 | Phase 31 | Pending |
| BLD-07 | Phase 32 | Pending |
| BLD-08 | Phase 32 | Pending |
| BLD-09 | Phase 32 | Pending |
| BLD-10 | Phase 32 | Pending |
| BLD-11 | Phase 33 | Pending |
| BLD-12 | Phase 33 | Pending |

**Coverage:**
- v2.2 requirements: 12 total
- Mapped to phases: 12
- Unmapped: 0

---
*Requirements defined: 2026-04-16*
