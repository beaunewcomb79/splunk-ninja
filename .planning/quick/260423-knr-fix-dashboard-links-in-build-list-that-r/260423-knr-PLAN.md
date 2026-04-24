---
phase: 260423-knr
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx
  - apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx
  - apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx
  - apps_source/Splunk_Ninja/appserver/static/js/bundle.js
  - apps_source/Splunk_Ninja/appserver/static/css/bundle.css
autonomous: false
requirements:
  - QT-260423-knr
must_haves:
  truths:
    - "Clicking a row in the Builds list opens the BuildDetailPopup whose 'View dashboard' button and 'Splunk view' link open the deployed Splunk view at the gateway-authoritative URL (not a client-reconstructed URL)"
    - "OutputCard's 'View in Splunk' link and LogsView's 'Activity Dashboard' card use the /en-US/app/Splunk_Ninja/<view_name> form (no bare /app/... that relies on Splunk's redirect shim)"
    - "Rebuilt UI bundle is copied to apps_source/Splunk_Ninja/appserver/static/ and visible in Splunk after a views + assets reload"
  artifacts:
    - path: "apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx"
      provides: "Splunk view link uses build.splunk_url when present; fallback constructs only when it's missing"
    - path: "apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx"
      provides: "'View in Splunk' link includes /en-US/ locale prefix"
    - path: "apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx"
      provides: "Activity Dashboard link includes /en-US/ locale prefix"
    - path: "apps_source/Splunk_Ninja/appserver/static/js/bundle.js"
      provides: "Rebuilt bundle with corrected URLs"
  key_links:
    - from: "BuildDetailPopup.tsx"
      to: "build.splunk_url (from gateway GET /ui/builds)"
      via: "prefer server-provided URL, only reconstruct on missing"
      pattern: "build\\.splunk_url"
---

<objective>
Fix dashboard links in the Builds list that return 404 by making the UI use the gateway-authoritative `splunk_url` field (already populated by `agent-gateway/src/ui/router.py` on every row) instead of client-side reconstruction from `file_path`. Also fix two other link sites that emit `/app/Splunk_Ninja/...` without the `/en-US/` locale prefix.

Purpose: The gateway already computes the correct view URL server-side (per v3.4 PITFALLS §Pitfall 1: "hash-prefixed view names are computed server-side, NOT in the browser"). The UI currently re-derives the URL from `file_path` via `parseDashboardPath`, which is a drift risk and will diverge the moment the gateway starts hash-prefixing or applies any name transform. Consolidating on `build.splunk_url` eliminates that class of bug now and keeps the UI compatible with any future gateway naming change.

Output: Corrected source files + rebuilt bundle. No backend changes.

**Out of scope (important):** Five builds in the current list are "filesystem-only" (JSON/XML on disk but no deployed Splunk view) — e.g. `splunk_usage_stats`, `total-events-24h--neon-pulse--v1`, `basic-dahboard-timechart-events--default--v1--89f4496f`. These WILL still 404 after this fix, because the underlying view truly does not exist in Splunk. The user's report may partially be explained by that, but resolving those requires a deploy pass (or a needs_deploy flag surfaced in the UI), which the task constraints exclude from this plan. Verification step below calls this out so the user isn't surprised.
</objective>

<context>
@CLAUDE.md
@.planning/STATE.md
@apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx
@apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx
@apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx
@apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts

<interfaces>
<!-- Server-provided BuildRecord shape (already declared in src/lib/splunk.ts:123-145). -->
<!-- Two fields are the authoritative identifiers for Splunk view routing: -->

```typescript
export interface BuildRecord {
  // ...
  view_name?: string        // Splunk view name, server-computed (may differ from file stem)
  splunk_url?: string       // direct link: /en-US/app/Splunk_Ninja/<view_name>
  splunk_app_target: string // deploy target app (currently always "Splunk_Ninja")
  file_path: string         // projects/<proj>/dashboards/<stem>.json — client fallback only
  // ...
}
```

Gateway always populates both `view_name` and `splunk_url` on every row of `GET /ui/builds`
(see `agent-gateway/src/ui/router.py` lines 847+860 for kv rows, 897+910 for filesystem rows).
So both fields are safe to read unconditionally for current builds; the `?:` optionality is
historical/defensive.

<!-- Current (broken) URL-construction sites: -->

1. `BuildDetailPopup.tsx:78-80` —
   ```typescript
   const { viewName } = parseDashboardPath(build.file_path)
   const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
   const splunkUrl = `/en-US/app/${splunkApp}/${viewName}`
   ```
   Replace with:
   ```typescript
   const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
   const splunkUrl = build.splunk_url
     || `/en-US/app/${splunkApp}/${build.view_name || parseDashboardPath(build.file_path).viewName}`
   ```

2. `OutputCard.tsx:74-75` —
   ```typescript
   const { viewName } = parseDashboardPath(jsonFile)
   const splunkUrl = `/app/Splunk_Ninja/${viewName}`  // MISSING /en-US/
   ```
   Replace with:
   ```typescript
   const { viewName } = parseDashboardPath(jsonFile)
   const splunkUrl = `/en-US/app/Splunk_Ninja/${viewName}`
   ```
   (This code path doesn't have a BuildRecord in hand — it's the live agent-gateway output
   card that renders during/immediately after a build. `parseDashboardPath` is the right
   fallback here; just add the locale prefix.)

