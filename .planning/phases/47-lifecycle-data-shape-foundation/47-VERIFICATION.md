---
phase: 47-lifecycle-data-shape-foundation
verified: 2026-04-22T00:00:00Z
status: human_needed
score: 5/5 automated must-haves verified (2 runtime truths require live gateway)
human_verification:
  - test: "Double-POST integration: POST /ui/builds with hash_id=TEST47 + created_at=2026-01-01T00:00:00Z; then POST same hash_id with created_at=2026-04-23T00:00:00Z; GET /ui/builds and inspect the TEST47 row"
    expected: "created_at == 2026-01-01T00:00:00Z (preserved by read-modify-write guard); updated_at == 2026-04-23T00:00:00Z (bumped). First response has path: insert; second has path: update."
    why_human: "Requires a live FastAPI gateway bound to Splunk KV Store + reachable HTTPS client. Cannot be exercised by static AST/grep checks — needs Splunk REST API round-trip."
  - test: "End-to-end rebuild via /dash:studio:create: build a dashboard once, note Build Detail popup 'Created'; rebuild the SAME dashboard (same name+theme+project → same hash_id); open Build Detail popup again"
    expected: "'Created' matches the FIRST build's timestamp (tooltip does not silently jump forward); 'Updated' matches the SECOND build's timestamp. Both fields are distinct ISO-8601 strings."
    why_human: "Roadmap Success Criterion 1 — this is the user-observable behavior the phase goal describes ('the created 3 weeks ago tooltip never silently jumps forward'). Requires UI bundle rebuild, Splunk _bump, live build run, and human inspection of the rendered popup."
---

# Phase 47: Lifecycle Data-Shape Foundation Verification Report

**Phase Goal:** Ninja builds carry stable, first-seen creation dates in KV Store that survive rebuilds, reloads, and Splunk view registry churn — the "created 3 weeks ago" tooltip never silently jumps forward.

**Verified:** 2026-04-22
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

