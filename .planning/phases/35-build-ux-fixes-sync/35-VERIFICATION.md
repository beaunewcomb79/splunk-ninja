---
phase: 35-build-ux-fixes-sync
verified: 2026-04-16T05:10:00Z
status: gaps_found
score: 3/5 must-haves verified
gaps:
  - truth: "The post-build panel shows a stats card with duration, token count, estimated cost, theme name, panel count, and a validation pass/fail badge -- the raw output file list is no longer shown"
    status: partial
    reason: "BuildStatsCard shows duration, tokens, cost, model, and theme name, but does NOT show panel count or validation pass/fail badge. No panel_count or validation_result field exists in the data pipeline (SSE events, UsageStats interface, BuildStatsCard component)."
    artifacts:
      - path: "apps_source/Splunk_Ninja/ui-src/src/components/workflow/BuildStatsCard.tsx"
        issue: "Missing panel count metric and validation pass/fail badge. Only renders Duration, Tokens, Cost, Model."
    missing:
      - "Add panel_count field to SSE complete event data (count visualizations in the built dashboard JSON)"
      - "Add validation_passed field to SSE complete event data (result of validate-dashboard.py run)"
      - "Render panel count in BuildStatsCard stats grid"
      - "Render validation pass/fail badge in BuildStatsCard"
  - truth: "View in Splunk opens the dashboard at /en-US/app/Splunk_Ninja/<name> in the same tab -- the URL contains the /en-US/ prefix and the link is never broken for freshly built dashboards"
    status: partial
    reason: "URL format is correct (/en-US/app/Splunk_Ninja/{name}) but the link uses target=\"_blank\" which opens in a new tab, contradicting the roadmap SC that says 'in the same tab'."
    artifacts:
      - path: "apps_source/Splunk_Ninja/ui-src/src/components/workflow/BuildStatsCard.tsx"
        issue: "Line 105: target=\"_blank\" opens link in new tab instead of same tab as specified in roadmap SC #3"
    missing:
      - "Remove target=\"_blank\" from the View in Splunk anchor tag (or change to target=\"_self\") so it opens in the same tab"
human_verification:
  - test: "Run a full dashboard build workflow and verify the new build appears in the Builds section immediately after completion"
    expected: "New row appears in the builds list within 2 seconds of build completion without page navigation"
    why_human: "Requires running a real build workflow end-to-end with SSE streaming to verify timing and re-fetch behavior"
  - test: "After build completion, click the View in Splunk link and verify the dashboard loads"
    expected: "Dashboard loads at /en-US/app/Splunk_Ninja/{name} with the correct content"
    why_human: "Requires live Splunk instance to verify auto-deploy actually pushed the view and the URL resolves"
  - test: "Open a build detail popup for a new build and verify the full prompt text is displayed"
    expected: "Full prompt text (not truncated to 200 chars) appears in the Prompt field with preserved line breaks"
    why_human: "Requires UI interaction and visual verification of text rendering and whitespace-pre-wrap behavior"
  - test: "Navigate to Dashboards page and verify page-load sync pushes dashboards to Splunk"
    expected: "POST /ui/sync is called on page load, and previously built dashboards become accessible via their Splunk URLs"
    why_human: "Requires live gateway + Splunk instance to verify end-to-end sync behavior"
---

# Phase 35: Build UX Fixes + Sync Verification Report

**Phase Goal:** Dashboard builds reliably appear in the builds list after creation, the View in Splunk link works with the correct URL, the post-build stats card replaces the raw file list, the final prompt is stored and displayable, and every built dashboard is auto-deployed to the Splunk_Ninja app so links are always valid
**Verified:** 2026-04-16T05:10:00Z
**Status:** gaps_found
**Re-verification:** No -- initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Completing a build causes a new row to appear in the Builds section within 2s -- present on next page load and immediately after run | VERIFIED | `buildListVersion` incremented in `completeSession` (workflowStore.ts:265), `BuildsSection` subscribes and includes it in useEffect deps (BuildsSection.tsx:39,74) |
| 2 | Post-build panel shows stats card with duration, tokens, cost, theme, panel count, validation badge -- no raw file list | FAILED (partial) | BuildStatsCard renders duration, tokens, cost, model, theme name. Missing: panel count and validation pass/fail badge. No `panel_count` or `validation_result` field exists anywhere in the data pipeline. |
| 3 | View in Splunk opens at /en-US/app/Splunk_Ninja/{name} in the same tab -- URL correct and never broken for fresh builds | FAILED (partial) | URL format correct: `/en-US/app/{app}/{view_name}` in session.py:353,365 and router.py:461,476. But BuildStatsCard.tsx:105 uses `target="_blank"` (new tab) instead of same tab as SC requires. |
| 4 | Full prompt text stored in KV Store and visible in build detail popup | VERIFIED | `final_prompt: str = ""` in BuildRecord (router.py:103), in transforms.conf fields_list (line 34), `final_prompt: argumentInput` in saveBuildRecord (useWorkflowSSE.ts:259), popup renders `build.final_prompt` with fallback (BuildDetailPopup.tsx:118-122) |
| 5 | On page load, any undeployed dashboard is automatically pushed -- View in Splunk links always valid | VERIFIED | DashboardsView.tsx:140-173 calls POST /ui/sync on mount. Gateway sync_dashboards endpoint (router.py:492-556) upserts each via REST. Auto-deploy in session.py:317-374 fires before complete event. |

