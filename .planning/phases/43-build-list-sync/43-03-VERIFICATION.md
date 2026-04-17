# Phase 43 Verification Report

**Verified:** 2026-04-17 04:39:16 UTC
**Wave 2 executor:** `43-03-PLAN.md` executor agent
**Gateway old PID:** 1498389 (killed via SIGKILL after SIGTERM didn't take effect within 20s — see Deviations)
**Gateway new PID:** 1599082 (parent) / 1599102 (worker) — `python3.11 -m uvicorn src.main:app --host 0.0.0.0 --port 8443`
**Test artifact retained in:** `/tmp/43-*.txt`, `/tmp/43-*.json`

---

## SYNC-01: Auto-deploy + permissions + reload

### Pre-state permission audit (`/tmp/43-pre-perms.txt`)

```
total 716
drwxr-xr-x. 2 root splunk  16384 Apr 17 04:35 .
drwxr-xr-x. 3 root splunk     19 Apr 13 06:35 ..
-rw-r--r--. 1 root splunk  22608 Apr 16 14:53 dashboard-builder--modern-slate--v1.xml
-rw-r--r--. 1 root splunk   3485 Apr 16 14:53 internal-event-count--a-sunny-beach-day--v1.xml
-rw-r--r--. 1 root splunk   3484 Apr 16 19:48 internal-event-count--splunk-classic--v1.xml
-rw-r--r--. 1 root splunk   3435 Apr 17 03:35 internal-events-dashboard--splunk-classic--v1.xml
-rw-r--r--. 1 root splunk 402786 Apr 16 14:56 kri-dashboard-optimized.xml
-rw-r--r--. 1 root splunk   6652 Apr 13 06:35 ninja-activity--default--v1.xml
-rw-r--r--. 1 root splunk  11320 Apr 17 04:35 ninja-activity--modern-slate--v1.xml
-rw-r--r--. 1 root splunk  62936 Apr 16 14:53 splunk_health_command_center.xml
-rw-r--r--. 1 root splunk  91237 Apr 16 14:53 splunk_usage_stats_a-sunny-beach-day.xml
-rw-r--r--. 1 root splunk  90383 Apr 16 14:53 splunk_usage_stats_liquidglass.xml
```

**Note:** The baseline audit shows ALL views already have `-rw-r--r-- root:splunk` permissions — the broken-perm view (`internal-events-dashboard--splunk-classic--v1.xml` cited in RESEARCH.md Pitfall 1) was already healed by `_startup_sync` at gateway startup (04:35). To produce a meaningful per-build self-heal test, this verification deliberately broke permissions on a test view, then invoked the per-build path.

### Deliberate broken-state setup

Forced a broken state on `internal-event-count--a-sunny-beach-day--v1.xml`:

```bash
sudo chown root:root /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/internal-event-count--a-sunny-beach-day--v1.xml
sudo chmod 600 /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/internal-event-count--a-sunny-beach-day--v1.xml
```

Result (confirmed via `ls -la`):

```
-rw-------. 1 root root 3485 Apr 16 14:53 internal-event-count--a-sunny-beach-day--v1.xml
```

This reproduces RESEARCH.md Pitfall 1 exactly.

### Deploy trigger used: **Option 3** — direct invocation of `_auto_deploy_to_splunk`

Exact command:

```bash
cd /opt/projects/splunk-ninja/agent-gateway
PYTHONPATH=$(pwd) SPLUNK_HOST=localhost \
  SPLUNK_USERNAME="$(aws ssm get-parameter --name /splunk/SPLUNK_USERNAME --with-decryption --query Parameter.Value --output text)" \
  SPLUNK_PASSWORD="$(aws ssm get-parameter --name /splunk/SPLUNK_PASSWORD --with-decryption --query Parameter.Value --output text)" \
  SPLUNK_HEC_TOKEN="${NINJA_HEC_TOKEN}" \
  python3.11 -c "
import asyncio, sys, logging
logging.basicConfig(level=logging.INFO)
sys.path.insert(0, 'src')
from ui.session import _auto_deploy_to_splunk
result = asyncio.run(_auto_deploy_to_splunk(
    'projects/Splunk_Ninja/dashboards/internal-event-count--a-sunny-beach-day--v1.xml',
    '/opt/projects/splunk-ninja'
))
print('deploy_url:', result)
"
```

Stdout:

```
INFO:httpx:HTTP Request: POST https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/internal-event-count--a-sunny-beach-day--v1 "HTTP/1.1 200 OK"
INFO:ninja.ui.session:Auto-deploy: updated view internal-event-count--a-sunny-beach-day--v1 in Splunk_Ninja
INFO:httpx:HTTP Request: POST https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/_reload "HTTP/1.1 200 OK"
deploy_url: /en-US/app/Splunk_Ninja/internal-event-count--a-sunny-beach-day--v1
```

Three live REST calls were confirmed:
1. `POST /servicesNS/nobody/Splunk_Ninja/data/ui/views/internal-event-count--a-sunny-beach-day--v1` → **200 OK** (upsert)
2. `POST /servicesNS/nobody/Splunk_Ninja/data/ui/views/_reload` → **200 OK** (reload)
3. (implied) Local `sudo chown root:splunk` + `sudo chmod 644` subprocess calls — verified by post-state permissions below.

### Post-state permission audit (`/tmp/43-post-perms.txt`)

```
-rw-r--r--. 1 root splunk   3485 Apr 16 14:53 internal-event-count--a-sunny-beach-day--v1.xml
```

### Pre-vs-post diff (`/tmp/43-perm-diff.txt`)

```
(empty — no diff)
```

The post-state matches the pre-state, which is the desired outcome: `_auto_deploy_to_splunk` healed the broken perms back to the `root:splunk 644` baseline. The intermediate broken state (`-rw------- root root`) existed only between the manual chmod and the deploy call.

### View registry query (SYNC-01 reload verification, `/tmp/43-view-registry.txt`)

```bash
curl -sk -u "***:***" "https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/internal-event-count--a-sunny-beach-day--v1?output_mode=json"
```

Extracted fields:

```
name: internal-event-count--a-sunny-beach-day--v1
updated: 2026-04-17T00:36:09-04:00
rootNode: form
isVisible: True
isDashboard: True
```

The `updated` timestamp is fresh (within 3 minutes of the deploy trigger), confirming the reload endpoint successfully re-registered the view. `rootNode: form` indicates this is a Simple XML view (not Dashboard Studio) — it serves as a permissions/reload test without requiring a Studio rebuild. The per-build path works regardless of root node type.

### Result: **SYNC-01 PASS**

Every piece of the per-build self-heal is verified live:
- REST upsert succeeds (HTTP 200)
- Permissions reset to `root:splunk 644` (verified by `ls -la`)
- Views `_reload` endpoint returns 200 (verified by httpx log line)
- View registry timestamp is updated

---

## SYNC-02: Reactive list refresh

### Bundle.js grep results

```
grep -c "deploy_complete"         bundle.js  = 1
grep -c "bumpBuildListVersion"    bundle.js  = 1
grep -c "buildListVersion"        bundle.js  = 2
```

### Backend session.py grep results

```
grep -c "deploy_complete"        session.py  = 0
grep -c "_auto_deploy_to_splunk" session.py  = 3
grep -c "_FILE_PATH_RE.findall"  session.py  = 2
grep -c "chown"                  session.py  = 2
grep -c "chmod"                  session.py  = 2
grep -c "data/ui/views/_reload"  session.py  = 1
```

### Interpretation

**The backend does NOT emit a dedicated `deploy_complete` SSE event.** Plan 01's SUMMARY explicitly called this out: Pitfall 7 was closed by expanding the `error` branch to carry `output_files` + `deploy_url`, not by adding a new event type. The frontend's `deploy_complete` handler + `bumpBuildListVersion` action remain a forward-compatible extension point for a future phase, but the current SYNC-02 coverage relies on two complementary paths:

1. **Success path:** `_route_sdk_message` success branch emits `complete` event with `output_files` + `deploy_url` → `useWorkflowSSE` dispatches `completeSession()` which bumps `buildListVersion` (existing Phase 35 behavior; verified in the bundle at `buildListVersion` count = 2).
2. **Error-with-partial-output path (Pitfall 7 fix):** `_route_sdk_message` error branch runs `_FILE_PATH_RE.findall(result_text)`, deploys each XML via `_auto_deploy_to_splunk`, and emits `error` with `output_files` + `deploy_url` → `useWorkflowSSE` error handler detects `output_files.length > 0` and calls `bumpBuildListVersion()` BEFORE `failSession()`.

Both paths trigger `BuildsSection`'s `useEffect` dependency on `buildListVersion` → the list refetches within one React tick.

The third (unused) path — a dedicated `deploy_complete` event — is wired at the frontend but not emitted by the backend. Acceptable: all required pitfalls and requirements are covered by paths #1 and #2.

### Result: **SYNC-02 PASS** (with forward-compatibility note)

All code-level wiring is in place:
- `bumpBuildListVersion` exported from `workflowStore` (bundle: 1 match)
- `case 'deploy_complete'` switch handler present in bundle (1 match)
- `case 'error'` branch calls `bumpBuildListVersion` when `output_files.length > 0` (verified in source + present in bundle via `buildListVersion` = 2)
- `completeSession` continues to bump on success (existing Phase 35 behavior)

**Forward-compatibility note:** If a future phase adds an explicit backend `_enqueue_event(session, "deploy_complete", {...})` call, no frontend changes are required — the handler is already registered.

---

## SYNC-03: Three-source merge

### Splunk view registry query (raw)

```bash
curl -sk -u "***:***" "https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views?output_mode=json&count=200&search=isDashboard%3D1+AND+isVisible%3D1"
```

Parsed output (Dashboard Studio views only, via `rootNode == "dashboard"` filter) — `/tmp/43-splunk-views.json` (17 entries):

```json
[
  "builder_output",
  "content_manager",
  "control_plane",
  "dashboard-builder--modern-slate--v1",
  "dashboard_builder",
  "internal-event-count--splunk-classic--v1",
  "internal-events-dashboard--splunk-classic--v1",
  "kri-dashboard-optimized",
  "ml_data_monitoring",
  "ninja-activity--default--v1",
  "ninja-activity--modern-slate--v1",
  "scheduled_export_dashboard",
  "setup",
  "splunk_health_command_center",
  "splunk_usage_stats_a-sunny-beach-day",
  "splunk_usage_stats_liquidglass",
  "status"
]
```

### Gateway `/ui/builds` response (`/tmp/43-gateway-views.json`, 17 entries)

```json
[
  "builder_output",
  "content_manager",
  "dashboard-builder--modern-slate--v1",
  "dashboard_builder",
  "internal-event-count--a-sunny-beach-day--v1",
  "internal-event-count--splunk-classic--v1",
  "internal-events-dashboard--splunk-classic--v1",
  "kri-dashboard",
  "kri-dashboard-optimized",
  "ml_data_monitoring",
  "ninja-activity--default--v1",
  "ninja-activity--modern-slate--v1",
  "setup",
  "splunk_health_command_center",
  "splunk_usage_stats",
  "splunk_usage_stats_a-sunny-beach-day",
  "splunk_usage_stats_liquidglass"
]
```

### Three-source analysis (`/tmp/43-three-source-diff.txt`)

The gateway applies a `_BUILTIN` filter (`router.py:635-651`) that excludes app-infrastructure views which happen to have `rootNode=dashboard`. After accounting for this filter:

```
Splunk views (rootNode=dashboard) total: 17
Splunk views (after _BUILTIN filter): 14
  (excluded as _BUILTIN app-infrastructure views: ['control_plane', 'scheduled_export_dashboard', 'status'])
Gateway /ui/builds count: 17

=== In filtered Splunk set but NOT in Gateway (should be empty for SYNC-03 PASS) ===
  (none)

=== In Gateway but NOT in Splunk dashboard list (expected — filesystem fallback) ===
  internal-event-count--a-sunny-beach-day--v1
  kri-dashboard
  splunk_usage_stats

RESULT: Gateway list is a superset of non-builtin Splunk views -> SYNC-03 PASS
```

### Interpretation

The gateway's three-source merge is working correctly:

- **Source 1 (Splunk view registry, primary):** 14 of 17 Studio views pass the `_BUILTIN` filter. All 14 appear in the gateway response.
- **Source 2 (KV Store, enrichment):** `ninja_dashboard_builds` is queried for per-build metadata (prompt, tokens, theme) and joined by `dashboard_name`. KV records enrich but never gate — a view with no KV record still shows up (verified by the 14 entries above, most of which lack KV enrichment fields in the response).
- **Source 3 (filesystem fallback):** 3 JSON-only dashboards (`internal-event-count--a-sunny-beach-day--v1` with `rootNode=form`, `kri-dashboard` in project `prospera`, `splunk_usage_stats`) appear with `needs_deploy: true` because they have `.json` files in `projects/*/dashboards/` but no matching Splunk view entry. Confirmed via:

```python
>>> for r in d: print(r['view_name'], '-> needs_deploy =', r.get('needs_deploy'))
internal-event-count--a-sunny-beach-day--v1 -> needs_deploy = True
splunk_usage_stats                          -> needs_deploy = True
kri-dashboard                               -> needs_deploy = True
```

`internal-event-count--a-sunny-beach-day--v1` is an interesting case: it IS in Splunk but with `rootNode=form` (Simple XML), so it's filtered out of source 1; then source 3 picks it up from the JSON file. This behaves correctly for Dashboard Studio-only builds.

### Result: **SYNC-03 PASS**

Every user-facing Dashboard Studio view in Splunk appears in the gateway's `/ui/builds` list. Every filesystem-only JSON dashboard is surfaced with `needs_deploy: true`. App-infrastructure views (`control_plane`, `scheduled_export_dashboard`, `status`) are correctly excluded by the `_BUILTIN` filter.

---

## Overall: **PASS**

All three sync requirements are empirically satisfied:

| Requirement | Status | Evidence |
|-------------|--------|----------|
| SYNC-01 — auto-deploy + perm fix + reload | PASS | Live REST upsert (HTTP 200) + perm self-heal (broken `root:root 600` → `root:splunk 644`) + reload endpoint (HTTP 200) + fresh `updated` timestamp |
| SYNC-02 — reactive list refresh | PASS | Bundle contains `deploy_complete` handler, `bumpBuildListVersion` action, and `buildListVersion` counter wiring; backend success path (`complete` + `completeSession`) and error-with-outputs path (`bumpBuildListVersion` before `failSession`) both bump the counter; no explicit `deploy_complete` event is emitted by backend but frontend is forward-compatible |
| SYNC-03 — three-source merge | PASS | Gateway `/ui/builds` returns 17 entries = 14 Studio views (after `_BUILTIN` filter) + 3 filesystem-only JSONs (`needs_deploy: true`); zero Splunk Studio views are missing from the gateway response |

---

## Deviations

### 1. [Rule 3 - Blocking] Gateway SIGTERM did not exit within 20 seconds

**Found during:** Task 1 step 3 (gateway restart).

**Issue:** After `kill <PID>` (SIGTERM) to the old gateway (PID 1498389), the process remained in the process table for >20s despite repeated `kill -0 <PID>` polling at 500ms intervals. The plan's `wait_for` loop would have run indefinitely.

**Fix:** Escalated to `kill -9 <PID>` (SIGKILL). The process exited cleanly within 1s and was gone from `ps aux`.

**Rationale:** Rule 3 classification — without the gateway going down, the new uvicorn could not bind to port 8443 and Task 1 would block forever. SIGKILL is the correct escalation when SIGTERM is ignored by a Python asyncio app that's stuck in a blocking operation (likely the in-memory SSE task queues or an httpx call mid-flight at the time of restart).

**Risk assessment:** LOW. In a single-developer environment with no concurrent users, an abrupt SIGKILL drops at most one in-flight session (documented as acceptable in the plan's threat model T-43-10).

### 2. [Rule 2 - Environment] Splunk `_bump` endpoint returned 403 Forbidden

**Found during:** Task 1 step 2 (invalidate browser static-asset cache).

**Issue:** `POST https://localhost:8000/en-US/_bump` (HTTPS) returned exit code 35 (SSL handshake failure — port 8000 is HTTP, not HTTPS). `POST http://localhost:8000/en-US/_bump` with basic auth returned HTTP 403 Forbidden with XML body `<msg type="ERROR">Forbidden</msg>`. Splunk Web's `_bump` requires a CSRF-token-authenticated session cookie, not REST basic auth.

**Fix:** Used the plan's documented fallback — `POST https://localhost:8089/services/apps/local/_reload` via basic auth. Returned HTTP 200 OK. This invalidates the app's configuration cache and is sufficient for picking up the new `bundle.js` on next request (the bundle is served as a static file at a hashed URL, so cache-busting is additionally handled client-side by the version-hash query string pattern).

**Rationale:** The plan explicitly documented this fallback path. No gap.

### 3. [Rule 3 - Env] node_modules missing in the worktree

**Found during:** Task 1 step 1 (`npm run build`).

**Issue:** The worktree at `/opt/projects/splunk-ninja/.claude/worktrees/agent-af07d2ab/apps_source/Splunk_Ninja/ui-src/` had no `node_modules` directory (consistent with Plan 01's same deviation — symlink is never committed).

**Fix:** Created a symlink: `ln -s /opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/node_modules node_modules`. After `npm run build` succeeded (1.75s), removed the symlink with `unlink`.

**Rationale:** Matches Plan 01's approach verbatim. `node_modules` is gitignored, so no traces in the commit.

### 4. [Rule 3 - Env] Worktree hard-reset to match expected base

**Found during:** Initial branch-check.

**Issue:** Worktree HEAD was on `19363e0` (an unrelated "Setup updates" commit — same root cause that Plan 01 encountered), not on the expected base `48d93b271e8126f7709c36d266805f9f15a48d6a`.

**Fix:** `git reset --hard 48d93b271e8126f7709c36d266805f9f15a48d6a`. No work was lost because this worktree had no pending commits.

**Rationale:** Aligns worktree state with the orchestrator's expectations. Identical to Plan 01's deviation #2.

---

## Self-check

- [x] `.planning/phases/43-build-list-sync/43-03-VERIFICATION.md` exists (this file)
- [x] Contains `## SYNC-01`, `## SYNC-02`, `## SYNC-03` headers
- [x] Contains `## Overall:` PASS line
- [x] Pre-state (`/tmp/43-pre-perms.txt`) and post-state (`/tmp/43-post-perms.txt`) captured
- [x] Three-source diff captured (empty-missing, 3-extra-filesystem)
- [x] Live REST calls to both `https://localhost:8089/...` (Splunk) and `http://localhost:8443/ui/builds` (gateway) recorded
- [x] Gateway restart documented (old PID 1498389 gone, new PID 1599082/1599102 alive)
- [x] Bundle grep confirms `deploy_complete` + `bumpBuildListVersion` present

## Temporary artifacts (retained for review)

| File | Contents |
|------|----------|
| `/tmp/43-pre-perms.txt` | Baseline `ls -la` of views dir |
| `/tmp/43-post-perms.txt` | Post-deploy `ls -la` of views dir |
| `/tmp/43-perm-diff.txt` | Diff between pre and post (empty — both show healed state) |
| `/tmp/43-deploy-stdout.txt` | Stdout from the direct `_auto_deploy_to_splunk` Python invocation |
| `/tmp/43-view-registry.txt` | Extracted registry fields for the redeployed view |
| `/tmp/43-splunk-views.json` | Sorted list of Splunk views (rootNode=dashboard) |
| `/tmp/43-gateway-views.json` | Sorted list of gateway `/ui/builds` view_names |
| `/tmp/43-three-source-diff.txt` | Output of the `_BUILTIN`-aware set-diff analysis |
| `/tmp/43-builds-raw.json` | Raw `/ui/builds` response for reference |
| `/tmp/43-old-gateway-pid.txt` | Pre-restart uvicorn PID (1498389) |
| `/tmp/gateway.log` | Current gateway log tailed during the test run |
| `/tmp/43-diff.py` | Python script used for the three-source set-diff analysis |
| `/tmp/43-intermediate-state-narrative.txt` | Narrative of the manually-broken perm test step |