Must-haves merged from ROADMAP Success Criteria + PLAN 01 frontmatter + PLAN 02 frontmatter. Roadmap SCs 1, 2, 3, 4 covered; plan-specific truths add model-level + TS interface detail.

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | After rebuilding a dashboard twice in the same day, the Build Detail popup's 'Created' matches the first build's date; 'Updated' matches the second build's date — `created_at` preserved, `updated_at` bumped (Roadmap SC 1) | ? UNCERTAIN | All supporting code wired (save_build read-modify-write guard at router.py L789-901; useWorkflowSSE stamps both fields at L316-317). Simulated locally with mock records: existing.created_at=2026-01-01 preserved, body.updated_at=2026-04-23 wins. User-visible behavior requires live build run. |
| 2 | `GET /ui/builds` returns `created_at` and `updated_at` as distinct ISO-8601 fields on every ninja-owned row (rows with hash_id); legacy rows without KV records may have null values (Roadmap SC 2) | ✓ VERIFIED | router.py L766-767: `"created_at": kv.get("created_at") or None, "updated_at": kv.get("updated_at") or None` — always emitted; in-memory backfill at L691-694 promotes legacy `timestamp` to `created_at`/`updated_at` for KV rows missing them; registry-only rows correctly get `None` (Pitfall 4 mitigation). |
| 3 | POSTing the same hash_id to /ui/builds twice with different created_at values in body does NOT overwrite the first value — gateway's read-modify-write guard preserves earliest created_at (Roadmap SC 3) | ? UNCERTAIN | save_build logic at router.py L858-863 correctly prioritizes `existing.created_at` over `body.created_at` (verified via local Python simulation with mock dicts). Actual KV Store round-trip requires live gateway. |
| 4 | useWorkflowSSE includes freshly-stamped created_at (ISO-8601) in the record POSTed to /ui/builds on every build completion (Roadmap SC 4) | ✓ VERIFIED | useWorkflowSSE.ts L308 hoists `const nowIso = new Date().toISOString()`; L315-317 reuse it for `timestamp`, `created_at`, and `updated_at` in the `saveBuildRecord({...})` object literal inside the `complete` SSE handler. |
| 5 | BuildRecord Pydantic v2 model exposes created_at and updated_at fields with default empty-string values so existing callers remain valid (Plan 01 must-have) | ✓ VERIFIED | router.py L101-102: `created_at: str = ""` and `updated_at: str = ""`. Python 3.11 simulation confirms: legacy body (no new fields) → `r.created_at == ''` OK; v3.4 body → `r2.created_at == '2026-01-01T00:00:00Z'` OK. |
| 6 | TS BuildRecord interface exposes optional created_at and updated_at fields so BuildsSection / BuildDetailPopup / UsageView type-check without code changes (Plan 02 must-have) | ✓ VERIFIED | lib/splunk.ts L130-131: `created_at?: string` and `updated_at?: string`. TypeScript `tsc --noEmit` run over ui-src/: exit 0, zero errors. 4 downstream consumers (BuildsSection, BuildDetailPopup, UsageView, useWorkflowSSE) compile cleanly against the new interface. |
| 7 | Read-modify-write guard preserves earliest created_at even with different body values (Plan 01 must-have) | ? UNCERTAIN | Code logic verified by static reading + local simulation (existing.created_at=2026-01-01 wins over body.created_at=2026-04-23). Actual KV Store HTTP round-trip requires live gateway (see human verification item 1). |
| 8 | On first boot after v3.4 deploys, legacy KV records with timestamp but no created_at get backfilled with created_at = timestamp (non-destructive, one-shot per record) (Plan 01 must-have) | ✓ VERIFIED | router.py L691-694 in get_builds: `if not r.get("created_at"): r["created_at"] = r.get("timestamp", "")` — backfill fires in-memory during read, non-destructive (no KV write from GET path). On next save_build POST through the carry-forward logic, the backfilled value is persisted per L861 `existing.get("created_at") or existing.get("timestamp")` priority chain. |
| 9 | Error-branch `bumpBuildListVersion()` in useWorkflowSSE preserved (Phase 43 Pitfall 7 non-regression) (Plan 02 must-have) | ✓ VERIFIED | useWorkflowSSE.ts L348-350: error case with `output_files.length > 0` still calls `bumpBuildListVersion()`. Total count = 2 (deploy_complete + error-with-partial). Phase 43 reactive refresh intact. |

