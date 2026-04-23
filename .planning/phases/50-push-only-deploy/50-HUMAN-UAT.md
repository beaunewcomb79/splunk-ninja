---
status: partial
phase: 50-push-only-deploy
source: [50-VERIFICATION.md]
started: 2026-04-23T00:00:00Z
updated: 2026-04-23T00:00:00Z
---

## Current Test

[awaiting human testing — deferred to end of autonomous run]

## Tests

### 1. Cold-boot HEC log scrub (ROADMAP SC 1)
expected: Restart the gateway (`docker compose restart` or `systemctl restart ninja-gateway` or equivalent). Query HEC: `search _startup_sync | head 20`. Result: zero XML-deploy events. Single structured log line `Startup sync: N lookups deployed` appears.
result: [pending]

### 2. Live build perm repair (ROADMAP SC 4)
expected: Trigger `/dash:studio:create` through the UI for a test dashboard. When the build completes: `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/<view>.xml` shows `root:splunk 644`. Gateway HEC log shows one `views/_reload` POST after the REST upsert.
result: [pending]

### 3. "View in Splunk" link still works (ROADMAP SC 5 — Phase 43 SYNC-01/02/03 contract)
expected: In DevTools Network tab during a live build, inspect the SSE `complete` event payload — `deploy_url` field populates with full URL. In the Build Detail popup, "View in Splunk" link is present and clicking it navigates to `/en-US/app/Splunk_Ninja/<view>` where the dashboard renders.
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
