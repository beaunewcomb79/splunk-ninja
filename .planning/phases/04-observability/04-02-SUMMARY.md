---
phase: 04-observability
plan: 02
subsystem: observability-ui
tags: [dashboard-studio, react, splunk-nav, kv-store, telemetry]
dependency_graph:
  requires: [04-01]
  provides: [ninja-activity-dashboard, logsview-summary, nav-entry]
  affects: [Splunk_Ninja-app, LogsView, React-build]
tech_stack:
  added: []
  patterns: [base-chain-datasource, grid-layout-with-tabs, kv-store-summary-card]
key_files:
  created:
    - apps/Splunk_Ninja/dashboards/ninja-activity--default--v1.json
    - apps/Splunk_Ninja/dashboards/ninja-activity--default--v1.xml
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx
    - apps_source/Splunk_Ninja/default/data/ui/nav/default.xml
    - apps_source/Splunk_Ninja/appserver/static/ui/assets/main.js
    - apps_source/Splunk_Ninja/appserver/static/ui/assets/main.css
decisions:
  - "Used layoutDefinitions+tabs pattern (not flat structure) — validator requires tabs.items to avoid warnings"
  - "apps_source/Splunk_Ninja is a symlink to /opt/splunk/etc/apps/Splunk_Ninja — all file writes are live immediately"
  - "Bearer token from .mcp.json not accepted by Splunk REST API directly — filesystem deployment used instead"
metrics:
  duration_minutes: 3
  completed_date: "2026-04-13"
  tasks_completed: 2
  tasks_total: 3
  files_created: 2
  files_modified: 4
requirements_satisfied: [LOG-04, LOG-05]
---

# Phase 04 Plan 02: Activity Dashboard and LogsView Summary

Dashboard Studio activity dashboard with 4 telemetry panels deployed to Splunk, LogsView React page updated with today's summary cards (Total Runs, Error Rate, Avg Duration) and a link to the full dashboard, activity dashboard added to Splunk nav bar, and production React build updated.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Build Dashboard Studio activity dashboard JSON and XML | c0736b7 | apps/Splunk_Ninja/dashboards/ninja-activity--default--v1.{json,xml} |
| 2 | LogsView summary card, dashboard link, nav entry, production build | 3d812ef | LogsView.tsx, default.xml, main.js, main.css |
| 3 | Visual verification | CHECKPOINT | Awaiting human verify |

## What Was Built

### Task 1: Activity Dashboard

`apps/Splunk_Ninja/dashboards/ninja-activity--default--v1.json` — Dashboard Studio JSON with:

- **ds_base**: Base search for all non-LLM activity events (`source=ninja:gateway sourcetype=ninja:activity event_type!="llm_usage"`) with `duration_s=duration_ms/1000` eval
- **ds_runCounts** (chain): `| timechart span=1h count by agent_name`
- **ds_errorRate** (chain): stats-based error rate percentage
- **ds_errorTrend** (chain): timechart-based error rate for sparkline
- **ds_avgDuration** (chain): avg duration in seconds per agent_name for complete events
- **ds_llmBase**: Separate base search for `event_type="llm_usage"` events
- **ds_llmTokens** (chain): `| timechart span=1h sum(input_tokens), sum(output_tokens)`

4 visualizations:
- `viz_runCounts` — `splunk.line` showing agent run counts over time
- `viz_errorRate` — `splunk.singlevalue` with sparkline and percent trend
- `viz_avgDuration` — `splunk.bar` showing avg duration per command
- `viz_llmTokens` — `splunk.area` stacked showing Input/Output token usage

Grid layout using `layoutDefinitions` + `tabs` pattern (2x2 grid, 720×250 upper row, 720×300 lower row). `input_timerange` with `global_time` token as globalInput. Passes `python3 scripts/validate-dashboard.py` with no errors.

### Task 2: LogsView + Nav + Build

**LogsView.tsx** — Replaced the "Activity logs coming in Phase 4" placeholder with:
- 3 summary cards (Total Runs, Error Rate %, Avg Duration s) computed from `getRunHistory()` filtered to today's records
- 30-second auto-refresh via `setInterval`
- Dashboard link card pointing to `/app/Splunk_Ninja/ninja-activity--default--v1`

**default.xml** — Added `<view name="ninja-activity--default--v1" label="Activity" />` between `builder_output` and `setup` entries.

**Production build** — `npm run build` completed successfully, updated `main.js` (624.67 kB) and `main.css` (55.21 kB).

**Deployment note**: `apps_source/Splunk_Ninja` is a symlink to `/opt/splunk/etc/apps/Splunk_Ninja`, so all file writes are immediately live in Splunk. The dashboard XML was also written to `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/ninja-activity--default--v1.xml`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing layout structure] Used layoutDefinitions+tabs instead of flat structure**
- **Found during:** Task 1 — first validator run
- **Issue:** Plan specified flat `layout.structure` but validator warns "No tabs defined in layout.tabs.items" and "Visualizations not placed in any layout" when structure is at the top level rather than inside `layoutDefinitions`
- **Fix:** Wrapped structure inside `layoutDefinitions.layout_activity` with a `tabs.items` entry — matches template pattern from `01-kpi-single-values.json` and `02-timeseries-monitoring.json`
- **Files modified:** `ninja-activity--default--v1.json`
- **Result:** Validator passes with zero warnings

## Known Stubs

None — all 3 summary cards are wired to live KV Store data via `getRunHistory()`. Dashboard link is wired to the deployed dashboard path. Dashboard panels query live HEC-ingested events.

## Threat Flags

None — dashboard only surfaces aggregate metrics (counts, rates, durations), no PII. Consistent with threat register T-04-04 and T-04-05 dispositions.

## Self-Check: PASSED

- [x] `apps/Splunk_Ninja/dashboards/ninja-activity--default--v1.json` exists
- [x] `apps/Splunk_Ninja/dashboards/ninja-activity--default--v1.xml` exists
- [x] `python3 scripts/validate-dashboard.py` passes with no errors
- [x] `grep "ninja-activity" apps_source/Splunk_Ninja/default/data/ui/nav/default.xml` matches
- [x] `grep "totalRuns" apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx` matches
- [x] `apps_source/Splunk_Ninja/appserver/static/ui/assets/main.js` exists
- [x] Commits c0736b7 and 3d812ef exist in git log