**Score:** 6/9 fully verified; 3/9 UNCERTAIN pending live run (all depend on the same live gateway + KV Store + live build — grouped into 2 human-verification items above).

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `agent-gateway/src/ui/router.py` | BuildRecord + `created_at: str = ""` + `updated_at: str = ""`; save_build read-modify-write guard; get_builds emits both fields + backfill | ✓ VERIFIED | BuildRecord L93-112 (both new fields present); save_build L788-901 (113 lines; 4-step pre-write-GET → compute created_at → compute updated_at → POST merged record); get_builds L602-785 (backfill L691-694; emit L766-767). All grep counts match plan acceptance criteria. Python AST parses clean. |
| `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` | TS BuildRecord interface with optional created_at + updated_at | ✓ VERIFIED | Interface L123-144. Fields at L130-131 with `?:` optionality. LIFE-01/LIFE-02 annotations present. `saveBuildRecord` function body unchanged at L199-214. |
| `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` | saveBuildRecord call populates created_at/updated_at from hoisted nowIso | ✓ VERIFIED | nowIso hoist at L308; three timestamp fields at L315-317. LIFE-01/LIFE-02 + Pitfall 3 annotations present (L298-302). Error-branch `bumpBuildListVersion()` preserved. TypeScript compile clean. |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|----|--------|---------|
| save_build | Splunk KV Store GET existing _key | `httpx.AsyncClient.get` on `storage/collections/data/ninja_dashboard_builds/{_key}` BEFORE POST | ✓ WIRED | router.py L826-831: `await client.get(record_url, auth=auth, params={"output_mode": "json"}, timeout=10.0)` where `record_url = f"{collection_url}/{body.hash_id}"` (L815). |
| save_build | `record["created_at"] = existing.get("created_at") or body.created_at or body.timestamp` | carry-forward on UPDATE path; stamp on INSERT path | ✓ WIRED | L861: `existing_created = existing.get("created_at") or existing.get("timestamp") or ""`; L862: `body_created = body.created_at or body.timestamp or ""`; L863: `resolved_created_at = existing_created or body_created or now_iso`. Priority chain correctly favors existing. |
| save_build | `record["updated_at"] = body.updated_at or body.timestamp or now_iso` | always bumped from incoming body or server clock | ✓ WIRED | L866: `resolved_updated_at = body.updated_at or body.timestamp or now_iso` — always derived from body (frontend always sends nowIso) or server clock fallback. |
| get_builds | results row shape | `kv.get('created_at')` and `kv.get('updated_at')` on each result dict | ✓ WIRED | L766-767 emits both fields with `or None` fallback for registry-only rows. No accidental `view.updated` fallback (Pitfall 4 correctly avoided). |
| useWorkflowSSE complete handler | `saveBuildRecord({...})` with created_at + updated_at | single `const nowIso = new Date().toISOString()` reused for all three timestamp fields | ✓ WIRED | useWorkflowSSE.ts L308: `const nowIso = new Date().toISOString()`; L315-317 reuse for `timestamp`, `created_at`, `updated_at`. |
| TS BuildRecord interface | saveBuildRecord POST body | TypeScript structural typing — hook's object literal satisfies the interface | ✓ WIRED | tsc --noEmit exits 0; useWorkflowSSE compiles against splunk.ts interface; BuildsSection/BuildDetailPopup/UsageView all type-check against new optional fields. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| router.py `save_build` | `resolved_created_at`, `resolved_updated_at` | Priority chain: KV GET response → body fields → server clock | Yes — derived from real httpx response (200 = existing record dict; 404 = INSERT; 5xx = logged warning + body fallback) | ✓ FLOWING |
| router.py `get_builds` | `kv.get("created_at")`, `kv.get("updated_at")` | KV Store httpx GET on `ninja_dashboard_builds` collection at L672-698 | Yes — actual KV records are read and in-memory backfilled before being emitted | ✓ FLOWING |
| useWorkflowSSE complete handler | `nowIso` | `new Date().toISOString()` at request time | Yes — real ISO-8601 string from system clock | ✓ FLOWING |
| splunk.ts BuildRecord consumers (BuildsSection, BuildDetailPopup, UsageView) | `build.created_at`, `build.updated_at` | `fetch(`${gatewayUrl}/ui/builds`)` in each consumer (plus cache in useWorkflowSSE via `bumpBuildListVersion` reactive refresh) | Yes — real GET to gateway which reads from KV Store (per Truth 2 above) | ✓ FLOWING |

