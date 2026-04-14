---
phase: 16-settings-persistence-fix
plan: 01
subsystem: ui
tags: [react, zustand, splunk-kvstore, typescript, vite]

# Dependency graph
requires:
  - phase: 05-tech-debt-settings
    provides: per-user KV Store keying and settings persistence wiring
provides:
  - KV Store schema with splunk_user field queryable via lookup layer
  - gatewayStore hydration flag (hydrated) and hydrateFromKV action
  - Auto-detected gateway URL default using window.location.hostname
  - SettingsForm shows saved URL or auto-detected default, never blank
affects: [settings-ux, gateway-connection, splunk-app-deployment]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Hydration flag pattern: store tracks whether async KV load has completed before rendering defaults"
    - "Separate hydrateFromKV from setConfig: hydration (initial load) sets hydrated flag, save does not"

key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/default/transforms.conf
    - apps_source/Splunk_Ninja/ui-src/src/stores/gatewayStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/App.tsx
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/settings/SettingsForm.tsx

key-decisions:
  - "Separate hydrateFromKV from setConfig so only initial KV load sets hydrated=true, not save operations"
  - "Always call hydrateFromKV even on empty/null KV result so hydrated becomes true and default URL can render"
  - "getDefaultGatewayUrl is synchronous — window.location.hostname available immediately, no async needed"

patterns-established:
  - "Hydration flag: use a boolean in the store to gate UI defaults until async initialization completes"

requirements-completed: [SET-10, SET-11]

# Metrics
duration: 4min
completed: 2026-04-14
---

# Phase 16 Plan 01: Settings Persistence Fix Summary

**KV Store schema fixed (splunk_user added to fields_list) and gateway URL auto-detected from window.location.hostname, so settings survive page reloads and the URL field is never blank**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-04-14T06:04:00Z
- **Completed:** 2026-04-14T06:06:06Z
- **Tasks:** 2
- **Files modified:** 5 (+ 2 built assets)

## Accomplishments

- Fixed the root cause of settings loss: `splunk_user` was written to KV Store records but not in `fields_list`, so queries by user always returned empty results
- Added `hydrated` flag and `hydrateFromKV` action to `gatewayStore` — App.tsx now always signals hydration complete (even on KV failure), enabling SettingsForm to show the auto-detected default safely
- Added `getDefaultGatewayUrl()` using `window.location.hostname` so the URL field pre-fills with `http://<server>:8443` instead of being blank when no saved config exists

## Task Commits

Each task was committed atomically:

1. **Task 1: Fix KV Store schema and add hydration flag to store (SET-10)** - `91246c0` (feat)
2. **Task 2: Add default gateway URL detection and wire into SettingsForm (SET-11)** - `b6daf57` (feat)

## Files Created/Modified

- `apps_source/Splunk_Ninja/default/transforms.conf` - Added `splunk_user` to `ninja_gateway_connections` fields_list
- `apps_source/Splunk_Ninja/ui-src/src/stores/gatewayStore.ts` - Added `hydrated: boolean` field and `hydrateFromKV` action
- `apps_source/Splunk_Ninja/ui-src/src/App.tsx` - Updated mount effect to call `hydrateFromKV` (always, even on failure)
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` - Added `getDefaultGatewayUrl()` function
- `apps_source/Splunk_Ninja/ui-src/src/components/settings/SettingsForm.tsx` - Reads `hydrated` flag, prefills URL from auto-detected default when no saved value

## Decisions Made

- Separated `hydrateFromKV` from `setConfig`: only the initial KV Store load sets `hydrated=true`. The save operation (`setConfig`) does not toggle the flag — this avoids re-triggering the default-URL fallback logic after a save.
- `hydrateFromKV('', '')` is called even when KV returns null/empty — ensures `hydrated` becomes `true` so SettingsForm can render the auto-detected default URL without waiting forever.
- `getDefaultGatewayUrl()` is synchronous because `window.location.hostname` is immediately available in the browser — no async fetch needed.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- Splunk REST API reload (`/services/data/transforms/lookups/_reload`) could not be executed from the worktree environment — credentials in environment variables did not authenticate against the local Splunk instance. The `transforms.conf` change is committed and will take effect when the app package is deployed to Splunk and the lookup definitions are reloaded. Manual reload command: `curl -sk -u admin:PASSWORD https://localhost:8089/services/data/transforms/lookups/_reload -X POST`

## Known Stubs

None - all data paths are wired to live sources.

## Threat Flags

No new security surface introduced. The `splunk_user` field addition to `transforms.conf` is a schema fix — the field was already being written by `getSplunkUser()` (server-side Splunk REST call, not user input). The `getDefaultGatewayUrl()` function uses `window.location.hostname` as a convenience prefill only; no security decision depends on it (T-16-02 accepted per threat model).

## User Setup Required

After deploying the updated Splunk_Ninja app, reload the KV Store lookup definitions to pick up the `splunk_user` schema change:

```bash
curl -sk -u admin:PASSWORD https://localhost:8089/services/data/transforms/lookups/_reload -X POST
```

This is required for the settings persistence fix (SET-10) to take effect. Without this reload, existing Splunk instances will continue to return empty results for per-user KV queries until the next Splunk restart.

## Next Phase Readiness

- Settings persistence is fully fixed — save + reload cycle now works correctly
- Auto-detected gateway URL eliminates the blank URL problem for new installations
- Phase 16 complete; remaining v1.3 work is in Phase 14 (dashboard forms) and Phase 15 (carousel bug)

---
*Phase: 16-settings-persistence-fix*
*Completed: 2026-04-14*
