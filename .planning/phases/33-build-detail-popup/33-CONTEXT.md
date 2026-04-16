# Phase 33: Build Detail Popup - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (frontend phase)

<domain>
## Phase Boundary

Clicking a build row in BuildsSection opens a glass-modal popup with Ninja hero, full metadata, and 4 action buttons: View (active), Update (grayed), Fix (grayed), Publish (grayed).

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
- Glass-modal popup (same pattern as interview overlay — fixed position, backdrop, centered)
- Ninja hero image in the popup header (reuse NinjaHero component from interview)
- Metadata: dashboard name, version, theme, project, prompt summary, file path, date, Splunk link
- View button: opens /app/<splunk_app_target>/<viewName> in new tab
- Update/Fix/Publish: disabled buttons with "Coming soon" tooltip
- Dismiss on outside click, Escape key, or X button
- BuildsSection manages selectedBuild state and passes it to the popup

</decisions>

<code_context>
## Existing Code Insights

- NinjaHero component at src/components/interview/NinjaHero.tsx
- Glass-modal pattern: fixed inset-0 z-50 with bg-black/60 backdrop + centered glass-modal panel
- BuildRecord type in splunk.ts
- parseDashboardPath in splunk.ts for constructing Splunk URLs

</code_context>

<specifics>
## Specific Ideas

None beyond requirements.

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>
