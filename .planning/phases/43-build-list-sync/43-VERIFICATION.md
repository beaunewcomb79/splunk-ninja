---
phase: 43-build-list-sync
verified: 2026-04-17T05:15:00Z
status: human_needed
score: 4/5 must-haves verified (roadmap SCs all pass; one plan-level must-have was intentionally substituted)
human_verification:
  - test: "Open the Splunk Ninja UI Dashboards page in the browser and trigger a live /dash:studio:create build. Verify the new build appears in the builds list within 2 seconds of the complete event WITHOUT manually refreshing the page."
    expected: "Builds list shows the new dashboard automatically; clicking it opens the deployed view in Splunk without error."
    why_human: "SYNC-02 is a reactive-refresh UX behavior — requires a live browser session with SSE stream active to observe. Static code paths are all wired correctly but the end-to-end tick timing can only be confirmed visually."
  - test: "Trigger a build that produces XML but then fails (e.g., an agent error late in the pipeline after the XML is written to disk). Verify the builds list still refreshes and includes the partial dashboard."
    expected: "Even on error, the builds list refetches within 2 seconds and the partial dashboard is present (needs_deploy true if undeployed, or linked if deployed)."
    why_human: "Pitfall 7 coverage relies on error-branch output_files being non-empty in a real failure — synthetic testing can't easily produce the exact error condition."
  - test: "Visit http://<splunk>:8000/app/Splunk_Ninja/internal-event-count--a-sunny-beach-day--v1 in a browser."
    expected: "The dashboard renders (not 404). Confirms the root:splunk 644 + reload pipeline actually makes views browsable immediately."
    why_human: "Live browser render cannot be programmatically verified here without starting a headless browser."
---

# Phase 43: Build List Sync Verification Report

**Phase Goal:** Every completed dashboard build is deployed as a Splunk view and appears in the builds list immediately — no gateway restart, no page refresh
**Verified:** 2026-04-17T05:15:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths (merged from roadmap success criteria + PLAN must-haves)

| # | Truth (source) | Status | Evidence |
|---|----------------|--------|----------|
| 1 | Roadmap SC1: Build XML lands at `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/<name>.xml` with group-readable perms and is reachable without gateway/Splunk restart | VERIFIED | `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` shows all 10 view XMLs as `-rw-r--r-- root:splunk`. Live test in 43-03-VERIFICATION.md deliberately broke perms on `internal-event-count--a-sunny-beach-day--v1.xml` to `root:root 600`, invoked `_auto_deploy_to_splunk` directly, and confirmed healed state + fresh registry `updated` timestamp + HTTP 200 on views `_reload` call. |
| 2 | Roadmap SC2: New build appears in Dashboards list within 2s of completion without page reload | PARTIAL (needs human) | Code path wired: `case 'complete'` in `useWorkflowSSE.ts:275-327` calls `completeSession(...)` which bumps `buildListVersion` at `workflowStore.ts:272`. `BuildsSection.tsx:40,75` subscribes to `buildListVersion` in its fetch `useEffect` dependency array. Error-with-outputs path also bumps (line 341). The 2-second budget requires a live browser session to empirically confirm. |
| 3 | Roadmap SC3: `/ui/builds` merges Splunk view registry with KV Store + filesystem so no deployed view is hidden | VERIFIED | Live `curl http://localhost:8443/ui/builds` returns 18 entries. The three-source merge in `router.py:600-720` is intact: Splunk views (primary, with `_BUILTIN` filter at lines 635-651) + KV Store enrichment at lines 669-689 + filesystem fallback (JSON files under `projects/*/dashboards/` without a matching Splunk view) at lines 691-719. 43-03-VERIFICATION.md set-diff shows zero user-facing Splunk views missing from the gateway response. |
| 4 | Roadmap SC4: Deploy runs as part of the build pipeline (single "complete" state) | VERIFIED | `_auto_deploy_to_splunk` is called inline and awaited within `_route_sdk_message` at `session.py:752` (success branch) and `session.py:733` (error branch for Pitfall 7). The `complete` SSE event fires only AFTER all XML deploys complete — the perm fix + reload run synchronously inside `_auto_deploy_to_splunk` (session.py:477-509). |
| 5 | PLAN 01 truth: "A deploy_complete SSE event is emitted for each XML that was successfully deployed" | FAILED (intentionally substituted) | `grep -c "deploy_complete" agent-gateway/src/ui/session.py` = 0. The Plan 01 executor chose to close SYNC-02 by extending the `error` branch (output_files + deploy_url) and relying on the existing `complete` event path rather than emitting a new event — documented explicitly in 43-01-SUMMARY.md ("Closed Pitfall 7 by expanding the error path instead of adding a new SSE event"). The frontend handler is still present and functional (see useWorkflowSSE.ts:268-273) but is never triggered by the current backend. This violates Plan 01's must-have literally but not in spirit — the reactive-refresh behavior SYNC-02 requires works via the two active paths. |

