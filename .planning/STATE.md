---
gsd_state_version: "1.0"
milestone: v3.4
current_phase: "999.1"
status: ready_to_plan
stopped_at: Phase 53 context gathered
last_updated: "2026-12-22T18:55:28.795Z"
last_activity: 2026-04-24
state_head: 44070e6fa1128555879fdf1c6311ac8f45bc2f0e
progress:
  total_phases: 1
  completed_phases: 1
  total_plans: 0
  completed_plans: 0
  percent: 100
milestone_name: milestone
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-04-22)

**Core value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.
**Current focus:** Phase --phase — 53

## Current Position

Phase: 999.1
Plan: Not started
Status: Ready to plan
Last activity: 2026-12-23 - Completed quick task 261223-17s: Repair the stale agent-gateway test suite

Progress: [░░░░░░░░░░] 0% (0/6 v3.4 phases)

## Performance Metrics

**Velocity:**

- Total plans completed: 92 (through v3.3 Phase 43)
- Average duration: —
- Total execution time: — hours (v3.4, not started)

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- v3.2: Chrome integration renders Splunk top bar via dashboard view with CSS isolation via #ninja-root reset
- v3.2: `<dashboard>` view uses script="js/bundle.js" stylesheet="css/bundle.css"
- v3.3: Build list sync happens on every completion via Phase 43 reactive pipeline — SHIPPED
- v3.3: `GET /ui/builds` 3-source merge shipped in Phase 43; v3.4 Phase 49 inverts it to KV+filesystem primary with registry read-only
- v3.3 → v3.4: Phases 44-46 superseded — PROJ/FORM/UI requirements carried over verbatim into Phases 51-52
- v3.4: Hash-prefixed view names are computed server-side (gateway), NOT in the browser (see PITFALLS.md Anti-Pattern 1)
- v3.4: `created_at` preservation via read-modify-write guard in `save_build`; never from client body on UPDATE path
- v3.4: Push-only means DELETE `_startup_sync` XML loop, KEEP `_auto_deploy_to_splunk` (see PITFALLS.md §Pitfall 5 KEEP/REMOVE contract)
- v3.4: Registry rows preserved with `source: "registry"` field; UI toggle filters ninja-only — never server-side drop (see PITFALLS.md §Pitfall 2)
- v3.4: Cost column uses 3-way null-aware comparator; `—` sentinel for null (see PITFALLS.md §Pitfall 6)

### Pending Todos

- Phase 47: Confirm Pydantic v2 default field syntax for `created_at: str = ""` on the existing BuildRecord; add migration snippet (backfill `created_at = timestamp` for legacy records)
- Phase 48: Resolve OPEN DESIGN QUESTION — hash inputs = content-addressed (`name + theme + project`) vs timestamp-based. Recommendation: content-addressed for clean `created_at` inheritance. Phase researcher to pin before planning.
- Phase 49: Decide `source` filter toggle default state (default ninja-only vs default show-all); decide legacy-view backfill strategy (Option A no-backfill / Option B one-shot script / Option C auto-on-boot). Recommendation: Option A + default ninja-only + first-load banner.
- Phase 50: Confirm whether to split `_startup_sync` into `_startup_deploy_lookups()` + delete `_startup_deploy_dashboards()`, or neuter in place with a flag.
- Phase 51: Confirm auth dependency pattern — reuse `Depends(_verify_ui_token)` from existing `/ui/*` endpoints.
- Phase 52: Decide `ThemePicker` sentinel for "No Theme" — `'none' as string` distinct from `null`. Verify base-ui Dialog vs Popover vs custom portal for question modal (BuildDetailPopup.tsx:86-106 is the template).

### Blockers/Concerns

- SubagentStop may not fire on abnormal exit — terminal cleanup pass needed (carried from v2.3)
- Phase 52 shares surface area with April quick tasks (3yz/4hx/5lq) — regression risk is highest single LOC concern in v3.4. Grep checklist MUST appear in Phase 52 plan headers.
- Phase 49 touches `/ui/builds` merge code that Phase 43's reactive refresh depends on — verify `buildListVersion` still bumps on `complete` and `error`-with-outputs branches.

### Quick Tasks Completed

