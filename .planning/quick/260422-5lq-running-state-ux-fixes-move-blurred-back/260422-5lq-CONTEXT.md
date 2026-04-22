# Quick Task 260422-5lq: Running-state UX fixes — Context

**Gathered:** 2026-04-22
**Status:** Ready for planning

<domain>
## Task Boundary

Three running-state UX issues during an in-progress dashboard build:

1. **Blurred background placement** — The `ConstructionPreview` skeleton currently renders as a blurred backdrop BEHIND the pipeline/question overlay. User wants it moved so it sits BELOW the pipeline+question content in document flow (not behind).
2. **Click-dismiss bug** — When the agent asks a mid-build question, clicking anywhere inside the question card (e.g. trying to select a theme) unmounts/dismisses the entire question box.
3. **Theme re-prompt** — The builder asks a theme-selection question even when the user already provided a theme (either `--theme <name>` in CLI args or via the form's theme dropdown).

All three live in the running-state flow of the Dashboards view. Scope is UI + whatever gateway/agent logic is needed to suppress the theme question.

</domain>

<decisions>
## Implementation Decisions

### Blurred background placement
- Move `ConstructionPreview` so it renders AFTER (below in document flow) the pipeline+question stack instead of as an `absolute` blurred backdrop.
- The running overlay currently uses `absolute inset-0` over a blurred `ConstructionPreview`. The fix reorders: pipeline + question render at the TOP of the running area (normal flow), `ConstructionPreview` appears below them as a decorative section — still blurred if desired, but not competing with the question.
- Keep the viewport min-height from quick 260422-3yz so the running area still has room.

### Theme flag handling
- **The builder MUST NEVER ask for a theme.**
- User's rationale: the form's theme dropdown options include both explicit themes AND "none" (no theme). So EVERY user intent is already captured — whether they picked a theme or explicitly opted out of one, the system always knows what the user wants. A theme question is redundant by construction.
- Implementation: suppress the theme-selection AskUserQuestion in the builder pipeline entirely. Whatever the current `--theme` value is (including when omitted/empty), honor it as final.
- If the dashboard-builder agent is the one asking, update the agent's instructions (`.claude/agents/dashboard-builder.md` or similar) to never ask a theme question. If the theme-builder subagent is the one asking, suppress there too. Trace the question's origin and kill it at the source — don't just hide it in UI.

### Click-dismiss bug
- Surgical fix: find the specific click handler or `AnimatePresence` trigger that's unmounting the QuestionForm on an inner click, and remove/scope it.
- Likely suspects: a dismiss-on-backdrop-click on the interview overlay pattern accidentally bleeding into the running overlay, or a parent form onClick, or a cascading click handler from CarouselInline.

### Claude's Discretion
- Exact UI styling of the below-flow ConstructionPreview (blur strength, opacity, spacing) — pick what reads well; user cares about stacking, not specific visuals.
- Whether to keep the error-display position unchanged — Claude's call; the error path wasn't flagged as broken.
- Whether to remove the "Back to form" button or keep it — keep unless it causes regressions.

</decisions>

<specifics>
## Specific Ideas

- The running overlay is in `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` around lines 336-434.
- `ConstructionPreview` is at `apps_source/Splunk_Ninja/ui-src/src/components/workflow/ConstructionPreview.tsx`.
- `QuestionForm` is at `apps_source/Splunk_Ninja/ui-src/src/components/workflow/QuestionForm.tsx`.
- `CarouselInline` (theme carousel inside theme questions) is at `apps_source/Splunk_Ninja/ui-src/src/components/themes/CarouselInline.tsx`.
- Theme arg flows: CommandForm builds `args` string (including `--theme <name>` when dropdown is non-empty) → DashboardsView.handleRun POSTs to `/ui/run` → gateway dispatches to `dash:studio:create` agent. The agent CLI command is defined in `.claude/commands/dash/studio/create.md`.
- Theme-question detection (UI-side) is in `QuestionForm.tsx` via `isThemeQuestion` — it only changes UI rendering. The actual question origin is a builder-agent AskUserQuestion call somewhere in the agent pipeline.

</specifics>

<canonical_refs>
## Canonical References

- Prior quick task 260422-3yz (viewport min-height fix) established the current running-state layout expectations.
- Prior quick task 260422-4hx (auto-return to grid on complete) sets precedent for workflow-store effects controlling page state.

</canonical_refs>
