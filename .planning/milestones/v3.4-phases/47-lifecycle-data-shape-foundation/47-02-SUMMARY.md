---
phase: 47-lifecycle-data-shape-foundation
plan: "02"
subsystem: ui-src (react frontend)
tags: [frontend, typescript, react, sse, data-shape, lifecycle, LIFE-01, LIFE-02]
requirements: [LIFE-01, LIFE-02]
dependency_graph:
  requires:
    - Plan 47-01 (gateway BuildRecord + save_build read-modify-write guard + get_builds shape)
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts (existing BuildRecord interface + saveBuildRecord helper)
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts (existing `complete` SSE handler + BLD-06 auto-save block)
  provides:
    - BuildRecord.created_at?: string — optional ISO-8601 field on the TypeScript interface
    - BuildRecord.updated_at?: string — optional ISO-8601 field on the TypeScript interface
    - useWorkflowSSE 'complete' handler POSTs created_at + updated_at from a single hoisted `nowIso` constant
  affects:
    - POST /ui/builds request body (adds created_at, updated_at — gateway consumes these per Plan 01 contract)
    - Downstream UI consumers (BuildsSection.tsx, BuildDetailPopup.tsx) — type-compatible via optional fields, no code changes needed
tech-stack:
  added: []
  patterns:
    - Optional interface field ("?:") for backward-compat with legacy KV rows surfacing without the new fields
    - Single hoisted ISO-8601 constant reused across related timestamp fields so all three carry the exact same string on first POST
    - Frontend stamps unconditionally; gateway read-modify-write is single source of truth (Pitfall 3 mitigation)
key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
decisions:
  - Both new interface fields are optional (`?:`) — legacy KV rows may load without them (pre-Plan 01 records) and BuildsSection/BuildDetailPopup must not crash on undefined
  - Single `const nowIso` hoist inside the `if (jsonFile)` branch — not hoisted higher, since it is only needed inside that narrow code path
  - Same nowIso used for timestamp + created_at + updated_at on first POST — gateway's `save_build` resolves the semantic difference (preserve vs bump) on the server side (Plan 01 Task 2)
  - Do NOT touch the `error` handler's `saveRunHistory` or `bumpBuildListVersion()` — Phase 43 reactive-refresh contract (Pitfall 7) unchanged
  - Do NOT modify `saveRunHistory.started_at` fields that still use inline `new Date().toISOString()` — those belong to the separate ninja_workflow_runs KV collection, not ninja_dashboard_builds
metrics:
  duration: 2m 4s
  completed: "2026-04-23T00:53:01Z"
  tasks: 2
  files_modified: 2
---

# Phase 47 Plan 02: Lifecycle Data-Shape Foundation (Frontend Half) Summary

Populate freshly-stamped `created_at` and `updated_at` on every `POST /ui/builds` request body from the React SSE hook, and expose both as optional fields on the TypeScript `BuildRecord` interface — closing Roadmap Success Criterion 4 ("`useWorkflowSSE` includes a freshly-stamped created_at in the POST on every build completion") and completing the frontend half of LIFE-01/LIFE-02 started by Plan 01.

## What Shipped

### 1. `BuildRecord` TypeScript interface — two optional ISO-8601 fields (Task 1)

**Location:** `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts:123-144`

```typescript
export interface BuildRecord {
  hash_id: string
  dashboard_name: string
  view_name?: string        // Splunk view name (may differ from dashboard_name)
  version: string
  theme: string
  timestamp: string
  created_at?: string       // ISO-8601 — first-seen; preserved across rebuild upserts by gateway (LIFE-01)
  updated_at?: string       // ISO-8601 — last modified; bumped on every upsert (LIFE-02)
  project: string
  ...
}
```

- Both fields are optional (`?:`) to stay type-compatible with legacy KV rows that surface with either field absent after JSON parse (pre-Plan 01 writes).
- Placement immediately after `timestamp: string` mirrors the Python `BuildRecord` in `agent-gateway/src/ui/router.py` (Plan 01 Task 1).
- `saveBuildRecord` function body is unchanged — the interface change alone is enough for the hook's object literal to type-check with the new fields.

