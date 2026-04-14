# Phase 17: Wizard Scaffold + Core Steps - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped per user request — fully autonomous)

<domain>
## Phase Boundary

Install @stepperize/react, create the CreateWizard component with a multi-step state machine (App → Theme → Layout → Prompt → Review), animated step transitions via Framer Motion, persistent wizard state across back/forward navigation, layout step (Grid/Absolute with visual previews, default Absolute), prompt step (large textarea with 20-char minimum gate), and wire into the existing dispatch table replacing CreateForm.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion. Key research findings:

- Install `@stepperize/react` for headless step state machine
- Wizard state in local useState (not workflowStore) — transient pre-run state
- Wire into dispatch table via 1-line change in forms/index.ts
- SmartFormProps interface (command, onBack, onRun) is the only contract
- AnimatePresence mode="wait" + motion.div keyed by step index for transitions
- Layout step: two visual cards (Grid icon + Absolute icon), default Absolute
- Prompt step: Textarea with placeholder tips, 20-char forward gate
- Step indicator: horizontal progress dots or numbered steps with Framer Motion layoutId

</decisions>

<code_context>
## Existing Code Insights

Codebase context gathered from milestone-level research.

</code_context>

<specifics>
## Specific Ideas

- No modal wrapper — wizard renders inline in the form state of DashboardsView
- Back button at every step (per SmartFormProps.onBack for first step → back to grid)

</specifics>

<deferred>
## Deferred Ideas

- App selector (Phase 18)
- Theme picker (Phase 18)
- Review step (Phase 19)

</deferred>