3. `LogsView.tsx:61` —
   ```typescript
   const dashboardUrl = '/app/Splunk_Ninja/ninja-activity--modern-slate--v1'
   ```
   Replace with:
   ```typescript
   const dashboardUrl = '/en-US/app/Splunk_Ninja/ninja-activity--modern-slate--v1'
   ```
</interfaces>

<investigation_evidence>
<!-- Confirmed via live gateway + Splunk REST during planning: -->

- Gateway `GET /ui/builds` returns 19 rows; every row has a populated `view_name` and `splunk_url`.
- Splunk REST `/servicesNS/nobody/Splunk_Ninja/data/ui/views` shows 14 of those 19 views are deployed (`sharing=app`).
- The remaining 5 are filesystem-only — no deployed view. They 404 by construction; that's a pre-existing deployment gap, NOT a URL bug. **Do not expand scope to fix those in this task.**
- `splunkd_access` log for one fs-only build shows the gateway `_auto_deploy_to_splunk` POSTed once to the update URL, got 404, and did not follow through with a create (see `agent-gateway/src/ui/session.py:464-492`). That's a separate issue worth a future quick task, not part of this one.
- Splunk Web's locale redirect shim makes `/app/...` currently resolve to `/en-US/app/...`, so the missing-locale bug in OutputCard/LogsView is LATENT today but still worth fixing (documented Splunk convention, may break if routing changes, matches the pattern used everywhere else in the codebase).
</investigation_evidence>
</context>

<tasks>

<task type="auto" tdd="false">
  <name>Task 1: Fix BuildDetailPopup to use gateway-authoritative splunk_url</name>
  <files>apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx</files>
  <action>
Open `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx`.

Replace the three-line URL construction at lines 77-80 (the block that starts with `// Build Splunk view URL`) with the server-first form. Before:

```typescript
// Build Splunk view URL — splunk_app_target is the deploy target (always Splunk_Ninja
// for current deploys); fall back to 'Splunk_Ninja' for legacy records without the field
const { viewName } = parseDashboardPath(build.file_path)
const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
const splunkUrl = `/en-US/app/${splunkApp}/${viewName}`
```

After:

```typescript
// Prefer the server-authoritative splunk_url (gateway already computed the correct
// /en-US/app/<app>/<view_name> for every row — see agent-gateway/src/ui/router.py).
// Fall back to view_name, then to file-stem parsing, to handle any legacy row that
// pre-dates the gateway's splunk_url field.
const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
const splunkUrl =
  build.splunk_url ||
  `/en-US/app/${splunkApp}/${build.view_name || parseDashboardPath(build.file_path).viewName}`
```

Leave the `parseDashboardPath` import alone — it's still used by the final fallback. No other changes to this file.
  </action>
  <verify>
    <automated>cd apps_source/Splunk_Ninja/ui-src && npx tsc --noEmit -p tsconfig.app.json 2>&1 | grep -E "BuildDetailPopup|error" | head -5 || echo "tsc clean"</automated>
  </verify>
  <done>File compiles with no TypeScript errors; `splunkUrl` is assigned from `build.splunk_url` first, with `view_name` then `parseDashboardPath` as progressive fallbacks.</done>
</task>

<task type="auto" tdd="false">
  <name>Task 2: Add /en-US/ locale prefix to OutputCard and LogsView links + rebuild UI bundle</name>
  <files>apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx, apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx, apps_source/Splunk_Ninja/appserver/static/js/bundle.js, apps_source/Splunk_Ninja/appserver/static/css/bundle.css</files>
  <action>
Two one-line edits then a bundle rebuild.

**Edit A — `apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx` line 75:**

Before:
```typescript
const splunkUrl = `/app/Splunk_Ninja/${viewName}`
```

After:
```typescript
const splunkUrl = `/en-US/app/Splunk_Ninja/${viewName}`
```

**Edit B — `apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx` line 61:**

Before:
```typescript
const dashboardUrl = '/app/Splunk_Ninja/ninja-activity--modern-slate--v1'
```

After:
```typescript
const dashboardUrl = '/en-US/app/Splunk_Ninja/ninja-activity--modern-slate--v1'
```

**Rebuild the bundle:**

```bash
cd apps_source/Splunk_Ninja/ui-src && npm run build
```

`vite.config.ts` writes the output straight into `../appserver/static/` (js/bundle.js, css/bundle.css), so no manual copy step. Confirm the three URL fixes are in the new bundle:

```bash
grep -oE "/en-US/app/[^\`']{1,80}|[^/]/app/Splunk_Ninja/[^\`']{1,80}" apps_source/Splunk_Ninja/appserver/static/js/bundle.js | sort -u
```

