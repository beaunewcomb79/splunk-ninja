---
phase: quick-261222-jap
plan: 01
type: execute
files_modified:
  - apps_source/Splunk_Ninja/bin/ninja_ml_alert.py
  - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
  - apps_source/Splunk_Ninja/ui-src/src/views/UsageView.tsx
  - apps_source/Splunk_Ninja/appserver/static/js/bundle.js
  - agent-gateway/tests/test_alert_action_routes.py
must_haves:
  truths:
    - "Usage totals come from KV Store ninja_dashboard_builds and do not need a gateway connection."
    - "Every route in the alert action's MODULE_ENDPOINTS exists in the gateway and dispatches to the module of the same name."
---

# Quick Task 261222-jap: Fix Usage page data source and ML alert route mismatches

## Findings

- Phase 53 (41af961) deleted GET/POST/DELETE `/ui/builds` from the gateway. UsageView still calls the
  GET and swallows the error, so totals stay at zero.
- `saveBuildRecord` and `deleteBuildRecord` in `splunk.ts` call the deleted POST and DELETE routes and
  have no callers. `saveBuildRecordWithGuard` and `deleteBuildDirect` replaced them.
- `getBuildRecords()` drops soft-deleted rows. Those rows are kept on purpose so cost history survives
  deletion (quick task 260423-nsu), so Usage needs an opt-in to include them.
- All `/hooks/*` routes accept the same `AlertPayload` and set `module` themselves. `/hooks/quality` and
  `/hooks/retrain` are the names in the design spec and slash commands, so the alert action changes and
  the gateway does not.

## Tasks

### Task 1: Align alert action routes
- files: `apps_source/Splunk_Ninja/bin/ninja_ml_alert.py`, `agent-gateway/tests/test_alert_action_routes.py`
- action: write a test that drives the alert script and posts what it sends to the real FastAPI app;
  point `data_quality` at `/hooks/quality` and `ml_lifecycle` at `/hooks/retrain`.
- verify: `cd agent-gateway && python -m pytest tests/test_alert_action_routes.py`
- done: all six modules return 202 and dispatch to the right module.

### Task 2: Read Usage from KV Store
- files: `splunk.ts`, `UsageView.tsx`, rebuilt `bundle.js`
- action: add an `includeDeleted` option to `getBuildRecords`, use it in UsageView, drop the gateway
  dependency, delete the two dead helpers, rebuild the committed bundle.
- verify: `npm run build`; load `/usage` in a browser with stubbed KV Store rows and no gateway.
- done: totals match the stubbed rows and no request goes to `/ui/builds`.
