---
status: partial
phase: 51-cost-column-post-ui-projects
source: [51-VERIFICATION.md]
started: 2026-04-23T00:00:00Z
updated: 2026-04-23T00:00:00Z
---

## Current Test

[awaiting human testing — deferred to end of autonomous run]

## Tests

### 1. Cost column visually between Date and Project
expected: In rendered Splunk Web DOM, the Cost column header appears immediately after Date and immediately before Project. Column order, left to right: Status, Name, Theme, Date, Cost, Project, …
result: [pending]

### 2. Null vs zero visually distinct
expected: Rows with `cost_usd: null` render a muted em dash `—` (lower-contrast text). Rows with `cost_usd: 0` render `$0.00` at full contrast. The two states are visibly different.
result: [pending]

### 3. Sort icon + null-row placement on double-click
expected: Click Cost header → sorts asc (low cost first, null rows at end). Click again → sorts desc (high cost first, null rows STILL at end). Sort icon chevron flips direction on each click.
result: [pending]

### 4. End-to-end POST /ui/projects with live gateway
expected: `curl -H "Authorization: Bearer $GATEWAY_TOKEN" -d '{"name":"test-proj"}' https://.../ui/projects` returns 200 and creates `projects/test-proj/{dashboards,themes,lookups,plans}/` on disk. Repeat returns 409. `curl` without Bearer returns 401.
result: [pending]

### 5. Adversarial names end-to-end (live gateway)
expected: Using live gateway with adversarial inputs (`{"name":"../foo"}`, `{"name":"/etc/passwd"}`, `{"name":""}`, `{"name":"Foo"}`, etc.) → all return HTTP 400 (never 500). No mkdir fires outside `projects/` root.
result: [pending]

## Summary

total: 5
passed: 0
issues: 0
pending: 5
skipped: 0
blocked: 0

## Gaps
