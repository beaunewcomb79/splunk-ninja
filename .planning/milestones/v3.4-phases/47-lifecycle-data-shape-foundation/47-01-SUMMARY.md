---
phase: 47-lifecycle-data-shape-foundation
plan: "01"
subsystem: agent-gateway/ui
tags: [backend, pydantic, kv-store, data-shape, lifecycle, LIFE-01, LIFE-02]
requirements: [LIFE-01, LIFE-02]
dependency_graph:
  requires:
    - agent-gateway/src/ui/router.py (existing BuildRecord + save_build + get_builds)
    - Splunk KV Store ninja_dashboard_builds collection
  provides:
    - BuildRecord.created_at (ISO-8601, first-seen, preserved across rebuild upserts)
    - BuildRecord.updated_at (ISO-8601, last-modified, bumped every POST)
    - save_build read-modify-write guard (pre-write GET + carry-forward)
    - get_builds response shape with created_at + updated_at per row
    - Non-destructive in-memory backfill for legacy KV records
  affects:
    - POST /ui/builds response (adds `path: insert|update`, `created_at`, `updated_at`)
    - GET /ui/builds response (adds `created_at`, `updated_at` keys on every row)
    - Downstream consumers: BuildsSection.tsx, BuildDetailPopup.tsx (Phase 47-02 territory)
tech-stack:
  added: []
  patterns:
    - Pydantic v2 plain-annotation defaults (`str = ""`) — matches existing router.py convention
    - Read-modify-write upsert guard on KV Store `_key` endpoints
    - Non-destructive in-band migration (backfill on read; persist on next write)
key-files:
  created: []
  modified:
    - agent-gateway/src/ui/router.py
decisions:
  - Plain `str = ""` annotations (not Pydantic Field) — matches existing BuildRecord style; avoids adding Field import
  - Pre-write GET uses per-record `_key` URL (GET /collections/data/{coll}/{key}) — 404 = INSERT path, 200 = UPDATE path
  - Fail-closed on GET error: log warning, proceed with body values (preservation best-effort, no hard failure)
  - Priority chain for created_at: existing.created_at > existing.timestamp (legacy) > body.created_at > body.timestamp > server clock
  - Registry-only rows (no KV record) get `created_at: null` / `updated_at: null` — never inherit view.updated (Pitfall 4)
  - In-memory backfill is non-destructive during GET; persistence happens opportunistically on next save_build POST
metrics:
  duration: 4m 40s
  completed: "2026-04-23T00:47:08Z"
  tasks: 3
  files_modified: 1
---

# Phase 47 Plan 01: Lifecycle Data-Shape Foundation — BuildRecord created_at/updated_at Summary

Persist stable first-seen `created_at` and mutable `updated_at` timestamps on ninja dashboard build records with a read-modify-write upsert guard that survives rebuilds, reloads, and legacy records lacking the new fields — closing Pitfalls 3 (upsert wipe) and 4 (Splunk `updated` is not a creation date).

## What Shipped

### 1. `BuildRecord` model — two new ISO-8601 fields (Task 1)

**Location:** `agent-gateway/src/ui/router.py:93-112`

```python
class BuildRecord(BaseModel):
    ...
    timestamp: str            # ISO 8601 string (legacy — sort key / last-build time)
    created_at: str = ""      # ISO 8601 — first-seen; preserved across rebuild upserts (LIFE-01)
    updated_at: str = ""      # ISO 8601 — last modified; bumped on every upsert (LIFE-02)
    ...
```

- Both default to empty string so existing POST bodies (pre-v3.4 clients) still validate.
- Plain annotations match the rest of the file — no Pydantic `Field` import added.
- Model instantiates cleanly both with and without the new fields (verified via isolated Pydantic exec test).

### 2. `save_build` read-modify-write guard (Task 2)

**Location:** `agent-gateway/src/ui/router.py:789-901`

Full rewrite of the handler body with a four-step flow:

