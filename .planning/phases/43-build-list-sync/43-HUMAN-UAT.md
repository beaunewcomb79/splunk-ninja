---
status: partial
phase: 43-build-list-sync
source: [43-VERIFICATION.md]
started: 2026-04-17T05:00:00Z
updated: 2026-04-17T05:00:00Z
---

## Current Test

[awaiting human testing]

## Tests

### 1. Browser 2-second reactive refresh
expected: After a successful `/dash:studio:create` build completes in the Splunk Ninja UI, the Dashboards page shows the new build row within 2 seconds with no manual page reload. The counter bump from `completeSession` or `deploy_complete` triggers `BuildsSection`'s `useEffect` refetch.
result: [pending]

### 2. Pitfall 7 error-with-outputs path
expected: Trigger a build that fails partway but produces at least one XML artifact. The Dashboards page still refreshes and shows the partial row because `useWorkflowSSE.ts`'s `error` case bumps `buildListVersion` when `event.output_files.length > 0`.
result: [pending]

### 3. Freshly deployed view reachability
expected: After the build pipeline completes, navigating to `http://<splunk>:8000/app/Splunk_Ninja/<new-view-name>` loads the dashboard (no 404). Confirms `sudo chown root:splunk` + `sudo chmod 644` + `/data/ui/views/_reload` in `_auto_deploy_to_splunk` actually make the view browser-accessible without a gateway or Splunk restart.
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
