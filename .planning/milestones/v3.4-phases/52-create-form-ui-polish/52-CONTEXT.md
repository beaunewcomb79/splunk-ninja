# Phase 52: Create Form + UI Polish - Context

**Gathered:** 2026-04-23
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped via workflow.skip_discuss)

<domain>
## Phase Boundary

The Create form is complete (name input + `--theme none`), project management feels native (auto-refresh + auto-select + close-on-select), and build-time agent questions never get buried behind pipeline layers.

Scope: CreateWizard name input; ThemePicker "No Theme" sentinel → `--theme none`; project wizard calls POST /ui/projects + refetch /ui/context + auto-select new project; AppCombobox close-on-select fix (use `onOpenChange`, NOT `onValueChange`); QuestionForm portal modal (centered, top z-index, backdrop, theme-inherited); animated construction preview moved below pipeline + question stack (not overlay); chat-bubble collision avoidance in PipelineDAG.

Out of scope: builder agent changes beyond accepting `--name`/`--theme none` args (Phase 48 already threaded).

</domain>

<decisions>
## Implementation Decisions

### Pre-pinned (from STATE.md + PITFALLS.md §Pitfall 7/9/10 + ROADMAP regression guards)
- ThemePicker "No Theme" sentinel: string `'none'` distinct from `null` — flows through `buildFinalArgs()` as `--theme none`
- Agent MUST NOT re-prompt for theme when `--theme none` present (preserve "NEVER ask the user to pick a theme" directive in `.claude/commands/dash/studio/create.md` — per Phase 48 changes + 5lq-C regression guard)
- Project creation: POST /ui/projects first; only resolve dialog after 200; then refetch /ui/context; auto-select in dropdown — UI state never leads filesystem
- AppCombobox close-on-select: use base-ui `onOpenChange` (NOT `onValueChange`) — typing must NOT close popup mid-letter (Pitfall 9)
- Question modal: render in portal, viewport-centered, top z-index, backdrop, theme-inherited, NOT clipped by any parent `overflow-hidden` (Pitfall 10) — use `BuildDetailPopup.tsx:86-106` as template
- Blurred preview: NOT `absolute inset-0` overlay — normal document flow BELOW pipeline/question stack (5lq-B regression — commit e873b96)
- Chat-bubble collision: ref-based measurement OR enforced `max-width` + `line-clamp` — no clipped text in PipelineDAG

### REGRESSION GUARDS (ROADMAP line 366-376 — MUST appear VERBATIM in plan headers + acceptance criteria)
- 3yz: `grep -c 'min-h-\[calc(100vh-96px)\]' apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` ≥ 1
- 4hx: `grep -c "phase === 'complete'" apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` ≥ 1 AND `grep -rc BuildStatsCard apps_source/Splunk_Ninja/ui-src/src/` == 0
- 5lq-A: `grep -c 'type="button"' apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCarousel.tsx` == 3
- 5lq-B: `grep -c 'absolute inset-0 z-20' apps_source/Splunk_Ninja/ui-src/appserver/static/js/bundle.js` == 0
- 5lq-C: `grep -c 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md` ≥ 1
- Bundle rebuild: mtime of `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` post-change; `_bump` executed
- Live mid-build question flow end-to-end screenshot
- AppCombobox keyboard-only Tab → ArrowDown → Enter closes popup

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx` — wizard shell with `buildFinalArgs()`
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx` — project combobox (HAS LOCAL MODIFICATIONS in initial git status — integrate/check before overwriting)
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx:86-106` — portal modal template to copy for QuestionForm
- `apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCarousel.tsx` — ThemePicker; type="button" x3 must be preserved
- `apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx` — chat-bubble rendering
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — running-state shell (question modal wrap point)
- `.claude/commands/dash/studio/create.md` — `NEVER ask the user to pick a theme` directive (Phase 48 changes present; preserve)
- Phase 51 POST /ui/projects endpoint (wave 1 of this autonomous run just shipped)
- Phase 51 `lib/format.ts` (just shipped)

### Established Patterns
- base-ui Popover / Combobox — use `onOpenChange` for dismissal
- base-ui Dialog pattern — BuildDetailPopup uses it with portal + centered layout
- localStorage persistence pattern (same as Phase 49 filter state)
- `useContext` for /ui/context fetch (already used for project list)

### Integration Points
- `buildFinalArgs()` → CLI arg string → agent via Phase 48 `--name`/`--theme` threading (shipped)
- `POST /ui/projects` → `/ui/context` refetch → dropdown state (shipped in Phase 51)
- SSE QuestionMessage → QuestionForm render → modal portal

</code_context>

<specifics>
## Specific Ideas

- Name input: right of project dropdown in CreateWizard step 1 or 2; flows through `buildFinalArgs()` as `--name <value>`
- Theme sentinel: `type Theme = string | 'none'`; ThemePicker exposes "No Theme" option → selects `'none'` → `buildFinalArgs()` emits `--theme none`
- Project auto-select: after POST /ui/projects 200, call `refetch()` on context, then `setSelectedProject(newProjectName)`, then close dialog
- AppCombobox fix: `onOpenChange={(open) => !open && closePopup()}` pattern; NEVER close in `onValueChange`
- QuestionForm portal wrapper: `<Portal><div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center">{form}</div></Portal>`
- PipelineDAG bubble collision: add `max-w-[calc(100%-40px)]` + `line-clamp-3` + ref-based y-offset measurement on overlap

</specifics>

<deferred>
## Deferred Ideas

- Full accessibility audit (focus trap, aria-live) — nice-to-have, not in ROADMAP SC
- Internationalization of question modal copy — not in scope

</deferred>
