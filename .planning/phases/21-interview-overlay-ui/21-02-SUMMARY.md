---
phase: 21-interview-overlay-ui
plan: "02"
subsystem: ui-react
tags: [interview, overlay, react, typescript, zustand, framer-motion]
dependency_graph:
  requires: [21-01]
  provides: [NinjaInterviewOverlay, UnderstandingCard, ClarifyingQuestionPanel, RefinedPromptCard, DashboardsView-interviewing-wired]
  affects: [DashboardsView, interviewStore-consumer]
tech_stack:
  added: []
  patterns: [AnimatePresence-phase-transitions, assembleRefinedPrompt-client-side, one-question-at-a-time]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/interview/NinjaInterviewOverlay.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/interview/UnderstandingCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/interview/ClarifyingQuestionPanel.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/interview/RefinedPromptCard.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
decisions:
  - "assembleRefinedPrompt() runs client-side on entering 'refining' phase via useEffect — no extra API call"
  - "handleBuildFromInterview accepts refinedPrompt string directly from overlay onBuild callback — cleaner than reading from store"
  - "ClarifyingQuestionPanel option buttons submit immediately on click (no submit button) — matches QuestionForm DB-10 pattern"
  - "AnimatePresence key uses currentQuestionIndex so each question gets its own fade transition"
metrics:
  completed: "2026-04-15"
  tasks_completed: 2
  files_changed: 5
  lines_added: 351
  commits: 2
---

# Phase 21 Plan 02: Interview Overlay UI Summary

**One-liner:** Four interview overlay components (NinjaInterviewOverlay, UnderstandingCard, ClarifyingQuestionPanel, RefinedPromptCard) wired into DashboardsView replacing the Plan 01 placeholder, delivering the complete AI interview UX.

## What Was Built

### Task 1: UnderstandingCard + NinjaInterviewOverlay container (commit c688f04)

**UnderstandingCard.tsx** (`src/components/interview/UnderstandingCard.tsx`):
- Renders 4 understanding sections: DATA SOURCES, VISUALIZATIONS, LAYOUT, FILTERS
- Each section has an uppercase label (`text-[12px] font-semibold text-muted-foreground uppercase tracking-wide`), a bullet list, and a `border-t border-border` divider between sections
- Header: "Here's what I understand..." in `text-[15px] font-semibold text-foreground`
- Accepts `understanding: UnderstandingSection` prop from interviewStore type

**NinjaInterviewOverlay.tsx** (`src/components/interview/NinjaInterviewOverlay.tsx`):
- Container orchestrating all interview phases via `interviewStore.phase` selector
- "Skip Interview" button in the header row at ALL phases (INT-09)
- `phase='loading'`: Loader2 spinner + "Ninja is reviewing your prompt..."
- `phase='ready' | 'answering'`: UnderstandingCard + ClarifyingQuestionPanel (current question)
- `phase='refining'`: UnderstandingCard + assembling spinner; `useEffect` fires `assembleRefinedPrompt()` and calls `setRefinedPrompt` to transition to `done`
- `phase='done'`: UnderstandingCard + RefinedPromptCard
- `phase='error'`: Destructive card with error message + "Try Again" button calling `onSkip`
- `AnimatePresence mode="wait"` with fade variants for smooth phase transitions
- `assembleRefinedPrompt()` builds: `originalPrompt + "\n\nAdditional context from interview:\n" + Q&A lines`

### Task 2: ClarifyingQuestionPanel + RefinedPromptCard + DashboardsView wiring (commit 92d7c82)

**ClarifyingQuestionPanel.tsx** (`src/components/interview/ClarifyingQuestionPanel.tsx`):
- One question at a time with counter ("Question N of M") (INT-06)
- Option buttons: `glass-panel rounded-md p-[10px]` with `hover:border-[var(--color-link-blue)]`, clicking immediately calls `onAnswer(option)`
- Free-text fallback when `question.allows_free_text`: Textarea + Submit button (disabled when empty)
- `useEffect` on `questionIndex` resets free-text value when question changes

**RefinedPromptCard.tsx** (`src/components/interview/RefinedPromptCard.tsx`):
- Header: "Your refined prompt" (INT-07)
- Subtext: "Review and edit the prompt below before building your dashboard."
- Editable `Textarea` with `min-h-[160px] resize-y glass-input` pre-filled from `initialPrompt` (INT-07)
- Character count display (`text-[11px] text-right text-muted-foreground`)
- "Build Dashboard" primary button disabled when textarea empty; calls `onBuild(editedPrompt)` (INT-08)

**DashboardsView.tsx changes:**
- Imported `NinjaInterviewOverlay` from `@/components/interview/NinjaInterviewOverlay`
- Replaced `<div data-testid="interview-overlay-mount" />` placeholder with `<NinjaInterviewOverlay onBuild={handleBuildFromInterview} onSkip={handleSkipInterview} />`
- Updated `handleBuildFromInterview(refinedPrompt: string)`: extracts flag tokens (`--app X`, `--theme Y`, `--layout Z`) from `originalArgs` via regex, appends them to refined prompt, calls `interviewStore.reset()` then `handleRun` (INT-08)

## Deviations from Plan

None — plan executed exactly as written.

## Security: Threat Model Coverage

| Threat ID | Disposition | Applied |
|-----------|-------------|---------|
| T-21-06 | accept | User edits refined prompt — by design; textarea passes user-approved text to build pipeline |
| T-21-07 | accept | All Q&A state is client-side only; no API calls per question answer |
| T-21-08 | accept | Understanding card shows AI interpretation of user's own prompt — no cross-user data |

## Known Stubs

None — all interview UI phases are fully wired. The overlay renders real content for every phase of the interviewStore state machine.

## Self-Check: PASSED

- [x] `src/components/interview/NinjaInterviewOverlay.tsx` exists and exported
- [x] `src/components/interview/UnderstandingCard.tsx` exists and exported
- [x] `src/components/interview/ClarifyingQuestionPanel.tsx` exists and exported
- [x] `src/components/interview/RefinedPromptCard.tsx` exists and exported
- [x] `NinjaInterviewOverlay` imported and rendered in `DashboardsView.tsx` (replaces placeholder)
- [x] "Skip Interview" button in NinjaInterviewOverlay header at ALL phases (INT-09)
- [x] Loading state shows "Ninja is reviewing your prompt..." with spinner
- [x] UnderstandingCard renders 4 sections (data_sources, visualizations, layout, filters)
- [x] ClarifyingQuestionPanel renders one question at a time with option buttons + free-text (INT-06)
- [x] RefinedPromptCard shows editable textarea + "Build Dashboard" CTA (INT-07, INT-08)
- [x] `handleBuildFromInterview` accepts `refinedPrompt: string`, extracts flags, calls `handleRun` (INT-08)
- [x] `handleSkipInterview` unchanged — aborts fetch, resets store, fires original args
- [x] TypeScript compiles clean (`npx tsc --noEmit` — zero errors)
- [x] Vite production build succeeds (`✓ built in 1.98s`)
- [x] Commits c688f04 and 92d7c82 exist