### 2. `useWorkflowSSE` 'complete' handler — single hoisted nowIso + 3 timestamp fields (Task 2)

**Location:** `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts:275-333` (the `case 'complete':` block, specifically the BLD-06 auto-save sub-block at ~L297-331 after the edit)

Changes:

- Added a 6-line `// LIFE-01/LIFE-02: ...` comment above the `BLD-06:` block citing Pitfall 3 and explaining why the frontend does not try to detect rebuild-vs-first-build.
- Hoisted `const nowIso = new Date().toISOString()` inside the `if (jsonFile) { ... }` branch, immediately before the `saveBuildRecord(...)` call.
- `timestamp: new Date().toISOString()` → `timestamp: nowIso`
- New field `created_at: nowIso` — gateway preserves earliest on UPDATE (LIFE-01).
- New field `updated_at: nowIso` — gateway bumps on every write (LIFE-02).

**Contract with the gateway (Plan 01):**

On first build (INSERT path, new hash_id): frontend sends `timestamp == created_at == updated_at == nowIso`. Gateway persists all three.

On rebuild (UPDATE path, existing hash_id): frontend still sends the same three equal values. Gateway's `save_build` pre-write GET sees the existing record, resolves `created_at = existing.created_at` (preserved), and uses `body.updated_at = nowIso` for the bump. Net effect: persisted `created_at != updated_at` after a rebuild.

## Commits

| Task | Hash      | Message                                                              |
| ---- | --------- | -------------------------------------------------------------------- |
| 1    | `257778d` | feat(47-02): add created_at/updated_at to BuildRecord interface      |
| 2    | `8e64ad7` | feat(47-02): populate created_at/updated_at in saveBuildRecord POST  |

## Verification Results

All plan verification checks passed:

| Check                                                                                       | Expected    | Result |
| ------------------------------------------------------------------------------------------- | ----------- | ------ |
| `grep -c 'created_at?: string' src/lib/splunk.ts`                                           | == 1        | 1      |
| `grep -c 'updated_at?: string' src/lib/splunk.ts`                                           | == 1        | 1      |
| `grep -c 'LIFE-01' src/lib/splunk.ts`                                                       | == 1        | 1      |
| `grep -c 'LIFE-02' src/lib/splunk.ts`                                                       | == 1        | 1      |
| `grep -c 'hash_id: string' src/lib/splunk.ts` (preservation)                                | >= 1        | 1      |
| `grep -c 'timestamp: string' src/lib/splunk.ts` (preservation)                              | >= 1        | 1      |
| `grep -c 'final_prompt?: string' src/lib/splunk.ts` (preservation)                          | >= 1        | 1      |
| `grep -c 'export async function saveBuildRecord' src/lib/splunk.ts`                         | == 1        | 1      |
| `grep -c 'const nowIso = new Date().toISOString()' src/hooks/useWorkflowSSE.ts`             | == 1        | 1      |
| `grep -c 'timestamp: nowIso' src/hooks/useWorkflowSSE.ts`                                   | == 1        | 1      |
| `grep -c 'created_at: nowIso' src/hooks/useWorkflowSSE.ts`                                  | == 1        | 1      |
| `grep -c 'updated_at: nowIso' src/hooks/useWorkflowSSE.ts`                                  | == 1        | 1      |
| `grep -c 'LIFE-01' src/hooks/useWorkflowSSE.ts`                                             | >= 1        | 2      |
| `grep -c 'LIFE-02' src/hooks/useWorkflowSSE.ts`                                             | >= 1        | 2      |
| `grep -c 'Pitfall 3' src/hooks/useWorkflowSSE.ts`                                           | >= 1        | 1      |
| `grep -c 'bumpBuildListVersion()' src/hooks/useWorkflowSSE.ts` (Pitfall 7 preservation)     | >= 2        | 2      |
| `grep -c 'saveRunHistory({' src/hooks/useWorkflowSSE.ts` (no accidental removal)            | == 2        | 2      |
| `npx tsc --noEmit` (clean build)                                                            | exit 0      | exit 0 |

