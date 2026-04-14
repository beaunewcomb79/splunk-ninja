---
phase: 17-wizard-scaffold-core-steps
plan: "01"
subsystem: ui
tags: [wizard, stepper, framer-motion, react, typescript]
dependency_graph:
  requires: []
  provides:
    - CreateWizard component (wizard shell with 5-step state machine)
    - StepIndicator component (animated active pill)
    - "@stepperize/react package installed"
  affects:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/ (plan 02 wires in CreateWizard)
tech_stack:
  added:
    - "@stepperize/react ^6.1.0 — headless step state machine for wizard"
  patterns:
    - "defineStepper + useStepper hook for step navigation"
    - "AnimatePresence mode=wait + motion.div keyed by step id for slide transitions"
    - "Framer Motion layoutId for animated active pill in StepIndicator"
    - "Local useState for wizard state (not workflowStore — transient pre-run data)"
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/StepIndicator.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/package.json
decisions:
  - "useStepper hook from defineStepper used without Scoped wrapper — direct hook call in component body"
  - "STEPS exported from defineStepper call passed directly to StepIndicator for step labels"
  - "stepper.state.current.index used for currentIndex to avoid Array.indexOf cost"
  - "PlaceholderStep subcomponent keeps switch statement clean; Plan 02 replaces per-step renders"
  - "Review step Build Dashboard button is disabled (placeholder) — enabled in Phase 19"
metrics:
  duration: "~4 minutes"
  completed: "2026-04-14T22:02:20Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 2
  files_modified: 1
---

# Phase 17 Plan 01: Wizard Scaffold + Core Steps Summary

**One-liner:** 5-step wizard shell using @stepperize/react defineStepper with Framer Motion AnimatePresence slide transitions and animated layoutId StepIndicator.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Install @stepperize/react | 2c5c4ea | package.json |
| 2 | Build CreateWizard + StepIndicator | 220cab9 | wizard/CreateWizard.tsx, wizard/StepIndicator.tsx |

## What Was Built

### @stepperize/react v6.1.0

Installed as the only new dependency for Phase 17. The library provides a headless `defineStepper` function that returns a `useStepper` hook for managing step navigation state. The API uses `stepper.state` (current step data, index, isFirst, isLast) and `stepper.navigation` (next, prev, goTo, reset).

### StepIndicator.tsx

Horizontal 5-step progress indicator with:
- Numbered circles (1-5) with labels beneath
- `motion.span` with `layoutId="wizard-active-step"` — Framer Motion animates the accent pill sliding between steps
- Completed steps (index < currentIndex): `Check` icon from lucide-react
- Active step: number on top of animated pill background
- Future steps: number with `text-muted-foreground`
- Connecting lines (`h-[1px]`) between circles colored `bg-primary` for completed segments
- Uses design system tokens only — no hardcoded hex colors

### CreateWizard.tsx

Wizard shell implementing the `SmartFormProps` interface (`command`, `onBack`, `onRun`):
- `defineStepper` creates the step machine with 5 steps: app, theme, layout, prompt, review
- `WizardData` state in local `useState` (not workflowStore per ARCHITECTURE.md Anti-Pattern 1)
- `selectedApp` initialized from `useWorkflowStore` for FRM-22 sticky selection
- `selectedLayout` defaults to `'absolute'` per WIZ-09
- Back button behavior: calls `onBack()` on first step, `stepper.navigation.prev()` otherwise
- `AnimatePresence mode="wait"` wraps `motion.div key={stepId}` with slide animation (x: 20→0→-20, opacity 0→1→0, 0.18s)
- `StepIndicator` receives `STEPS` array (from defineStepper) and `stepper.state.current.index`
- All 5 steps render `PlaceholderStep` subcomponents — Plan 02 wires layout+prompt, Phase 18 wires app+theme
- `buildFinalArgs()` assembles CLI args string from wizardData fields
- Import from `'framer-motion'` (not `'motion/react'`) per project convention

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

| Stub | File | Line | Reason |
|------|------|------|--------|
| "App selector — Phase 18" placeholder | CreateWizard.tsx | ~108 | App selector step content deferred to Phase 18 |
| "Theme picker — Phase 18" placeholder | CreateWizard.tsx | ~117 | Theme picker step content deferred to Phase 18 |
| "Layout picker — wired in Plan 02" placeholder | CreateWizard.tsx | ~126 | Layout step real content in Plan 17-02 |
| "Prompt step — wired in Plan 02" placeholder | CreateWizard.tsx | ~135 | Prompt step real content in Plan 17-02 |
| "Review — Phase 19" placeholder + disabled Build button | CreateWizard.tsx | ~143 | Review step deferred to Phase 19 |

These stubs are intentional per the plan's phased scope. Plan 17-02 wires layout+prompt; Phase 18 wires app+theme; Phase 19 wires review.

## Threat Flags

None — no new network endpoints, auth paths, or file access patterns introduced. All state is local to component; no secrets handled.

## Self-Check: PASSED

- [x] `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx` — FOUND
- [x] `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/StepIndicator.tsx` — FOUND
- [x] Commit `2c5c4ea` — FOUND (feat(17-01): install @stepperize/react v6.1.0)
- [x] Commit `220cab9` — FOUND (feat(17-01): build CreateWizard shell and StepIndicator components)
- [x] TypeScript compiles without errors