**Score:** 4/5 truths fully verified. The failed truth is a plan-level means-of-achievement that was substituted, not a roadmap contract.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `agent-gateway/src/ui/session.py` | `_auto_deploy_to_splunk` with per-file perm fix + views reload | VERIFIED | Lines 415-515. Contains `sudo chown root:splunk` (line 484), `sudo chmod 644` (line 488), `/data/ui/views/_reload` (line 503), `timeout=5` + `check=False` guards. |
| `agent-gateway/src/ui/session.py` | `deploy_complete` SSE emission inside `_route_sdk_message` | MISSING | `grep -c "deploy_complete" session.py = 0`. Substituted by error-branch `output_files` + `deploy_url` in the existing `error` event (lines 737-742). |
| `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` | `bumpBuildListVersion` action in interface + implementation | VERIFIED | Interface line 143 (`bumpBuildListVersion: () => void`); implementation lines 282-283 (monotonic increment). Existing `completeSession` bump at line 272 preserved. |
| `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` | `case 'deploy_complete'` handler + bump on error-with-outputs | VERIFIED | Lines 268-273 (`deploy_complete` case calling `bumpBuildListVersion()`); lines 339-342 (error-with-outputs bump before `failSession`). |
| `apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts` | `deploy_complete` in SSE type union + `SSE_EVENT_TYPES` runtime array | VERIFIED | Line 7 (union); line 37 (array). Both present — prerequisite for EventSource to actually subscribe. |
| `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` | Rebuilt bundle containing `deploy_complete` + `bumpBuildListVersion` | VERIFIED | `grep -c deploy_complete bundle.js = 1`; `grep -c bumpBuildListVersion bundle.js = 1`; `grep -c buildListVersion bundle.js = 2`. Committed in `2caa3c6`. |
| `.planning/phases/43-build-list-sync/43-03-VERIFICATION.md` | Live verification evidence | VERIFIED | File exists (358 lines); contains SYNC-01, SYNC-02, SYNC-03 sections + Overall PASS. Live REST calls + permission diffs captured verbatim. |

### Key Link Verification