All wired artifacts that render dynamic data have a real data source chain ending in KV Store or the system clock. No hollow props; no hardcoded empty arrays at consumption sites.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Python syntax of router.py | `python3.11 -c "import ast; ast.parse(open('agent-gateway/src/ui/router.py').read())"` | syntax ok | ✓ PASS |
| BuildRecord default-empty + provided-value equivalence (isolated Pydantic) | Python 3.11 simulation exercising legacy + v3.4 body shapes | Both instantiations produce expected field values | ✓ PASS |
| Read-modify-write preservation logic (simulation) | Mock `existing = {"created_at": "2026-01-01..."}`; body.created_at = "2026-04-23..."; run resolve chain | resolved_created_at == 2026-01-01 (preserved); resolved_updated_at == 2026-04-23 (bumped) | ✓ PASS |
| INSERT path stamp logic (simulation) | Mock `existing = {}`; body.created_at = "2026-04-23..."; run resolve chain | resolved_created_at == 2026-04-23 (body wins when no existing) | ✓ PASS |
| Legacy backfill logic (simulation) | Mock `existing = {"timestamp": "2025-12-15..."}` (no created_at); run resolve chain | resolved_created_at == 2025-12-15 (legacy timestamp promoted) | ✓ PASS |
| TypeScript compile of modified frontend files | `cd apps_source/Splunk_Ninja/ui-src && ./node_modules/.bin/tsc --noEmit` | exit 0 | ✓ PASS |
| Commit existence (all 5 claimed in SUMMARYs) | `git log --oneline -20 \| grep -E "(5267c93\|7ed0301\|149931f\|257778d\|8e64ad7)"` | All 5 found | ✓ PASS |
| Live gateway double-POST (hash_id same, two different created_at values) | Would require `curl -X POST http://gateway:8443/ui/builds ...` twice | Skipped — no live gateway in static verification harness | ? SKIP (see human verification) |

### Requirements Coverage

Phase 47 declares `requirements: [LIFE-01, LIFE-02]` in both 47-01-PLAN.md and 47-02-PLAN.md frontmatter. REQUIREMENTS.md Traceability table maps LIFE-01 and LIFE-02 to Phase 47 — counts match.

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| LIFE-01 | 47-01-PLAN (backend), 47-02-PLAN (frontend) | `ninja_dashboard_builds` KV records carry a `created_at` ISO-8601 field, stamped on first write and preserved across rebuild upserts (read-modify-write guard) | ✓ SATISFIED (code); live round-trip needs human verification | BuildRecord.created_at field (router.py L101); read-modify-write guard in save_build (router.py L858-863, `existing.created_at` wins); TS BuildRecord.created_at? (splunk.ts L130); frontend stamp in useWorkflowSSE (L316). Annotations `LIFE-01` present in both files. |
| LIFE-02 | 47-01-PLAN (backend), 47-02-PLAN (frontend) | `ninja_dashboard_builds` KV records carry a separate `updated_at` ISO-8601 field that bumps on every rebuild upsert, distinct from `created_at` | ✓ SATISFIED (code); live round-trip needs human verification | BuildRecord.updated_at (router.py L102); save_build always-bump logic (L866 `resolved_updated_at = body.updated_at or body.timestamp or now_iso`); TS BuildRecord.updated_at? (splunk.ts L131); frontend stamp in useWorkflowSSE (L317). Annotations `LIFE-02` present in both files. |

No orphaned requirements. REQUIREMENTS.md maps exactly LIFE-01 and LIFE-02 to Phase 47, and both plans claim both IDs — coverage is 2/2.

### Anti-Patterns Found

No blocker anti-patterns in modified files.

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| agent-gateway/src/ui/router.py | — | No TODO/FIXME/XXX/HACK/PLACEHOLDER in modified regions | none | none |
| apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts | — | No TODO/FIXME/placeholder | none | none |
| apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts | — | No TODO/FIXME/placeholder in modified region | none | none |
| agent-gateway/src/ui/router.py | 762 | `view.get("updated", "")` appears as fallback for legacy `timestamp` field only | ℹ️ Info | NOT a regression: `timestamp` is the legacy field where this fallback was already acceptable. `created_at` at L766 correctly avoids this fallback (Pitfall 4 mitigation). |

### Human Verification Required

