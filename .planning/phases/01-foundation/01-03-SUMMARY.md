---
phase: 01-foundation
plan: "03"
subsystem: ui-shell
tags: [react, zustand, tailwind, routing, health-polling, kv-store, settings]
dependency_graph:
  requires:
    - 01-01  # Gateway /ui/health endpoint
    - 01-02  # React scaffold, Vite build, shadcn components
  provides:
    - UI shell with collapsible sidebar and 4 routed views
    - Gateway connection state via Zustand store
    - KV Store settings persistence via Splunk Web proxy
    - Health polling hook with 30s/10s intervals
    - Settings form with test connection and save
  affects:
    - apps_source/Splunk_Ninja/ui-src/src/ (all new UI source files)
    - apps_source/Splunk_Ninja/appserver/static/ui/ (built output)
tech_stack:
  added:
    - Zustand 5 for global gateway connection state
    - react-router-dom HashRouter for CSP-safe client-side routing
    - Lucide React icons (Workflow, Palette, ScrollText, Settings, Eye, EyeOff, CheckCircle, XCircle, AlertCircle)
  patterns:
    - Zustand store for shared connection status across components
    - useEffect + setInterval polling pattern for gateway health checks
    - Splunk Web proxy (/en-US/splunkd/__raw/) for KV Store access without extra auth
    - State-based toast system with setTimeout auto-dismiss (CSP-safe, no external lib needed)
    - AbortSignal.timeout(5000) for all fetch calls to gateway
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/stores/gatewayStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useGatewayHealth.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/layout/AppShell.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/layout/Sidebar.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/layout/NavItem.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/health/HealthDot.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/health/GatewayBanner.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/settings/SettingsForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/PipelineView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/SettingsView.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/main.tsx (added HashRouter)
    - apps_source/Splunk_Ninja/ui-src/src/App.tsx (replaced placeholder with full routing + health init)
    - apps_source/Splunk_Ninja/ui-src/src/index.css (added health-pulse keyframe animation)
    - apps_source/Splunk_Ninja/appserver/static/ui/assets/main.css (built output)
    - apps_source/Splunk_Ninja/appserver/static/ui/assets/main.js (built output)
decisions:
  - "HashRouter chosen over BrowserRouter — hash fragments work inside Splunk Web URL system without server-side routing config"
  - "State-based toasts chosen over Sonner — avoids adding a dependency not already in the scaffold; setTimeout auto-dismiss is CSP-safe"
  - "Base-UI TooltipTrigger renders as button natively — asChild prop removed (not supported by @base-ui/react)"
  - "Health polling uses two intervals (30s healthy / 10s error) to balance latency awareness with request volume"
  - "KV Store writes use credentials: include (Splunk session cookie) — no Authorization header needed for Splunk Web proxy"
metrics:
  duration_seconds: 257
  completed_date: "2026-04-13"
  tasks_completed: 4
  files_created: 13
  files_modified: 6
---

# Phase 1 Plan 3: UI Shell — Sidebar, Routing, Health, Settings Summary

React control plane UI shell with collapsible sidebar navigation, client-side HashRouter routing, Zustand-backed gateway health polling, and a settings form that persists the gateway endpoint and auth token to Splunk's KV Store via the Splunk Web session-cookie proxy.

## What Was Built

### Task 1: State management, API layer, and health polling hook

**`src/stores/gatewayStore.ts`** — Zustand store with `ConnectionStatus` type (`connected` | `connecting` | `error`), gateway URL, auth token, latency, last-checked timestamp, and error message. Exposes `setConfig` and `setStatus` actions.

**`src/lib/splunk.ts`** — KV Store API functions `getGatewayConfig` and `saveGatewayConfig`. Uses `credentials: 'include'` for Splunk session-cookie auth against `/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_gateway_connections`. Finds the `is_default` record or first record on GET; POST to existing `_key` for update.

**`src/hooks/useGatewayHealth.ts`** — Health polling hook that reads `gatewayUrl` from the store and polls `/ui/health` on a 30s interval (10s when in error state for faster retry). Uses `AbortSignal.timeout(5000)` to prevent hung connections. Sets store status to `connected` (with latency), `connecting` (initial), or `error` (with message).

### Task 2: Layout shell, health components, view stubs, and routing

**`src/components/layout/NavItem.tsx`** — `NavLink`-based nav item with active state border (`#62929E`, 3px left), icon color transitions, `aria-label`/`title` attributes in collapsed mode, 36px minimum height.

**`src/components/layout/Sidebar.tsx`** — Collapsible sidebar (56px collapsed / 220px expanded) with `transition-all duration-200 ease-in-out`. Mouse enter/leave drives collapse state. Contains logo area, 4 nav items (Pipeline/Workflow, Themes/Palette, Logs/ScrollText, Settings/Settings), and HealthDot in footer. `<nav aria-label="Main navigation">`.

**`src/components/layout/AppShell.tsx`** — Root layout with `<Sidebar />` and `<main>` content area. Reads `status === 'error'` from store to conditionally render `<GatewayBanner />` above the `<Outlet />`.

**`src/components/health/HealthDot.tsx`** — 8px dot with `bg-[#3DA97C]` (connected), `bg-[#D4891A] animate-health-pulse` (connecting), `bg-[#C0392B]` (error). Wrapped in shadcn Tooltip with contextual text. Badge label shown when sidebar expanded. `role="status"` and `aria-live="polite"`.

**`src/components/health/GatewayBanner.tsx`** — Full-width alert with `bg-[#3A1810]`, `border-[#C0392B]/40`, AlertCircle icon, "Gateway Unreachable" heading, descriptive body text. Only renders when `status === 'error'`.

