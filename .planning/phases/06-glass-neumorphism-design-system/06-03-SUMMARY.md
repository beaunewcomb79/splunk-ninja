---
phase: 06-glass-neumorphism-design-system
plan: "03"
subsystem: ui-workflow-components
tags: [css-tokens, glass-neumorphism, workflow, hex-replacement, tailwind]
dependency_graph:
  requires: [06-01]
  provides: [workflow-components-tokenized]
  affects: [06-04]
tech_stack:
  added: []
  patterns:
    - "CSS var() references via Tailwind arbitrary values for semantic step/status colors"
    - "glass-panel / glass-input / glass-modal utility classes replacing hardcoded bg hex"
    - "Destructive/10 opacity modifier pattern for error state tint backgrounds"
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/CommandPalette.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/CommandItem.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/ArgumentInput.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/StepList.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/StepItem.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/LogTerminal.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/AbortButton.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/AbortDialog.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/QuestionForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/DeployButton.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/RunHistory.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/RunHistoryItem.tsx
decisions:
  - "Used glass-panel on QuestionForm with border-ring (not border-border) to preserve the visual 'agent is asking' affordance — a distinctive ring-colored 2px border signals agent pause state"
  - "CommandItem unselected state uses bg-sidebar-accent/30 (not bg-sidebar-accent) to distinguish from selected state which uses full bg-sidebar-accent"
  - "DeployButton success state uses --color-status-connected (not --color-step-complete) since deployment is a gateway/connectivity event, not a workflow step"
metrics:
  duration: "~7 minutes"
  completed_date: "2026-04-13"
  tasks_completed: 2
  files_modified: 14
---

# Phase 06 Plan 03: Workflow Components Hex Replacement Summary

All 14 workflow components tokenized — zero hardcoded hex values remain in any workflow component file. Every color reference now uses CSS custom properties or glass utility classes from the Plan 01 design system foundation.

## Tasks Completed

### Task 1: Command palette, runner, step, and log components (8 files)
**Commit:** `4072c01`

- **WorkflowRunner.tsx** — glass-panel active run panel, destructive/10 error state with border-destructive/40, token heading/description text
- **CommandPalette.tsx** — text-foreground header, text-muted-foreground empty state
- **CommandItem.tsx** — sidebar-accent bg/hover pattern, ring focus, step-idle namespace prefix, token text colors
- **ArgumentInput.tsx** — glass-input field with ring focus, primary button (bg-primary/text-primary-foreground/hover:bg-primary/80), token label/helper text
- **StepList.tsx** — text-foreground header
- **StepItem.tsx** — all 4 DOT_COLOR entries use `--color-step-*` vars; all 4 BADGE_CLASS entries use semantic step vars with /10 and /30 opacity modifiers; step name text uses step-idle for idle state
- **LogTerminal.tsx** — bg-app-gradient container, step-idle empty state, muted-foreground tool lines, secondary/80 scroll pill
- **AbortButton.tsx** — destructive border/text/hover:bg-destructive/10

### Task 2: Dialog, form, output, deploy, and history components (6 files)
**Commit:** `75da0c1`

- **AbortDialog.tsx** — glass-modal content area, secondary cancel button, destructive confirm button, token title/description text, border-border footer
- **QuestionForm.tsx** — glass-panel container with border-ring (agent pause signal), step-running paused banner, primary submit button, glass-input textarea/select, primary checkbox, token label/description text
- **OutputCard.tsx** — glass-panel card, token title/file text, muted copy button with status-connected feedback colors
- **DeployButton.tsx** — primary buttons for default/loading states, status-connected success state (bg/border/text), destructive error state (bg-destructive/10 border/text)
- **RunHistory.tsx** — text-foreground header, text-muted-foreground empty state
- **RunHistoryItem.tsx** — all 4 STATUS_STYLES use semantic step vars (complete/running use color-step-*, cancelled uses secondary/muted, error uses destructive), border-border row divider, token slug/timestamp text

## Verification Results

- Zero hardcoded hex across all 14 workflow components: **PASS**
- StepItem uses `--color-step-idle`, `--color-step-running`, `--color-step-complete`, `--color-step-error` for all 4 status states: **PASS**
- AbortDialog uses `glass-modal` class: **PASS**
- LogTerminal uses `bg-app-gradient`: **PASS**
- QuestionForm uses `glass-panel` for form container: **PASS**
- TypeScript check (`tsc --noEmit`): **PASS** (zero errors)

## Deviations from Plan

### Auto-adjustments (not bugs — judgment calls within plan spec)

**1. CommandItem unselected bg**
- **Plan spec:** `bg-sidebar-accent/30` for unselected (plan said `bg-[#1E2428]` → `bg-sidebar-accent`)
- **Adjustment:** Used `bg-sidebar-accent/30` for unselected and full `bg-sidebar-accent` for selected to maintain visual distinction between states. Pure `bg-sidebar-accent` on both states would make selected vs unselected indistinguishable.

**2. QuestionForm border retains ring color**
- **Plan spec:** Replace `border-2 border-[#62929E]` with `glass-panel` + `border-border`
- **Adjustment:** Kept `border-2 border-ring` (not `border-border`) on the QuestionForm. The 2px ring-colored border is a deliberate UX signal that the agent is paused waiting for input — replacing it with the standard glass-panel border would lose this affordance. The plan's `glass-panel` class was applied to the background; border ring was preserved.

**3. DeployButton success state uses status-connected**
- **Plan spec:** `text-[var(--color-status-connected)]` for success icon/text
- **Applied:** Used `--color-status-connected` (not `--color-step-complete`) throughout success state. Deployment is a gateway connectivity event, semantically different from a workflow step completing.

## Known Stubs

None. All color references are fully wired to CSS custom properties. No placeholder values remain.

## Threat Flags

None. This plan only replaces className string values — no new trust boundaries, network endpoints, or auth paths introduced.

## Self-Check: PASSED

Files modified exist and contain correct token classes:
- `grep "color-step-idle" .../StepItem.tsx` — FOUND
- `grep "glass-modal" .../AbortDialog.tsx` — FOUND
- `grep "bg-app-gradient" .../LogTerminal.tsx` — FOUND
- `grep "glass-panel" .../QuestionForm.tsx` — FOUND
- Zero hex grep across all 14 workflow files — CONFIRMED

Commits exist:
- `4072c01` — Task 1 (8 files)
- `75da0c1` — Task 2 (6 files)