**Score:** 3/5 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `agent-gateway/src/ui/session.py` | Auto-deploy logic after complete event | VERIFIED | `_auto_deploy_to_splunk` function (line 317), called before complete event (line 554-561), upsert pattern with httpx |
| `agent-gateway/src/ui/router.py` | Fixed deploy upsert, sync endpoint, BuildRecord | VERIFIED | Upsert pattern in deploy_dashboard (line 442-477), sync_dashboards endpoint (line 492-556), `final_prompt` in BuildRecord (line 103) |
| `apps_source/Splunk_Ninja/default/transforms.conf` | final_prompt in fields_list | VERIFIED | Line 34: `final_prompt` present after `prompt_summary` |
| `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` | Extended completeSession with usage, finalPrompt, deployUrl, buildListVersion | VERIFIED | UsageStats interface, buildListVersion counter (line 265), completeSession 4-arg signature (line 257) |
| `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` | Fixed complete handler with project, final_prompt, usage | VERIFIED | `project: parsed.app` (line 257), `final_prompt: argumentInput` (line 259), usage extraction (line 231-232) |
| `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` | BuildRecord interface with final_prompt | VERIFIED | `final_prompt?: string` (line 131) |
| `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` | Re-fetch on buildListVersion change | VERIFIED | Subscribes to buildListVersion (line 39), in useEffect deps (line 74) |
| `apps_source/Splunk_Ninja/ui-src/src/components/workflow/BuildStatsCard.tsx` | Post-build stats card | PARTIAL | Shows duration/tokens/cost/model/theme. Missing panel count and validation badge. |
| `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` | BuildStatsCard rendered, page-load sync | VERIFIED | Imports BuildStatsCard (line 18), renders it (line 434), sync useEffect (lines 140-173) |
| `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx` | Shows final_prompt | VERIFIED | Renders `build.final_prompt || build.prompt_summary` (lines 118-122) with whitespace-pre-wrap |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| session.py | Splunk REST API | _auto_deploy_to_splunk httpx POST | WIRED | POST to `servicesNS/nobody/{app}/data/ui/views/{view_name}` with upsert (lines 346-365) |
| router.py deploy_dashboard | Splunk REST API | upsert pattern | WIRED | POST to named resource first (line 453), create on 404 (line 466-477) |
| router.py sync_dashboards | Splunk REST API | upsert pattern | WIRED | Same upsert for each dashboard (lines 532-550) |
| useWorkflowSSE.ts | workflowStore.ts | completeSession(files, usage, argumentInput, deployUrl) | WIRED | Line 233: passes all 4 args to completeSession |
| BuildsSection.tsx | workflowStore.ts | buildListVersion in useEffect deps | WIRED | Subscribes (line 39), in deps (line 74) |
| DashboardsView.tsx | BuildStatsCard.tsx | import and render | WIRED | Import (line 18), render (line 434) |
| DashboardsView.tsx | Gateway POST /ui/sync | useEffect fetch call | WIRED | Lines 161-168 |
| BuildStatsCard.tsx | workflowStore | buildUsage and deployUrl selectors | WIRED | Lines 24-26 |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| BuildStatsCard.tsx | buildUsage | SSE complete event -> workflowStore | Yes (from gateway session._usage) | FLOWING |
| BuildStatsCard.tsx | deployUrl | SSE complete event -> workflowStore | Yes (from _auto_deploy_to_splunk return) | FLOWING |
| BuildsSection.tsx | builds list | GET /ui/builds -> KV Store | Yes (Splunk REST query) | FLOWING |
| BuildDetailPopup.tsx | build.final_prompt | KV Store via GET /ui/builds | Yes (stored via saveBuildRecord) | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| TypeScript compiles clean | `npx tsc --noEmit --strict` | No errors | PASS |
| Python files parse | `ast.parse(session.py)`, `ast.parse(router.py)` | Both valid | PASS |
| All 7 commits exist | `git log --oneline {hash} -1` for each | All found | PASS |
| BuildStatsCard file exists | `test -f BuildStatsCard.tsx` | EXISTS | PASS |
| OutputCard not imported in DashboardsView | `grep OutputCard DashboardsView.tsx` | Only in comment | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-----------|-------------|--------|----------|
| SYNC-01 | 01, 03 | On page load, push missing dashboards to Splunk_Ninja | SATISFIED | Gateway /ui/sync endpoint (router.py:492-556) + DashboardsView useEffect (line 140-173) |
| SYNC-02 | 01 | Every built dashboard auto-deployed to Splunk_Ninja | SATISFIED | _auto_deploy_to_splunk in session.py (line 317-374), called before complete event (line 554-561) |
| UX-01 | 03 | Stats card replaces raw file list | PARTIAL | BuildStatsCard exists and renders, but missing panel count and validation badge per roadmap SC |
| UX-02 | 01, 03 | View in Splunk link fixed with /en-US/ prefix | SATISFIED | All URLs use `/en-US/app/{app}/{name}` format (session.py:353,365; router.py:461,476) |
| UX-03 | 03 | Deploy button replaced with View in Splunk link | SATISFIED | No Deploy button exists. View in Splunk link renders from deployUrl. OutputCard no longer imported. |
| UX-04 | 01, 02, 03 | Final prompt stored and displayed in popup | SATISFIED | final_prompt in BuildRecord, transforms.conf, saveBuildRecord, BuildDetailPopup |
| UX-05 | 02 | Builds appear in list after creation | SATISFIED | buildListVersion counter triggers BuildsSection re-fetch, project field fixed from '' to parsed.app |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| BuildDetailPopup.tsx | 170,181,192 | "Coming soon" title on buttons | Info | Documented out-of-scope for v2.3 (Update/Fix/Publish buttons) -- not a gap |

