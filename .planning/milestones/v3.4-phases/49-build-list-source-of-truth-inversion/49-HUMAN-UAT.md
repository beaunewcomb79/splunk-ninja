---
status: partial
phase: 49-build-list-source-of-truth-inversion
source: [49-VERIFICATION.md]
started: 2026-04-23T00:00:00Z
updated: 2026-04-23T00:00:00Z
---

## Current Test

[awaiting human testing — deferred to end of autonomous run]

## Tests

### 1. Banner first-load rendering
expected: On first visit to Dashboards page with no `ninja.builds.banner_dismissed` in localStorage, a dismissable banner appears with copy "Showing ninja-built dashboards only." and a Show-all action.
result: [pending]

### 2. Segmented filter toggle default state
expected: "Ninja built" option is highlighted/selected by default; clicking "All" switches; selection persists in `localStorage["ninja.builds.filter"]`.
result: [pending]

### 3. Filter hides registry rows
expected: With filter = "Ninja built", registry-only views (control_plane, splunk_health_command_center, foobar-foobar, kri-dashboard, etc.) are hidden from the list.
result: [pending]

### 4. "All" reveals all rows
expected: Switching to "All" reveals every on-disk view — row count matches manual count of `.xml` files in `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` (≥18 rows expected).
result: [pending]

### 5. Null-sentinel date on registry rows (Pitfall 4 visual guard)
expected: Registry-only rows render `—` (em dash) in the Date column, NOT a reloaded Splunk `updated` timestamp masquerading as a creation date. Ninja-built rows continue to show `created_at` as human-readable date.
result: [pending]

### 6. localStorage persistence across reload
expected: Refresh the page; filter and banner-dismiss state restore from localStorage (no flash-of-unfiltered).
result: [pending]

### 7. Banner dismissal permanence
expected: Click "Dismiss" on banner; banner hides; `localStorage["ninja.builds.banner_dismissed"] === "true"`; reloading the page does NOT re-show the banner.
result: [pending]

### 8. Filter-aware empty state + Show-all link
expected: If no ninja-built builds exist (fresh KV), empty state renders "No ninja-built dashboards yet" with a functional "Show all" link that flips filter to "all" and reveals registry rows.
result: [pending]

### 9. Phase 43 reactive refresh end-to-end
expected: Trigger a live `/dash:studio:create` build. On SSE `complete`, the new row appears in the builds list within 2 seconds WITHOUT a manual refresh. Same for error-with-outputs branch. Phase 43's `bumpBuildListVersion()` path unchanged.
result: [pending]

### 10. Row count parity (ROADMAP SC 3)
expected: Count live dashboards on disk (`ls /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/*.xml | wc -l`). With filter = "All", the UI row count matches on-disk count exactly. No registry row orphaned server-side.
result: [pending]

## Summary

total: 10
passed: 0
issues: 0
pending: 10
skipped: 0
blocked: 0

## Gaps
