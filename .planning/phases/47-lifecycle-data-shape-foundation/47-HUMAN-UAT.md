---
status: partial
phase: 47-lifecycle-data-shape-foundation
source: [47-VERIFICATION.md]
started: 2026-04-23T00:00:00Z
updated: 2026-04-23T00:00:00Z
---

## Current Test

[awaiting human testing — deferred to end of autonomous run]

## Tests

### 1. Double-POST integration: preserve earliest created_at
expected: POST `/ui/builds` with `hash_id=TEST47` + `created_at=2026-01-01T00:00:00Z`; then POST same `hash_id` with `created_at=2026-04-23T00:00:00Z`; GET `/ui/builds` and inspect TEST47 row. `created_at == 2026-01-01T00:00:00Z` (preserved by read-modify-write guard); `updated_at == 2026-04-23T00:00:00Z` (bumped). First response has `path: insert`; second has `path: update`.
result: [pending]

### 2. End-to-end rebuild: stable Created date in Build Detail popup
expected: Build a dashboard once via `/dash:studio:create`, note Build Detail popup "Created". Rebuild the SAME dashboard (same name+theme+project → same hash_id); open Build Detail popup again. "Created" matches the FIRST build's timestamp (tooltip does not silently jump forward); "Updated" matches the SECOND build's timestamp. Both fields are distinct ISO-8601 strings.
result: [pending]

## Summary

total: 2
passed: 0
issues: 0
pending: 2
skipped: 0
blocked: 0

## Gaps