1. **Double-POST integration smoke test (deferred from both plans — explicitly flagged in SUMMARYs)**

    **Test:**
    ```
    # With gateway running + ninja_dashboard_builds KV Store reachable:
    curl -sk -X POST https://<gateway>:8443/ui/builds \
      -H "Authorization: Bearer $GATEWAY_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"hash_id":"TEST47","dashboard_name":"test-47","version":"1","theme":"default","timestamp":"2026-01-01T00:00:00Z","created_at":"2026-01-01T00:00:00Z","file_path":"projects/Splunk_Ninja/dashboards/test-47--default--v1--TEST47.json","splunk_app_target":"Splunk_Ninja"}'

    # Response should include: "path":"insert"

    curl -sk -X POST https://<gateway>:8443/ui/builds \
      -H "Authorization: Bearer $GATEWAY_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"hash_id":"TEST47","dashboard_name":"test-47","version":"2","theme":"default","timestamp":"2026-04-23T00:00:00Z","created_at":"2026-04-23T00:00:00Z","updated_at":"2026-04-23T00:00:00Z","file_path":"projects/Splunk_Ninja/dashboards/test-47--default--v2--TEST47.json","splunk_app_target":"Splunk_Ninja"}'

    # Response should include: "path":"update", "created_at":"2026-01-01T00:00:00Z", "updated_at":"2026-04-23T00:00:00Z"

    curl -sk "https://<gateway>:8443/ui/builds" -H "Authorization: Bearer $GATEWAY_TOKEN" | jq '.[] | select(.hash_id=="TEST47")'
    ```

    **Expected:**
    - First POST: `path: insert`
    - Second POST: `path: update`, `created_at == "2026-01-01T00:00:00Z"` (PRESERVED — second body's `created_at` was `2026-04-23` but gateway ignored it), `updated_at == "2026-04-23T00:00:00Z"` (BUMPED)
    - GET: `TEST47` row has `created_at == "2026-01-01T00:00:00Z"` and `updated_at == "2026-04-23T00:00:00Z"` as two distinct ISO-8601 strings

    **Why human:** Requires live FastAPI gateway + live Splunk KV Store HTTPS round-trip. Cannot be exercised with static grep/AST analysis. Validates Roadmap Success Criterion 3 (read-modify-write guard prevents overwrite of earliest created_at).

2. **End-to-end rebuild via `/dash:studio:create` (Roadmap SC 1)**

    **Test:** Build a dashboard (e.g., `/dash:studio:create test-47 --theme default`). Note the Build Detail popup's "Created" value. Rebuild the SAME dashboard (same name + theme + project → same hash_id). Open the Build Detail popup again.

    **Expected:** "Created" matches the FIRST build's timestamp (tooltip does NOT jump forward). "Updated" matches the SECOND build's timestamp. Both render as distinct human-readable dates.

    **Why human:** This is the user-observable behavior the phase goal describes ("the 'created 3 weeks ago' tooltip never silently jumps forward"). Requires UI bundle rebuild (`cd apps_source/Splunk_Ninja/ui-src && npm run build`), Splunk `_bump`, a real build flow, and human inspection of the rendered popup. The popup rendering of `build.created_at` / `build.updated_at` strings is in Phase 47's downstream reach (BuildDetailPopup.tsx type-compatibility verified, but visual rendering — date formatting, relative time display — is UX and not covered by static checks).

### Gaps Summary

No gaps blocking the phase goal. All code-level must-haves are satisfied: Pydantic model carries both fields with correct defaults; save_build implements a read-modify-write guard with correct priority chain (existing.created_at > existing.timestamp > body.created_at > body.timestamp > server clock); get_builds emits both fields with non-destructive in-memory backfill; frontend interface declares both fields as optional; useWorkflowSSE populates both fields from a single hoisted `nowIso`; Phase 43 reactive-refresh non-regression preserved; TypeScript compiles clean.

The two items flagged for human verification (runtime double-POST round-trip and end-to-end rebuild observation) are explicitly deferred in both summary documents — they require a live gateway + live KV Store + live UI bundle and cannot be exercised in a static verification pass. They do NOT represent code gaps; they represent behavioral confirmation that the correctly-wired pieces produce the intended user-visible outcome when executed.

---

*Verified: 2026-04-22*
*Verifier: Claude (gsd-verifier)*