**View stubs**: PipelineView ("Workflow runner coming in Phase 2."), ThemesView ("Theme browser coming in Phase 3."), LogsView ("Activity logs coming in Phase 4."). All use `text-sm text-[#8A9BA8]` centered text.

**`src/main.tsx`** updated with `<HashRouter>` wrapper. **`src/App.tsx`** updated with `Routes`/`Route` tree under `AppShell`, KV Store config load on mount, and `useGatewayHealth()` call. **`src/index.css`** updated with `@keyframes health-pulse` and `.animate-health-pulse` class (CSP-safe external CSS).

### Task 3: Settings view with form, save, and test connection

**`src/components/settings/SettingsForm.tsx`** — Form with two fields (gateway URL with `type="url"`, auth token with `type="password"` and Eye/EyeOff toggle). Test Connection button pings `/ui/health` and shows latency toast. Save Settings button calls `saveGatewayConfig` then `setConfig` on the Zustand store. State-based toast system renders at bottom-right with `CheckCircle` (success) or `XCircle` (error) icon and 3s auto-dismiss. All colors use Tailwind arbitrary values — no inline styles.

**`src/views/SettingsView.tsx`** — Composes `SettingsForm` inside a `max-w-2xl` container with "Settings" heading and subtitle copy matching UI-SPEC exactly.

### Task 4 (Checkpoint — Auto-approved)

Build verified: `npm run build` succeeded, 1911 modules transformed, output to `appserver/static/ui/`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] base-ui TooltipTrigger does not support `asChild` prop**
- **Found during:** Task 3 build (`npm run build`)
- **Issue:** `Property 'asChild' does not exist on type 'IntrinsicAttributes & Props<unknown>'` — `@base-ui/react` Tooltip.Trigger renders as a native `<button>` and does not accept an `asChild` prop like Radix UI components do
- **Fix:** Removed `asChild` and moved semantic attributes (`role="status"`, `aria-live="polite"`, `aria-label`, `className`) directly onto `TooltipTrigger`
- **Files modified:** `src/components/health/HealthDot.tsx`
- **Commit:** fe163cc

**2. [Rule 2 - Missing error handling] getGatewayConfig promise rejection not handled in App.tsx**
- **Found during:** Task 2 review — the plan's App.tsx snippet called `.then()` without `.catch()`
- **Fix:** Added `.catch(() => {})` to silence the rejection gracefully when the KV Store is unavailable (e.g., outside Splunk context during development)
- **Files modified:** `src/App.tsx`
- **Commit:** d8e4296

## Known Stubs

The following views are intentional stubs per plan specification — they display Phase 2/3/4 placeholder text and will be replaced in subsequent phases:

| File | Stub text | Planned replacement |
|------|-----------|---------------------|
| `src/views/PipelineView.tsx` | "Workflow runner coming in Phase 2." | Full workflow runner (Phase 2) |
| `src/views/ThemesView.tsx` | "Theme browser coming in Phase 3." | 3D theme carousel (Phase 3) |
| `src/views/LogsView.tsx` | "Activity logs coming in Phase 4." | Activity logs dashboard (Phase 4) |

These stubs do not prevent Plan 03's goal (UI shell with sidebar, routing, health, and settings) from being achieved.

## Commits

| Hash | Task | Description |
|------|------|-------------|
| e989ef0 | Task 1 | feat(01-03): add gateway store, KV Store API, and health polling hook |
| d8e4296 | Task 2 | feat(01-03): build layout shell, health components, view stubs, and routing |
| fe163cc | Task 3+4 | feat(01-03): build settings form with gateway connection, save, and test |

## Self-Check: PASSED

- [x] `src/stores/gatewayStore.ts` — exists, contains `useGatewayStore = create<GatewayState>` and `ConnectionStatus`
- [x] `src/lib/splunk.ts` — exists, contains `getGatewayConfig`, `saveGatewayConfig`, `credentials: 'include'`, KV Store path
- [x] `src/hooks/useGatewayHealth.ts` — exists, contains fetch to `/ui/health`, `setInterval` polling
- [x] `src/components/layout/AppShell.tsx` — exists, exports `AppShell`
- [x] `src/components/layout/Sidebar.tsx` — contains `aria-label="Main navigation"`, widths 56 and 220
- [x] `src/components/layout/NavItem.tsx` — contains `NavLink` and `aria-label`
- [x] `src/components/health/HealthDot.tsx` — contains `#3DA97C`, `role="status"`, `aria-live="polite"`
- [x] `src/components/health/GatewayBanner.tsx` — contains "Gateway Unreachable" and `#3A1810`
- [x] `src/views/PipelineView.tsx` — contains "Workflow runner coming in Phase 2."
- [x] `src/views/ThemesView.tsx` — contains "Theme browser coming in Phase 3."
- [x] `src/views/LogsView.tsx` — contains "Activity logs coming in Phase 4."
- [x] `src/main.tsx` — contains `HashRouter`
- [x] `src/App.tsx` — contains `<Route path="/settings"`, `getGatewayConfig` call, `useGatewayHealth`
- [x] `src/components/settings/SettingsForm.tsx` — contains `saveGatewayConfig`, `useGatewayStore`, `type="password"`, `Eye`/`EyeOff`, "Test Connection", "Save Settings", `bg-[#62929E]`, `/ui/health`, "Connection successful", "Settings saved"
- [x] `src/views/SettingsView.tsx` — contains "Settings", "Configure the gateway endpoint and authentication token.", "Gateway Connection"
- [x] `npm run build` passes — ✓ built in 1.17s
- [x] No `style={{` in any .tsx file
- [x] Commits e989ef0, d8e4296, fe163cc exist in git log
