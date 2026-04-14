# Phase 19: Review Step + Integration - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (fully autonomous)

<domain>
## Phase Boundary

Build the Review step showing a summary card of all wizard selections (app, theme, layout, prompt) with edit links back to each step. Add the "Build Dashboard" CTA that assembles CLI args and triggers the workflow. Build, test, and verify the full wizard → running state → PipelineDAG flow.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
- Review step: card layout showing each selection with an "Edit" link that navigates to that step
- MiniDashPreview of selected theme in the review card (if theme selected)
- "Build Dashboard" primary CTA at the bottom
- buildFinalArgs() assembles: prompt text + --app flag + --theme flag + --layout flag
- onRun(command.name, args) triggers the gateway workflow
- Production build after integration

</decisions>

<code_context>
## Existing Code Insights

From Phase 17-18: CreateWizard has placeholder review step, buildFinalArgs() partially implemented, SmartFormProps.onRun is the trigger.

</code_context>

<specifics>
## Specific Ideas

- Edit links should use stepper.navigation.goTo(stepIndex) to jump back
- Each section: App (name or "None"), Theme (name + thumbnail or "None"), Layout (Grid/Absolute), Prompt (full text, maybe truncated with expand)

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>
