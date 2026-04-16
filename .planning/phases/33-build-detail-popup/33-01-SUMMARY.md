---
phase: 33
plan: "01"
subsystem: ui
tags: [react, popup, modal, builds, dashboard]
dependency_graph:
  requires: [BuildsSection, NinjaHero, BuildRecord, parseDashboardPath]
  provides: [BuildDetailPopup]
  affects: [DashboardsView builds section]
tech_stack:
  added: []
  patterns: [glass-modal overlay, framer-motion, keyboard dismiss, backdrop dismiss]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
decisions:
  - Used parseDashboardPath to derive splunkApp and viewName from file_path for the View button URL
  - Splunk URL pattern is /en-US/app/{app}/{viewName} (consistent with Splunk Web navigation)
  - Removed redundant useGatewayStore destructure from useWorkflowSSE that shadowed function parameters
metrics:
  duration: "8m"
  completed: "2026-04-13"
  tasks_completed: 1
  files_changed: 3
---

# Phase 33 Plan 01: Build Detail Popup Summary

Glass-modal popup for build rows in BuildsSection — NinjaHero header, full metadata, View button active and Update/Fix/Publish grayed.

## What Was Built

`BuildDetailPopup` component renders as a fixed overlay with:
- Framer Motion entrance animation (y+24 → 0, scale 0.97 → 1)
- Backdrop (`bg-black/60`) dismisses on click
- Escape key listener dismisses via `useEffect`
- X button in header corner
- `NinjaHero` (64px) alongside dashboard name, version/theme badges, project
- Metadata grid: prompt summary, version, theme, project, formatted timestamp, file path (monospace), Splunk view link
- **View** button: accent-colored `<a>` tag opening `/en-US/app/{app}/{viewName}` in new tab
- **Update / Fix / Publish**: disabled `<button>` elements with `opacity-50 cursor-not-allowed` and `title="Coming soon"`

`BuildsSection` changes:
- Added `selectedBuild: BuildRecord | null` state
- Each `<tr>` gains `onClick`, `onKeyDown` (Enter/Space), `role="button"`, `tabIndex={0}`, `aria-label`
- Hover color bumped from `white/[0.03]` to `white/[0.06]` for clickability affordance
- `BuildDetailPopup` rendered at bottom of component when `selectedBuild` is non-null

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed duplicate identifier TS error in useWorkflowSSE**
- **Found during:** npm run build (pre-existing, blocked clean compilation)
- **Issue:** `useGatewayStore` was destructured for `gatewayUrl` and `authToken` on line 112, but those names were already function parameters (lines 94/96). TypeScript reported TS2300 duplicate identifier errors.
- **Fix:** Removed the redundant `const { gatewayUrl, authToken } = useGatewayStore()` destructure and unused import. The hook already receives both values as parameters and passes them through correctly.
- **Files modified:** `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts`
- **Commit:** ba82872

## Known Stubs

None — View button is fully wired. Update/Fix/Publish are intentionally disabled placeholders per BLD-12.

## Self-Check: PASSED
- `BuildDetailPopup.tsx` exists at expected path
- `BuildsSection.tsx` contains `selectedBuild` state and `BuildDetailPopup` render
- `useWorkflowSSE.ts` no longer has duplicate identifier errors
- Build output: `✓ built in 2.21s` with zero TypeScript errors
- Commit ba82872 confirmed in git log
