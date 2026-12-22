---
phase: quick-261222-jap
plan: 01
status: complete
tags: [bug-fix, usage, kv-store, alert-action, gateway-routes]
key_files_modified:
  - apps_source/Splunk_Ninja/bin/ninja_ml_alert.py
  - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
  - apps_source/Splunk_Ninja/ui-src/src/views/UsageView.tsx
  - apps_source/Splunk_Ninja/appserver/static/js/bundle.js
key_files_created:
  - agent-gateway/tests/test_alert_action_routes.py
commits:
  - hash: e72b9ab
    type: fix
    task: "Task 2: Usage totals from KV Store"
  - hash: 44070e6
    type: fix
    task: "Task 1: alert action routes"
completed_date: 2026-12-22
---

# Quick Task 261222-jap: Fix Usage Page Data Source and ML Alert Route Mismatches

## Changes

- **Usage page:** reads `ninja_dashboard_builds` through `getBuildRecords({ includeDeleted: true })`
  and no longer needs a gateway connection. The Dashboards list still hides deleted builds.
- **Dead code:** removed `saveBuildRecord` and `deleteBuildRecord` from `splunk.ts`.
- **Alert action:** `data_quality` posts to `/hooks/quality` and `ml_lifecycle` to `/hooks/retrain`.
  The gateway is unchanged; every hook route takes the same `AlertPayload`.

## Verification

- New route test: 2 of 7 cases failed with 404 before the fix, all 7 pass after.
- `npm run build` passes. The committed bundle was reproducible before the change, so its diff is only this work.
- Headless browser with stubbed KV Store rows and no gateway: old bundle shows zeros, new bundle shows
  the right totals, including a deleted build.
- Full gateway suite: 137 failures and 5 errors both before and after, the same tests each time.
  Passes went from 257 to 264.
- Not checked against a live Splunk instance or a running gateway.

## Out of scope, found on the way

- The 137 failures and 5 errors above are stale tests that predate this task.
- The alert action sends the HEC return path as `hec`, but `AlertPayload` names it `hec_config`, so the
  gateway drops it. Nothing in the gateway reads `hec_config` either.
- `scripts/cleanup-build-orphans.py` still calls the deleted `GET /ui/builds`, and
  `docs/architecture.md` still shows that call.
- `getBuildRecords` reads at most 500 records, so Usage would undercount past that.