### Human Verification Required

### 1. Build List Auto-Refresh

**Test:** Run a full dashboard build workflow and verify the new build appears in the Builds section immediately after completion.
**Expected:** New row appears in the builds list within 2 seconds of build completion without page navigation.
**Why human:** Requires running a real build workflow end-to-end with SSE streaming to verify timing and re-fetch behavior.

### 2. View in Splunk Link

**Test:** After build completion, click the View in Splunk link and verify the dashboard loads.
**Expected:** Dashboard loads at /en-US/app/Splunk_Ninja/{name} with the correct content.
**Why human:** Requires live Splunk instance to verify auto-deploy actually pushed the view and the URL resolves.

### 3. Full Prompt Display

**Test:** Open a build detail popup for a new build and verify the full prompt text is displayed.
**Expected:** Full prompt text (not truncated to 200 chars) appears in the Prompt field with preserved line breaks.
**Why human:** Requires UI interaction and visual verification of text rendering and whitespace-pre-wrap behavior.

### 4. Page-Load Sync

**Test:** Navigate to Dashboards page and verify page-load sync pushes dashboards to Splunk.
**Expected:** POST /ui/sync is called on page load, and previously built dashboards become accessible via their Splunk URLs.
**Why human:** Requires live gateway + Splunk instance to verify end-to-end sync behavior.

### Gaps Summary

Two gaps were identified against roadmap Success Criteria:

**Gap 1 (SC #2 -- Stats card completeness):** The BuildStatsCard component renders duration, token counts, estimated cost, model, and theme name, but the roadmap success criterion explicitly requires **panel count** and a **validation pass/fail badge**. Neither metric exists anywhere in the data pipeline -- there is no `panel_count` or `validation_result` field in UsageStats, the SSE complete event, or the BuildStatsCard component. This requires:
- The gateway to count visualizations in the built dashboard JSON and include `panel_count` in the complete event
- The gateway to capture the validation result and include it as `validation_passed` in the complete event
- The BuildStatsCard to render both new metrics

**Gap 2 (SC #3 -- Same tab vs new tab):** The View in Splunk link uses `target="_blank"` which opens in a new tab. The roadmap SC explicitly states "opens the dashboard ... in the same tab." This is a one-line fix: remove `target="_blank"` or change to `target="_self"`.

These gaps are related to different root causes (data pipeline incompleteness vs. link behavior) and should be addressed separately.

---

_Verified: 2026-04-16T05:10:00Z_
_Verifier: Claude (gsd-verifier)_