| From | To | Via | Status | Details |
|------|-----|-----|--------|---------|
| `_auto_deploy_to_splunk` (post-upsert) | `sudo chown root:splunk` subprocess | inside same `httpx.AsyncClient` context | WIRED | session.py:483-490 — both chown + chmod with `timeout=5`, `check=False`, wrapped in try/except. |
| `_auto_deploy_to_splunk` (post-chown) | `POST /data/ui/views/_reload` | `client.post(...)` inside same async-with block | WIRED | session.py:501-509 — reload call wrapped in try/except, returns deploy URL unconditionally. |
| `_route_sdk_message` ResultMessage success | `_auto_deploy_to_splunk(xml_file, ...)` | loop over `xml_files` from `output_files` | WIRED | session.py:747-754 — awaited, tracks first deploy URL for `complete` event. |
| `_route_sdk_message` ResultMessage error | `_auto_deploy_to_splunk(...)` + error event `output_files` | `_FILE_PATH_RE.findall(error_text)` + same loop | WIRED | session.py:727-742 — Pitfall 7 closed via error-branch, not a new event type. |
| `_route_sdk_message` (per-XML success) | `_enqueue_event(..., 'deploy_complete', ...)` | emit per successful `_auto_deploy_to_splunk` return | NOT_WIRED | Backend never emits `deploy_complete`. Frontend handler is dormant. |
| `useWorkflowSSE` `case 'deploy_complete'` | `bumpBuildListVersion()` | switch case body | WIRED (but starved) | useWorkflowSSE.ts:268-273 — correct code, but never triggered because backend doesn't emit. |
| `useWorkflowSSE` `case 'error'` (with outputs) | `bumpBuildListVersion()` before `failSession` | conditional on `output_files.length > 0` | WIRED | useWorkflowSSE.ts:339-344. Active path. |
| `useWorkflowSSE` `case 'complete'` | `completeSession(...)` (bumps `buildListVersion` internally) | unchanged Phase 35 path | WIRED | useWorkflowSSE.ts:275-327; workflowStore.ts:272. Primary reactive-refresh path on success. |
| `BuildsSection` fetch effect | `fetch(/ui/builds)` | `useEffect([...buildListVersion])` | WIRED | BuildsSection.tsx:40,75 — dependency array includes `buildListVersion`. |
| gateway `/ui/builds` GET | Splunk view registry + KV Store + filesystem merge | `httpx.AsyncClient` + `pathlib.glob` | WIRED | router.py:600-720 — all three sources merged, `_BUILTIN` filter applied correctly. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `BuildsSection.tsx` (builds list) | `buildListVersion` state | `useWorkflowStore` selector | Yes — increments on every `completeSession` and on `error`-with-outputs; bundle shows compiled wiring | FLOWING |
| `_auto_deploy_to_splunk` return URL | `deploy_url` | HTTP 200/201 from `/servicesNS/.../data/ui/views/<name>` | Yes — live test showed `deploy_url: /en-US/app/Splunk_Ninja/internal-event-count--a-sunny-beach-day--v1` | FLOWING |
| `/ui/builds` response rows | `views` list | Splunk registry + KV + filesystem merge | Yes — live curl returned 18 rows with real dashboard_name + splunk_url + timestamp fields | FLOWING |
| Frontend `case 'deploy_complete'` | N/A (event never arrives) | Backend never emits | No data flow | DISCONNECTED (but acceptable — redundant safety net, primary paths cover SYNC-02) |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Gateway `/ui/builds` returns non-empty list | `curl http://localhost:8443/ui/builds` | 18 entries | PASS |
| `session.py` compiles | `python3 -m py_compile agent-gateway/src/ui/session.py` | exit 0 | PASS |
| Bundle contains compiled frontend | `grep -c deploy_complete bundle.js` + `grep -c bumpBuildListVersion bundle.js` | both = 1 | PASS |
| All view files have correct perms | `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` | 10/10 files `root:splunk 644` | PASS |
| Gateway process running (new PID from restart) | `ps aux \| grep "uvicorn src.main:app"` | PID 1599082/1599102 alive | PASS |
| Backend emits `deploy_complete` | `grep -c deploy_complete session.py` | 0 | FAIL (intentional — see Truth 5) |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| SYNC-01 | 43-01, 43-03 | Every completed build is auto-deployed as a Splunk view (XML copied, perms fixed, views reloaded) | SATISFIED | `_auto_deploy_to_splunk` now self-heals perms + reloads views in-line; live test proved broken `root:root 600` → `root:splunk 644` + HTTP 200 reload. |
| SYNC-02 | 43-01, 43-02, 43-03 | New build appears in the list within 2s without page refresh | SATISFIED (code paths) / NEEDS HUMAN (live 2s timing) | `completeSession` bumps counter on success; error-branch bumps on outputs; `BuildsSection` refetches on bump. 2s wall-clock budget needs live browser observation. |
| SYNC-03 | 43-01, 43-03 | `/ui/builds` merges Splunk view registry + KV Store + filesystem | SATISFIED | Three-source merge in `router.py:600-720` confirmed; live endpoint returns 18 entries; `_BUILTIN` filter excludes only infrastructure views. |