Every dashboard-link match should start with `/en-US/app/`. Lines that look like `/static/app/Splunk_Ninja/...` (asset paths, not dashboard links) are fine and expected — ignore them.
  </action>
  <verify>
    <automated>grep -c "\`/app/Splunk_Ninja/\`" apps_source/Splunk_Ninja/appserver/static/js/bundle.js 2>/dev/null | grep -q "^0$" && echo "OK: no bare /app/Splunk_Ninja/ template literals in bundle" || echo "FAIL: found bare /app/ template literals — check grep pattern"</automated>
  </verify>
  <done>Bundle rebuilt successfully; grep shows zero occurrences of the bare `` `/app/Splunk_Ninja/...` `` template literal pattern (only `/en-US/app/...` for dashboard routes and `/static/app/Splunk_Ninja/` for Vite asset paths remain).</done>
</task>

<task type="checkpoint:human-verify" gate="blocking">
  <name>Task 3: Manual verification in Splunk Web</name>
  <what-built>
    - `BuildDetailPopup` now prefers the gateway-provided `splunk_url` over client-side reconstruction
    - `OutputCard` and `LogsView` dashboard links carry the `/en-US/` locale prefix
    - Rebuilt bundle is in place under `apps_source/Splunk_Ninja/appserver/static/`
  </what-built>
  <how-to-verify>
Before clicking, reload the Splunk Web assets so the browser picks up the new bundle (static-bump avoids a full restart):

```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" -X POST https://localhost:8000/en-US/_bump
```

Then hard-reload the Splunk Ninja UI tab (Shift+Cmd+R / Shift+Ctrl+R).

1. Open **Splunk_Ninja → control_plane** at `http://<splunk-host>:8000/en-US/app/Splunk_Ninja/control_plane`.
2. Navigate to the **Dashboards** view (Builds list).
3. Pick a build whose `view_name` is **known to be deployed** — recommended candidates from the current list:
   - `dashboard-builder--modern-slate--v1`
   - `ninja-activity--modern-slate--v1`
   - `internal-event-count--arctic-frost--v1`
4. Click the row to open `BuildDetailPopup`.
5. Click the **"View dashboard"** button (top action bar). Expected: new tab opens at `/en-US/app/Splunk_Ninja/<view_name>` and the deployed Splunk Dashboard Studio view renders. Confirm no "Page Not Found" message.
6. Back in the popup, click the **"Splunk view"** hyperlink (in the metadata grid). Expected: same behavior as step 5.
7. In the popup DevTools (right-click → Inspect the link), confirm the `href` is exactly the value of `build.splunk_url` from the server — NOT a client-constructed one. In the Network tab filter for `/ui/builds`, open the payload, find the row you clicked, and confirm `splunk_url` matches the `href` you inspected.

8. **Known-fs-only sanity check (important — this confirms scope).** Pick an fs-only build such as `splunk_usage_stats_liquidglass` or `total-events-24h--neon-pulse--v1`. Click "View dashboard". **Expected: 404 "Page Not Found" inside Splunk Web.** That's the pre-existing deployment gap called out in the objective — it is NOT a bug introduced or claimed-fixed by this change. If ALL links (including the 14 deployed ones) now 404, something is wrong with the bundle and we need to retry.

9. **OutputCard check.** Run any dashboard build (`/dash:studio:create` or similar) through the agent gateway via the UI. When the `OutputCard` appears with the "View in Splunk" link, click it. Expected: opens under `/en-US/app/Splunk_Ninja/<stem>`.

10. **LogsView check.** Navigate to the Logs view (sidebar). Click the **Activity Dashboard** card. Expected: opens `/en-US/app/Splunk_Ninja/ninja-activity--modern-slate--v1`.

If any deployed-dashboard link (step 5, 6, 9, 10) still 404s, the fix failed — share the exact `href` attribute and the gateway's `/ui/builds` payload for that row so we can diagnose.
  </how-to-verify>
  <resume-signal>Type "approved" once deployed dashboards open correctly and the fs-only sanity check behaves as expected. Describe any URL that still 404s with href + row payload.</resume-signal>
</task>

</tasks>

<verification>
- TypeScript compiles clean for the three modified files (Task 1 automated).
- Rebuilt bundle contains no bare `` `/app/Splunk_Ninja/...` `` template-literal pattern for dashboard routes (Task 2 automated).
- Clicking a deployed build's link opens the Splunk view without 404 (Task 3 human).
- `href` on the popup button matches the server's `splunk_url` exactly (Task 3 DevTools check).
- fs-only builds still 404 as expected (documents the out-of-scope deployment gap).
</verification>

<success_criteria>
- All 14 deployed-view links in the Builds list open their dashboards from the popup without 404.
- `BuildDetailPopup` sources its URL from `build.splunk_url` rather than reconstructing.
- `OutputCard` and `LogsView` dashboard links include `/en-US/`.
- Rebuilt bundle is live in Splunk after `_bump`.
</success_criteria>

<output>
After completion, create `.planning/quick/260423-knr-fix-dashboard-links-in-build-list-that-r/260423-knr-SUMMARY.md` recording:
- Before/after snippet for each of the three URL-construction sites
- Bundle rebuild command + timestamp
- Verified-working view names and the confirmed fs-only 404 list (for follow-up)
- Note that fs-only deployment gap is tracked separately and NOT fixed here
</output>