1. **Pre-write GET** by `_key` against `/collections/data/ninja_dashboard_builds/{hash_id}`. 200 = existing record (UPDATE path), 404 = new record (INSERT path), 5xx / network error = fail-closed (log warning, proceed with body values).
2. **Compute `created_at`** with priority chain: `existing.created_at` > `existing.timestamp` (legacy migration) > `body.created_at` > `body.timestamp` > server clock (`datetime.now(timezone.utc).isoformat()`).
3. **Compute `updated_at`**: `body.updated_at` > `body.timestamp` > server clock — always bumped.
4. **POST merged record** (collection-level URL, overrides both timestamps in the record dict so Splunk's full-document upsert uses the resolved values).

**Response shape change:**
```json
{"status": "saved", "hash_id": "abc12345", "path": "update", "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-04-23T00:00:00Z"}
```

New keys: `path` (observability hint), `created_at`, `updated_at`.

### 3. `get_builds` response shape + in-memory backfill (Task 3)

**Location:** `agent-gateway/src/ui/router.py` — two modifications inside `get_builds`:

- **Backfill loop (L686-697):** After fetching KV records, populate `r["created_at"]` and `r["updated_at"]` from `r["timestamp"]` when absent — in-memory only, no write to KV. Persistence happens on next `save_build` POST via the carry-forward logic from Task 2.
- **Results shape (L775-779):** Every per-view result dict now carries `"created_at"` and `"updated_at"` keys. KV-enriched rows get populated values (with backfill); registry-only rows get `null`. Splunk view `updated` is NEVER used as a creation-date fallback (Pitfall 4 mitigation).

**Sort order unchanged** — `results.sort(key=..., reverse=True)` still drives on `timestamp`.

## Commits

| Task | Hash      | Message                                                                                |
| ---- | --------- | -------------------------------------------------------------------------------------- |
| 1    | `5267c93` | feat(47-01): add created_at/updated_at fields to BuildRecord model                     |
| 2    | `7ed0301` | feat(47-01): add read-modify-write guard to save_build (preserve created_at)           |
| 3    | `149931f` | feat(47-01): emit created_at/updated_at in get_builds; backfill legacy rows            |

## Verification Results

All plan verification checks passed:

| Check                                                                                   | Result |
| --------------------------------------------------------------------------------------- | ------ |
| Syntax (`python3.11 ast.parse`)                                                         | OK     |
| `grep -c 'created_at: str = ""'` (expect 1)                                             | 1      |
| `grep -c 'updated_at: str = ""'` (expect 1)                                             | 1      |
| `grep -c 'pre-write GET'` (expect ≥1)                                                   | 3      |
| `grep -c 'existing\.get("created_at")'` (expect ≥1)                                     | 1      |
| `grep -c 'resolved_created_at'` (expect ≥1)                                             | 3      |
| `grep -c 'resolved_updated_at'` (expect ≥1)                                             | 3      |
| `grep -c 'datetime.now(timezone.utc).isoformat()'` (expect ≥1)                          | 1      |
| `grep -c 'Pitfall 3'` (expect ≥1)                                                       | 3      |
| `grep -c '"path": path_hint'` (expect ≥1)                                               | 1      |
| `grep -c 'ninja.ui.router'` (expect ≥1)                                                 | 1      |
| `grep -c '"created_at": kv.get("created_at") or None'` (expect == 1)                    | 1      |
| `grep -c '"updated_at": kv.get("updated_at") or None'` (expect == 1)                    | 1      |
| `grep -c 'In-memory backfill'` (expect == 1)                                            | 1      |
| `grep -c 'r\["created_at"\] = r.get("timestamp", "")'` (expect == 1)                    | 1      |
| `grep -c 'Pitfall 4'` (expect ≥1)                                                       | 1      |
| `grep -c 'LIFE-01'` (expect ≥2)                                                         | 3      |
| `grep -c 'LIFE-02'` (expect ≥2)                                                         | 3      |
| Sort order preserved                                                                    | 1      |
| `grep -c '"needs_deploy": view.get("needs_deploy", False)'` (expect == 1)               | 1      |
| `grep -c 'Depends(_verify_ui_token)'` (expect ≥10)                                      | 14     |
| `@ui_router.post("/builds"` (expect == 1)                                               | 1      |
| `@ui_router.get("/builds"` (expect == 1)                                                | 1      |

**Model instantiation test (isolated Pydantic exec):**

- Legacy shape (no `created_at` / `updated_at` in body): defaults to empty strings — PASS
- New shape (both fields provided): preserves provided values — PASS

## Double-POST Integration Smoke Test (deferred)

The plan's `<verification>` defines a runtime test for the double-POST scenario:

1. POST `/ui/builds` with `hash_id=TEST47, created_at=2026-01-01T00:00:00Z, timestamp=2026-01-01T00:00:00Z` → expect `path: insert`
2. POST `/ui/builds` with same `hash_id=TEST47, created_at=2026-04-23T00:00:00Z, timestamp=2026-04-23T00:00:00Z` → expect `path: update`
3. GET `/ui/builds` → row `TEST47` has `created_at == "2026-01-01T00:00:00Z"` (preserved) and `updated_at == "2026-04-23T00:00:00Z"` (bumped)

**Status:** Not run in this plan (requires a live gateway + KV Store). Will be exercised by Plan 47-02's frontend send-path wiring (the `useWorkflowSSE.ts` augmentation), and via real build flows in Phase 48+.

## Deviations from Plan

**Minor: plan verification check #13 overcounted `needs_deploy` references.**

- **Found during:** Task 3 verification
- **Issue:** Plan's final verification table said `grep -c 'needs_deploy' agent-gateway/src/ui/router.py # >= 4 (existing code)` — but the existing code only had 2 `needs_deploy` references (one in the filesystem-fallback insert at L726, one in the `results.append` dict at L780).
- **Resolution:** The stricter per-location check (`"needs_deploy": view.get("needs_deploy", False)` == 1 at the `results.append` site) passed. My changes did not modify the `needs_deploy` count or semantics. This is a plan-verification count mismatch, not a regression.
- **Impact:** None — filesystem-fallback logic and the results-shape `needs_deploy` flag are both intact.
- **Classification:** Plan documentation discrepancy, not a Rule 1/2/3 fix. No code change required.

## Known Stubs

None. All new fields are backed by real KV Store read/write paths; all new response keys are derived from real record data (or explicit `None` for rows without KV backing, which is documented behavior per SC-2 in the roadmap).

## Threat Flags

None. Changes are additive fields on an existing authenticated endpoint (`Depends(_verify_ui_token)` preserved throughout — count unchanged at 14). No new network endpoints, file access, or auth paths introduced.

## Self-Check: PASSED

- Files claimed modified exist and contain the documented changes:
  - `agent-gateway/src/ui/router.py` — FOUND (class BuildRecord at L93, save_build at L789, get_builds at L602)
- Commits claimed exist in `git log`:
  - `5267c93` — FOUND (feat(47-01): add created_at/updated_at fields)
  - `7ed0301` — FOUND (feat(47-01): add read-modify-write guard to save_build)
  - `149931f` — FOUND (feat(47-01): emit created_at/updated_at in get_builds)
- SUMMARY.md location: `.planning/phases/47-lifecycle-data-shape-foundation/47-01-SUMMARY.md` — written
