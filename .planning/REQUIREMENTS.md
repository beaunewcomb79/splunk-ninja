# Requirements: Splunk Ninja UI

**Defined:** 2026-04-17 (v3.3) — updated 2026-04-22 for v3.4
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v3.3 Requirements (Validated/Shipped)

### Build List Sync

- [x] **SYNC-01**: Every completed dashboard build is automatically deployed as a Splunk view in the Splunk_Ninja app (XML copied to local/data/ui/views, permissions fixed, views reloaded) — *shipped Phase 43*
- [x] **SYNC-02**: A newly completed build appears in the builds list within 2 seconds without requiring a page refresh — *shipped Phase 43*
- [x] **SYNC-03**: The builds list fetch merges Splunk view registry with KV Store metadata — any view in the app is represented — *shipped Phase 43; superseded in v3.4 by LIFE-08 which inverts the source of truth (KV+filesystem primary, registry read-only)*

## v3.4 Requirements (Active — Dashboard Lifecycle & Polish Completion)

### Dashboard Lifecycle (new)

- [ ] **LIFE-01**: `ninja_dashboard_builds` KV records carry a `created_at` ISO-8601 field, stamped on first write and preserved across rebuild upserts (read-modify-write guard)
- [ ] **LIFE-02**: `ninja_dashboard_builds` KV records carry a separate `updated_at` ISO-8601 field that bumps on every rebuild upsert, distinct from `created_at`
- [ ] **LIFE-03**: Build list UI exposes a filter toggle to show ninja-built dashboards only vs all deployed views (default ninja-built); the gateway `/ui/builds` response never drops legacy views server-side — each row carries a `source` field (`kv` / `filesystem` / `registry`) so the UI can filter
- [ ] **LIFE-04**: Deployed view filenames use a hash-prefixed naming convention (`<name>--<theme>--v<N>--<hash8>.xml`) with the 8-char hash computed server-side from a stable input set (name + theme + project identity) — not embedded in the user-visible display label
- [ ] **LIFE-05**: Before KV upsert, gateway checks for hash collisions via pre-write GET; if an existing `_key` is found with a different identity, the upsert is rejected or the hash is lengthened — never silent overwrite
- [ ] **LIFE-06**: Build list main table displays a cost column alongside name, project, theme, and date — sortable, with a `—` sentinel for null/missing cost values
- [ ] **LIFE-07**: Gateway no longer force-pushes XML views on startup; `_startup_sync`'s XML loop is removed. `_auto_deploy_to_splunk` (in-session, on build complete) remains the sole XML write path. Lookup CSV startup deployment preserved.
- [ ] **LIFE-08**: `GET /ui/builds` resolver reads from KV Store + filesystem as primary sources; Splunk view registry is merged read-only for legacy visibility, with `source=registry` tagging

### Project Management (carryover from v3.3)

- [ ] **PROJ-01**: Gateway exposes `POST /ui/projects` endpoint that creates a new project directory with skeleton subdirs (`dashboards/`, `themes/`, `lookups/`, `plans/`), returning 409 on name collision
- [ ] **PROJ-02**: Creating a new project from the wizard calls the new endpoint before returning — filesystem state reflects UI state
- [ ] **PROJ-03**: Create page re-fetches the project list from gateway on every load (not just first mount)
- [ ] **PROJ-04**: After a new project is successfully created, it is auto-selected in the project dropdown
- [ ] **PROJ-05**: Project dropdown closes immediately after selecting an existing project (no stuck-open state) — use base-ui `onOpenChange`, not `onValueChange`

### Create Form (carryover from v3.3)

- [ ] **FORM-01**: Dashboard name input field is present at the top of the Create form, right of the project dropdown
- [ ] **FORM-02**: Dashboard name is included in wizard context and in the final prompt sent to the agent
- [ ] **FORM-03**: Selecting "No Theme" in the theme picker adds `--theme none` (or equivalent sentinel) to the CLI args so the agent does not ask about theme later

### Build-time UI Polish (carryover from v3.3)

- [ ] **UI-01**: Animated construction preview renders below the agent progress icons (does not obstruct icons or chat bubbles during build) — regression guard for quick tasks 260422-3yz and 260422-5lq
- [ ] **UI-02**: Agent chat bubbles use collision detection to stack or offset when they would overlap each other
- [ ] **UI-03**: Agent question modal renders centered on screen at the top z-index via portal, with proper layout (not buried behind overlay elements)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Retroactive rename of legacy Splunk views with hash prefix | Breaks bookmarks, SimpleXML references, nav entries — anti-feature from FEATURES.md |
| Two-way sync between Splunk view registry and KV Store | v3.4 is explicitly one-way push from UI create workflow only — LIFE-07 |
| Auto-delete legacy Splunk views missing KV records | LIFE-03 keeps them visible via `source=registry` toggle; cleanup UX deferred to v3.5 |
| Rolling cost total / monthly cost summary in build list | Deferred to v3.5+ (FEATURES.md D1) |
| Version history drawer for rebuilds | Deferred to v3.5+ (FEATURES.md D2) |
| Full content-addressed hash (prompt + theme + project) | v3.4 uses name+theme+project identity inputs; full content hash deferred to v3.5+ (FEATURES.md D3) |
| Rebuild-in-place button | Deferred to v3.5+ (FEATURES.md D6) |
| Wizard data analysis on initial prompt | Deferred to v3.5+ — bigger feature needing Splunk search integration |
| Wizard smart prompt generation | Deferred — pairs with data analysis feature |
| Deep gateway telemetry (per-component HEC logging) | Deferred — needs design research on hooks |
| Global "rebuild all" button | Safety risk; deferred |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SYNC-01 | Phase 43 | Complete (shipped 2026-04-17) |
| SYNC-02 | Phase 43 | Complete (shipped 2026-04-17, human UAT confirmed) |
| SYNC-03 | Phase 43 | Complete — superseded by LIFE-08 in v3.4 |
| LIFE-01 | Phase 44 | Pending |
| LIFE-02 | Phase 44 | Pending |
| LIFE-04 | Phase 45 | Pending |
| LIFE-05 | Phase 45 | Pending |
| LIFE-03 | Phase 46 | Pending |
| LIFE-08 | Phase 46 | Pending |
| LIFE-07 | Phase 47 | Pending |
| LIFE-06 | Phase 48 | Pending |
| PROJ-01 | Phase 48 | Pending |
| PROJ-02 | Phase 49 | Pending |
| PROJ-03 | Phase 49 | Pending |
| PROJ-04 | Phase 49 | Pending |
| PROJ-05 | Phase 49 | Pending |
| FORM-01 | Phase 49 | Pending |
| FORM-02 | Phase 49 | Pending |
| FORM-03 | Phase 49 | Pending |
| UI-01 | Phase 49 | Pending (regression guard) |
| UI-02 | Phase 49 | Pending |
| UI-03 | Phase 49 | Pending |

**Coverage:**
- v3.4 requirements: 19 total (8 LIFE + 5 PROJ + 3 FORM + 3 UI)
- Mapped to phases: 19
- Unmapped: 0
- v3.3 requirements closed (shipped Phase 43): 3 (SYNC-01/02/03)

---
*Requirements defined: 2026-04-17 (v3.3) — updated 2026-04-22 for v3.4*
