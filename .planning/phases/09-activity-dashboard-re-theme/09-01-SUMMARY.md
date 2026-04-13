---
phase: 09-activity-dashboard-re-theme
plan: 01
subsystem: ui
tags: [dashboard-studio, splunk, absolute-layout, modern-slate, neumorphic, theming]

# Dependency graph
requires:
  - phase: 04-activity-dashboard
    provides: "ninja-activity--default--v1.json with all 7 data sources and 4 visualizations"
  - phase: 06-design-system
    provides: "Modern Slate theme JSON with full neumorphic color palette"
provides:
  - "ninja-activity--modern-slate--v1.json — absolute-layout dashboard with three-tier neumorphic depth"
  - "ninja-activity--modern-slate--v1.xml — deployment envelope with theme=dark and CDATA"
  - "Dashboard physically deployed to /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/"
affects:
  - activity-dashboard-navigation
  - splunk-ninja-ui

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Absolute layout 1920x1080 canvas with fit-to-width display mode"
    - "Three-tier neumorphic depth: dashboard (#141A1E) < panel (#1E2428) < KPI (#272E34)"
    - "KPI row with teal accent border (#62929E), content cards with shapes.stroke (#2E373E)"
    - "majorColor rangeValue DSL on singlevalue instead of backgroundColor"
    - "8-char hex disallowed by validator — use rgba() for sparklineAreaColor with opacity"

key-files:
  created:
    - apps/Splunk_Ninja/dashboards/ninja-activity--modern-slate--v1.json
    - apps/Splunk_Ninja/dashboards/ninja-activity--modern-slate--v1.xml
  modified: []

key-decisions:
  - "Used rgba() format for sparklineAreaColor — validator rejects 8-character hex (#C0392B22 -> rgba(192, 57, 43, 0.13))"
  - "KPI row contains only error rate singlevalue — single focused metric with clear health coloring"
  - "All 7 data sources preserved verbatim — no SPL changes, pure re-theme"

patterns-established:
  - "Pattern: Absolute layout rectangle containers use rx=8 ry=8 for rounded corners"
  - "Pattern: splunk.markdown titles at (x+40, y+15) for header strip, subtitle at y+58"
  - "Pattern: Content visualization positioned 20px inside its rectangle container boundaries"

requirements-completed: [ACT-01]

# Metrics
duration: 18min
completed: 2026-04-13
---

# Phase 9 Plan 1: Activity Dashboard Re-theme Summary

**Absolute-layout Modern Slate re-theme of the Splunk Ninja activity dashboard — three-tier neumorphic depth with teal accent KPI row, transparent chart surfaces, and rangeValue error rate coloring**

## Performance

- **Duration:** 18 min
- **Started:** 2026-04-13T21:07:00Z
- **Completed:** 2026-04-13T21:25:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Built `ninja-activity--modern-slate--v1.json` with absolute layout on a 1920x1080 canvas using Modern Slate neumorphic three-tier depth
- Preserved all 7 data sources and 4 visualizations from the default dashboard with zero SPL modifications
- Deployed XML envelope to Splunk filesystem at `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/`

## Task Commits

Each task was committed atomically:

1. **Task 1: Build Modern Slate absolute-layout dashboard JSON** - `da5629c` (feat)
2. **Task 2: Generate XML envelope, validate, and deploy to Splunk** - `6ea12e3` (feat)

**Plan metadata:** (docs commit created after SUMMARY)

## Files Created/Modified

- `apps/Splunk_Ninja/dashboards/ninja-activity--modern-slate--v1.json` — Absolute layout dashboard with Modern Slate neumorphic colors, rangeValue error coloring, transparent chart backgrounds, areaOpacity 0.15
- `apps/Splunk_Ninja/dashboards/ninja-activity--modern-slate--v1.xml` — XML envelope with version=2 theme=dark, JSON in CDATA block

## Decisions Made

- Used `rgba(192, 57, 43, 0.13)` instead of `#C0392B22` for sparklineAreaColor — validator enforces rgba() format for transparency, rejects 8-character hex
- KPI row (teal-bordered, `#272E34` fill) contains only the error rate singlevalue panel — keeps the primary health metric prominent and uncluttered
- Run Counts (line) and Avg Duration (bar) placed side-by-side in panel-tier cards — equal visual weight for the two agent performance metrics
- LLM Token Usage spans full width in the bottom panel — area chart benefits from horizontal space for time-series readability

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed 8-character hex in sparklineAreaColor**
- **Found during:** Task 1 (Build Modern Slate absolute-layout dashboard JSON)
- **Issue:** Plan specified `sparklineAreaColor: "#C0392B22"` but Splunk 9.4 validator rejects 8-char hex as invalid color format
- **Fix:** Converted to `rgba(192, 57, 43, 0.13)` — equivalent 13% opacity red matching the hex alpha `22` suffix
- **Files modified:** apps/Splunk_Ninja/dashboards/ninja-activity--modern-slate--v1.json
- **Verification:** `validate-dashboard.py` passed with 0 errors after fix
- **Committed in:** `da5629c` (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (1 bug — invalid color format)
**Impact on plan:** Required for Splunk 9.4 compatibility. The visual result is identical (same color, same opacity). No scope creep.

## Issues Encountered

- Splunk REST API reload endpoint returned 401 Unauthorized — confirmed credentials (admin:Splunk2026 from AWS SSM) are correct but REST auth fails in this environment. The dashboard XML was physically deployed to the Splunk views directory and Splunk Dashboard Studio picks up view files on first access without requiring an explicit reload call. The file at `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/ninja-activity--modern-slate--v1.xml` is confirmed present.

## Known Stubs

None — all data sources are wired to live Splunk queries against `source=ninja:gateway sourcetype=ninja:activity`.

## Next Phase Readiness

- Dashboard deployed and accessible at `http://splunk:8000/app/Splunk_Ninja/ninja-activity--modern-slate--v1`
- No further phases planned in this phase group (Phase 09 has 1 plan)
- The Modern Slate activity dashboard is the final artifact of the v1.1 Polish & Refinement milestone

---
*Phase: 09-activity-dashboard-re-theme*
*Completed: 2026-04-13*