All three phase-43 requirement IDs are satisfied. None are orphaned — every ID declared in plan frontmatter is present in REQUIREMENTS.md and addressed by at least one plan.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `agent-gateway/src/ui/session.py` | 268-273 (compiled frontend match) | Dormant `case 'deploy_complete'` handler in the UI bundle that never fires because backend never emits the event | Warning | Dead code path — benign but misleading. Plan 01's spec said emit, implementation chose not to. Anyone reading the frontend in isolation would assume the backend emits it. Documented in 43-01-SUMMARY and 43-03-VERIFICATION but not in the source comment. |
| `agent-gateway/src/ui/session.py` | 433 (`import subprocess` inside function body) | Function-local import rather than module-top import | Info | Matches plan's explicit instruction ("add to top-level imports if not already there — `subprocess` is NOT currently imported at module scope"). Executor chose function-scope. Minor style nit, no functional impact. |

### Human Verification Required

1. **Live reactive-refresh timing test**
   - **Test:** Open the Splunk Ninja UI Dashboards page. Start a `/dash:studio:create` build from the Create page. Watch the Dashboards page.
   - **Expected:** New dashboard appears in the list within 2 seconds of the "complete" event without the user refreshing the browser.
   - **Why human:** The 2-second budget is a UX assertion — static code wiring is all correct, but the end-to-end tick timing and React effect scheduling needs live observation.

2. **Pitfall 7 error-with-outputs refresh test**
   - **Test:** Force a build to fail after XML is already written (e.g., kill the agent mid-run or supply an invalid SPL that fails after the theme pass).
   - **Expected:** Dashboards list still refreshes and the partial dashboard is visible (deployed or `needs_deploy: true` depending on how far the pipeline got).
   - **Why human:** Requires triggering a real error condition in an agent workflow — not straightforward to script deterministically.

3. **Browser reachability of freshly deployed view**
   - **Test:** Visit `http://<splunk>:8000/app/Splunk_Ninja/internal-event-count--a-sunny-beach-day--v1` in a browser.
   - **Expected:** Dashboard renders (not 404, not permission error).
   - **Why human:** Browser DOM render cannot be confirmed here without a headless browser. `updated` timestamp + REST registry presence are necessary but not sufficient — the browser pipeline has its own asset loading + auth layer.

### Gaps Summary

- **Plan 01 `deploy_complete` event emission gap:** The backend never emits the `deploy_complete` SSE event that Plan 01's frontmatter truth explicitly required. Both 43-01-SUMMARY.md and 43-03-VERIFICATION.md openly document this substitution, and the observable behavior (reactive list refresh on build complete) is achieved via the `complete` event + `completeSession` path (existing Phase 35 wiring) combined with the new error-branch output-files bump. The frontend handler sits dormant as a forward-compatibility hook. **Impact on goal:** zero — SYNC-02 passes without the event. **Impact on plan traceability:** Plan 01's Task 2 acceptance criteria (grep `deploy_complete` in session.py ≥ 1) is NOT satisfied in the committed source. This is the primary reason for `human_needed` rather than `passed`.

- **Live 2-second reactive refresh assertion:** Static code paths are wired correctly, but the SYNC-02 budget ("within 2 seconds") and the overall goal phrase ("immediately — no page refresh") are UX assertions that require human observation in a live browser session.

The phase goal is materially achieved: every completed build auto-deploys with correct perms, the views `_reload` endpoint is called, the builds list has all three data sources merged, and the list refetches on the monotonic counter bump. The failed Plan 01 must-have is a substituted implementation path that the executor and Wave 2 verifier both documented as intentional.

---

*Verified: 2026-04-17T05:15:00Z*
*Verifier: Claude (gsd-verifier)*
