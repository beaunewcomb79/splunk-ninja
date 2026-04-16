# Requirements: Splunk Ninja UI

**Defined:** 2026-04-16
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v2.3 Requirements

### Rename app → project

- [ ] **REN-01**: `apps/` directory renamed to `projects/` on the filesystem
- [ ] **REN-02**: All gateway code references updated atomically (session.py _FILE_PATH_RE, router.py path validators, /ui/context endpoint)
- [ ] **REN-03**: All frontend references updated (parseDashboardPath, store fields appList→projectList, form labels "App"→"Project", arg flags --app→--project)
- [ ] **REN-04**: Agent command .md files updated with new path references
- [ ] **REN-05**: Backward compatibility: parseDashboardPath handles both `apps/` and `projects/` prefixes for existing KV Store records

### Dashboard Sync

- [ ] **SYNC-01**: On Dashboards page load, gateway returns project dashboard list and frontend pushes any missing dashboards to Splunk_Ninja app as views
- [ ] **SYNC-02**: Every built dashboard is automatically deployed to Splunk_Ninja app (not just saved to projects/ directory) so View in Splunk links always work

### Animated Construction Preview

- [ ] **PREV-01**: During build, the blurred background shows a dashboard skeleton with themed panels being assembled (CSS shimmer → panels appear as agents complete)
- [ ] **PREV-02**: Skeleton panels use the selected theme colors (known at build start) for immediate visual connection
- [ ] **PREV-03**: 5-phase state machine: skeleton → structured (Builder done) → themed (Theme Builder done) → validated (Validator done) → complete

### Agent Communication

- [ ] **COM-01**: Hide "Running: python3 -c" and similar low-level Bash commands from chat bubbles — surface only meaningful agent actions
- [ ] **COM-02**: Agent SDK hooks (SubagentStart/SubagentStop) provide structured agent lifecycle events

### Build Completion UX

- [ ] **UX-01**: Build completion shows a stats card (duration, tokens, cost, theme, panel count, validation result) instead of raw output file list
- [ ] **UX-02**: View in Splunk link fixed — correct URL with /en-US/ prefix, pointing to Splunk_Ninja app
- [ ] **UX-03**: Deploy button replaced with View in Splunk link
- [ ] **UX-04**: Final prompt (full text, not truncated) stored in KV Store and displayed in build detail popup

### Build List Fix

- [ ] **UX-05**: Dashboard builds actually appear in the builds list after creation (fix the silent failure in saveBuildRecord chain)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Template-aware skeleton (actual panel count from prompt) | Hardcoded default skeleton is sufficient for v2.3 |
| Per-user build filtering | Single build list for now |
| Update/Fix/Publish button functionality | Still grayed out |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| REN-01 | Phase 34 | Pending |
| REN-02 | Phase 34 | Pending |
| REN-03 | Phase 34 | Pending |
| REN-04 | Phase 34 | Pending |
| REN-05 | Phase 34 | Pending |
| SYNC-01 | Phase 35 | Pending |
| SYNC-02 | Phase 35 | Pending |
| PREV-01 | Phase 36 | Pending |
| PREV-02 | Phase 36 | Pending |
| PREV-03 | Phase 36 | Pending |
| COM-01 | Phase 37 | Pending |
| COM-02 | Phase 37 | Pending |
| UX-01 | Phase 35 | Pending |
| UX-02 | Phase 35 | Pending |
| UX-03 | Phase 35 | Pending |
| UX-04 | Phase 35 | Pending |
| UX-05 | Phase 35 | Pending |

**Coverage:**
- v2.3 requirements: 17 total
- Mapped to phases: 17
- Unmapped: 0

---
*Requirements defined: 2026-04-16*