## End-to-End Integration Smoke Test (deferred)

The plan's `<verification>` defines an integration smoke that requires a live gateway + UI bundle rebuild:

1. Restart gateway with Plan 47-01 changes deployed.
2. Rebuild the UI bundle (`cd apps_source/Splunk_Ninja/ui-src && npm run build`; bump Splunk `_bump` per CLAUDE.md).
3. Run a live build via `/dash:studio:create`.
4. Inspect the POST body to `/ui/builds` — should contain `created_at`, `updated_at`, and `timestamp` all equal to the same ISO-8601 string.
5. Check `GET /ui/builds` — the new row has `created_at` and `updated_at` populated with ISO-8601 strings.
6. Rebuild the SAME build (same name/theme → same hash_id). Inspect `GET /ui/builds` — `created_at` matches the FIRST build's timestamp; `updated_at` matches the SECOND build's timestamp.

**Status:** Not run in this plan (requires live gateway + bundle rebuild + Splunk deploy). Will be exercised in a follow-up deploy session, or by real `/dash:studio:create` flows in Phase 48+.

## Deviations from Plan

**Minor: plan verification check `new Date().toISOString() == 1` overconstrained.**

- **Found during:** Task 2 verification.
- **Issue:** Plan's acceptance criterion says `grep -c 'new Date().toISOString()' apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts == 1` with the annotation "only the hoisted one remains; the inline usage is replaced." But the `complete` case's `saveRunHistory` at the pre-existing L293 and the `error` case's `saveRunHistory` at the pre-existing L351 both independently use `new Date().toISOString()` for their `started_at` field. Those records go to a separate KV Store collection (`ninja_workflow_runs`, not `ninja_dashboard_builds`) and are out of scope for Phase 47. The plan's ACTION block only shows the `saveBuildRecord` block being modified, and the behavior section scopes the change to the BLD-06 POST body.
- **Resolution:** Followed the plan's ACTION (most specific guidance). Post-edit count is 3: the hoisted `nowIso` + the two unrelated `saveRunHistory.started_at` usages.
- **Impact:** None — functional criteria all pass. `saveRunHistory` timestamping is unrelated to LIFE-01/LIFE-02 and was not touched.
- **Classification:** Plan verification count mismatch (same class as Plan 01's `needs_deploy` discrepancy documented in 47-01-SUMMARY.md). No code-level Rule 1/2/3 fix required.

## Known Stubs

None. Both new fields on the interface are wired to real ISO-8601 values populated from `Date().toISOString()`. No placeholder/hardcoded empty values introduced.

## Threat Flags

None. Changes are:
- Two optional fields on an existing TypeScript interface — structurally additive, no new trust boundary.
- Two populated fields in the body of an existing authenticated POST (`saveBuildRecord` adds `Authorization: Bearer <token>` already — unchanged). No new network endpoints, file access, or auth paths introduced.

## Self-Check: PASSED

- Files claimed modified exist and contain the documented changes:
  - `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — FOUND (BuildRecord at L123, new fields L130-131)
  - `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — FOUND (nowIso hoist + 3 timestamp fields in BLD-06 block of the `complete` case)
- Commits claimed exist in `git log`:
  - `257778d` — FOUND (feat(47-02): add created_at/updated_at to BuildRecord interface)
  - `8e64ad7` — FOUND (feat(47-02): populate created_at/updated_at in saveBuildRecord POST)
- TypeScript compile: `cd apps_source/Splunk_Ninja/ui-src && ./node_modules/.bin/tsc --noEmit` → exit 0, zero errors
- SUMMARY.md location: `.planning/phases/47-lifecycle-data-shape-foundation/47-02-SUMMARY.md` — written
