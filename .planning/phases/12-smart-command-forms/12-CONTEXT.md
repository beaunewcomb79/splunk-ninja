# Phase 12: Smart Command Forms - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped per user request — fully autonomous)

<domain>
## Phase Boundary

Replace the generic CommandForm (freeform ARGUMENTS text box + theme dropdown) with a dispatch table routing each command slug to a command-specific form component. Build DashboardFilePicker shared component and 8 per-command smart forms (create, update, deploy, validate, optimize, theme, pull, review).

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion. Key research findings:

- Static `COMMAND_FORM_SPEC` dispatch table — `getCommandForm(slug)` maps to per-command components
- `DashboardFilePicker` shared component — dropdown of dashboard JSON files from `/ui/context` endpoint (extend to return `dashboards: string[]`)
- Each form implements `SmartFormProps` interface (command, onBack, onRun) — identical to existing CommandForm contract
- DashboardsView changes by one line — CommandForm import becomes dispatch call
- All forms use glass design system (glass-panel, glass-input, existing tokens)
- Forms assemble CLI argument strings that the gateway passes to Claude commands

### Per-Command Form Fields (from research)
- **create**: prompt textarea + optional app dropdown + optional theme dropdown
- **update**: dashboard file picker + change description textarea
- **deploy**: dashboard file picker + app dropdown + dark/light toggle
- **validate**: dashboard file picker + live validation toggle
- **optimize**: dashboard file picker
- **theme**: dashboard file picker + theme dropdown or prompt for new theme
- **pull**: app dropdown + dashboard name text input
- **review**: dashboard file picker

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

- No generic ARGUMENTS textarea should remain after this phase
- Each command gets a purpose-built form that makes sense for its specific parameters
- DashboardFilePicker is reused by 6 of 8 forms

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>
