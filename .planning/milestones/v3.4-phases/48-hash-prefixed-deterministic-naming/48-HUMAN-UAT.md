---
status: partial
phase: 48-hash-prefixed-deterministic-naming
source: [48-VERIFICATION.md]
started: 2026-04-23T00:00:00Z
updated: 2026-04-23T00:00:00Z
---

## Current Test

[awaiting human testing — deferred to end of autonomous run]

## Tests

### 1. KV collision rejection round-trip
expected: Double-POST `/ui/builds` with same `hash_id` but different `(name, theme, project)` identity triple. Second POST returns HTTP 409 with `detail.error == "hash_id_identity_mismatch"`. Third POST with same-identity (matching existing row) is accepted and inherits the original `created_at` (Phase 47 guard intact).
result: [pending]

### 2. Hash-injection wires through /ui/run
expected: POST `/ui/run` with `command="dash:studio:create"` and `arguments=["--prompt", "x"]`. Observe the enriched session arguments (via gateway logs or session kwargs) now carry `--hash <8-hex>` and `--name <derived>`. Re-posting the same command/arguments produces the same hash (deterministic).
result: [pending]

### 3. End-to-end Create wizard flow
expected: Trigger Create wizard for a dashboard with a known name/theme/project. Verify: (a) deployed XML on disk is `<name>--<theme>--v<N>--<hash8>.xml` where hash8 is 8 lowercase hex; (b) Builds list label column shows clean `<name>` with no hash suffix (LIFE-04 SC-4); (c) Splunk view URL + KV `hash_id` both include the same 8-hex hash; (d) rebuilding same name+theme+project inherits `created_at` from the first build (Phase 47 × Phase 48 integration).
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
