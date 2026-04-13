---
phase: 02-workflow-runner
plan: 05
subsystem: ui-workflow-components
tags: [react, typescript, workflow, ui-components, shadcn, zustand]
dependency_graph:
  requires: [02-02, 02-03]
  provides: [QuestionForm, AbortButton, AbortDialog, OutputCard, DeployButton, RunHistory, RunHistoryItem]
  affects: [WorkflowRunner (02-06)]
tech_stack:
  added: []
  patterns:
    - shadcn/base-ui components (Select, Checkbox, Textarea, Dialog, Badge, ScrollArea, Card)
    - Zustand store subscriptions (useWorkflowStore, useGatewayStore)
    - React useState for local UI state (copy state, deploy state, question selections)
    - Lucide React icons (Copy, Check, Upload, ExternalLink, Loader2)
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/QuestionForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/AbortButton.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/AbortDialog.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/DeployButton.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/RunHistory.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/RunHistoryItem.tsx
  modified: []
decisions:
  - QuestionForm renders single-select via shadcn Select dropdown, multi-select via Checkbox list, free-text via Textarea — all three variants in one component with per-question useState maps
  - DeployButton uses 4 explicit state enum (default/loading/success/error) to avoid conditional render bugs
  - RunHistoryItem uses a STATUS_STYLES record keyed by status union type — exhaustive, no runtime fallthrough
  - OutputCard detects JSON files via .endsWith('.json') to conditionally render DeployButton
metrics:
  duration: 15 minutes
  completed: "2026-04-13"
  tasks_completed: 2
  files_created: 7
  files_modified: 0
requirements: [WF-08, WF-10, WF-11, WF-12, WF-13, WF-14]
---

# Phase 02 Plan 05: Interactive Q&A, Abort, Output, and Run History Components Summary

Seven React workflow UI components implementing the interactive and completion phases of the workflow runner: Q&A forms let users answer agent questions (dropdown/checkbox/text variants), abort provides safe cancellation with destructive confirmation, output card shows produced artifacts with clipboard copy, deploy button pushes to Splunk in a 4-state lifecycle, and run history gives context about past executions from KV Store.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | QuestionForm, AbortButton, AbortDialog | b8db717 | QuestionForm.tsx, AbortButton.tsx, AbortDialog.tsx |
| 2 | OutputCard, DeployButton, RunHistory, RunHistoryItem | 5768c9a | OutputCard.tsx, DeployButton.tsx, RunHistory.tsx, RunHistoryItem.tsx |

## What Was Built

**QuestionForm** (181 lines) — Renders agent `AskUserQuestion` payloads as interactive forms. Uses per-question state maps to support multiple questions in a single payload. Renders shadcn `Select` for single-select, `Checkbox` list for multi-select, and `Textarea` for free-text. Accent border (`border-2 border-[#62929E]`) signals paused workflow state. Focus trap on mount via `useRef` + `focus()`.

**AbortButton** (17 lines) — Minimal destructive trigger button. Renders with `border-[#C0392B]` transparent background per UI-SPEC destructive affordance. Parent controls visibility based on phase state.

**AbortDialog** (54 lines) — Confirmation modal wrapping shadcn base-ui Dialog. "Keep Running" / "Abort Workflow" action pair. Destructive confirm button `bg-[#C0392B]`. `onOpenChange` delegated to `onCancel` for backdrop-click dismiss.

**OutputCard** (76 lines) — File path list with per-file copy state, 2-second "Copied!" feedback using Lucide `Check` icon. Conditionally renders `DeployButton` when a `.json` dashboard file is in the output list.

**DeployButton** (139 lines) — POSTs to `${gatewayUrl}/ui/deploy` with `Authorization: Bearer` header. Extracts `app` and `dashboard_name` from the JSON file path (handles `apps/<app>/dashboards/<name>.json` convention). 4 render states: default (accent bg), loading (spinner), success (green tint + external link), error (red tint + retry). `aria-live="polite"` on container for accessibility. Stores deploy URL in `workflowStore` via `setDeployUrl`.

**RunHistoryItem** (84 lines) — Single run row with status badge using `STATUS_STYLES` record (typed to `RunHistoryItem.status` union). Formats `started_at` as relative time (e.g., "2 min ago"), `duration_ms` as "Xs" or "Xm Ys". Command shown as slug (last `:` segment).

**RunHistory** (31 lines) — Reads `runHistory` from `useWorkflowStore`. `w-[280px]` per layout contract. `ScrollArea` wrapper. Empty state copy matches UI-SPEC Copywriting.

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — all components are fully wired to store data. DeployButton reads live `gatewayUrl` and `authToken` from `useGatewayStore`. RunHistory reads live `runHistory` from `useWorkflowStore`.

## Threat Flags

No new threat surface beyond what was documented in the plan's threat model. The `DeployButton` file path originates from SSE `complete` events (server-controlled) — client cannot inject arbitrary paths. Clipboard write is user-initiated via explicit copy action.

## Self-Check: PASSED

All 7 components verified present:
- FOUND: QuestionForm.tsx (181 lines, min 60)
- FOUND: AbortButton.tsx (17 lines, min 15)
- FOUND: AbortDialog.tsx (54 lines, min 30)
- FOUND: OutputCard.tsx (76 lines, min 30)
- FOUND: DeployButton.tsx (139 lines, min 40)
- FOUND: RunHistory.tsx (31 lines, min 20)
- FOUND: RunHistoryItem.tsx (84 lines, min 20)

Commits verified:
- b8db717: feat(02-05): add QuestionForm, AbortButton, AbortDialog workflow components
- 5768c9a: feat(02-05): add OutputCard, DeployButton, RunHistory, RunHistoryItem components

TypeScript: `npx tsc --noEmit` passes (0 errors).
No inline `style={{` in any workflow component.
All components use Tailwind hex utility classes matching UI-SPEC color palette.