| # | Description | Date | Commit | Directory |
|---|-------------|------|--------|-----------|
| 260422-3yz | Fix mid-build question overlay being too small to show the full question | 2026-04-22 | d95f23b | [260422-3yz-fix-mid-build-question-overlay-being-too](./quick/260422-3yz-fix-mid-build-question-overlay-being-too/) |
| 260422-4hx | Replace BuildStatsCard with auto-return to builds list; add duration/tokens/model/cost to BuildDetailPopup | 2026-04-22 | 1c2c265 | [260422-4hx-replace-buildstatscard-with-auto-return-](./quick/260422-4hx-replace-buildstatscard-with-auto-return-/) |
| 260422-5lq | Running-state UX fixes: blurred preview below pipeline; ThemeCarousel click-dismiss; stop theme re-prompt | 2026-04-22 | 19d52a1 | [260422-5lq-running-state-ux-fixes-move-blurred-back](./quick/260422-5lq-running-state-ux-fixes-move-blurred-back/) |
| 260423-j35 | Remove Ninja built vs All toggle — ninja-only builds list | 2026-04-23 | e18b4f0 | [260423-j35-remove-ninja-built-vs-all-toggle-ninja-o](./quick/260423-j35-remove-ninja-built-vs-all-toggle-ninja-o/) |
| 260423-jqk | Theme details card above carousel + combined into one card | 2026-04-23 | b2ffb45 | [260423-jqk-theme-details-card-above-carousel-combin](./quick/260423-jqk-theme-details-card-above-carousel-combin/) |
| 260423-jzs | Import Dashboard from Splunk App modal + backend | 2026-04-23 | 98e8d50 | [260423-jzs-import-dashboard-from-splunk-app-modal-b](./quick/260423-jzs-import-dashboard-from-splunk-app-modal-b/) |
| 260423-knr | Fix dashboard links in build list that return 404 (use gateway splunk_url + /en-US/ prefix) | 2026-04-23 | 32fa391 | [260423-knr-fix-dashboard-links-in-build-list-that-r](./quick/260423-knr-fix-dashboard-links-in-build-list-that-r/) |
| 260423-lev | Add data source name charset validation rule (letters, numbers, spaces, dashes, underscores, periods) | 2026-04-23 | a67620e | [260423-lev-add-data-source-name-validation-rule-let](./quick/260423-lev-add-data-source-name-validation-rule-let/) |
| 260423-maw | Delete 18 filesystem-only orphans from Build List + reusable scripts/cleanup-build-orphans.py | 2026-04-23 | 057fedc | [260423-maw-delete-filesystem-only-orphans-from-buil](./quick/260423-maw-delete-filesystem-only-orphans-from-buil/) |
| 260423-nsu | Fix soft-delete: multi-location file cleanup + fs scanner skips soft-deleted stems + correct splunk_app_target | 2026-04-23 | 255335c | [260423-nsu-fix-soft-delete-remove-orphan-files-on-d](./quick/260423-nsu-fix-soft-delete-remove-orphan-files-on-d/) |
| 261222-hiw | Interactive "How Splunk Ninja works" page, README stills | 2026-12-22 | docs/how-it-works-page | [261222-hiw-interactive-how-it-works-page](./quick/261222-hiw-interactive-how-it-works-page/) |
| 261222-jap | Fix Usage page data source and ML alert route mismatches | 2026-12-22 | 44070e6 | [261222-jap-fix-usage-page-data-source-and-ml-alert-](./quick/261222-jap-fix-usage-page-data-source-and-ml-alert-/) |
| 261223-16o | Honor per-connection HEC return settings from the alert action | 2026-12-23 | aabf91f | [261223-16o-honor-per-connection-hec-return-settings](./quick/261223-16o-honor-per-connection-hec-return-settings/) |
| 261223-17s | Repair the stale agent-gateway test suite | 2026-12-23 | 7aa50ce | [261223-17s-repair-stale-agent-gateway-test-suite](./quick/261223-17s-repair-stale-agent-gateway-test-suite/) |
| 261231-prn | Pipeline runner, PM2 gateway service, honest progress UI, telemetry, demo | 2026-12-31 | feat/pipeline-runner | [261231-prn-pipeline-runner-service-telemetry-demo](./quick/261231-prn-pipeline-runner-service-telemetry-demo/) |

## Session Continuity

Last session: --stopped-at
Stopped at: Phase 53 context gathered
Resume file: --resume-file

**Planned Phase:** 53 (invert-gateway-splunk-connection-direction-gateway-initiated) — 5 plans — 2026-04-24T03:59:47.038Z
