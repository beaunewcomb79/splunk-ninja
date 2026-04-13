---
plan: 02-06
phase: 02-workflow-runner
status: complete
started: 2026-04-13T04:00:00Z
completed: 2026-04-13T04:25:00Z
---

# Plan 02-06: WorkflowRunner Orchestrator + Build + Verification

## Objective

Wire all 13 workflow components into a single WorkflowRunner orchestrator component, replace PipelineView placeholder, build for production, and verify the complete workflow runner UI in Splunk.

## What Was Built

### Task 1: WorkflowRunner Orchestrator + PipelineView Update
- Created `WorkflowRunner.tsx` (~250 lines) — orchestrates all 13 sub-components
  - Fetches commands from `/ui/commands` on mount
  - Manages SSE stream lifecycle via `useSSEStream` hook
  - Routes SSE events to store actions (progress → updateStep, question → setQuestion, etc.)
  - Handles run, answer, cancel, and deploy flows
- Updated `PipelineView.tsx` — replaced Phase 1 placeholder with WorkflowRunner

### Task 2: Production Build
- Fixed TypeScript errors across 5 existing components for strict compilation
- `npm run build` succeeds — assets deployed to `appserver/static/ui/`
- Built assets: main.js (481KB), main.css (51KB)

### Task 3: Human Verification (Checkpoint)
- Gateway started and health endpoint confirmed working
- CORS fix applied (wildcard origins for dev environments)
- Commands endpoint returns all `dash:studio/*` commands
- User verified: commands load in UI, gateway connects, health dot green

## Deviations

1. **CORS wildcard** — Default CORS origins changed from `["http://localhost:8000", "http://splunk:8000"]` to `["*"]` for dev environments. Production deployments should set `GATEWAY_CORS_ORIGINS` env var to specific origins.

## User Feedback (Deferred)

- Drop `dash:studio:` prefix from command names in the palette — show just "create", "deploy", etc.
- Clicking a command should expand with animation to show parameters/status
- Show current status for in-progress runs instead of just parameter input

## Key Files

### Created
- `apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx`

### Modified
- `apps_source/Splunk_Ninja/ui-src/src/views/PipelineView.tsx`
- `apps_source/Splunk_Ninja/appserver/static/ui/assets/main.js`
- `apps_source/Splunk_Ninja/appserver/static/ui/assets/main.css`
- `agent-gateway/src/config.py` (CORS fix)
- `agent-gateway/src/main.py` (CORS fix)

## Self-Check

- [x] WorkflowRunner.tsx imports and renders all 13 sub-components
- [x] PipelineView.tsx renders WorkflowRunner (not placeholder)
- [x] `npm run build` exits 0
- [x] Built assets exist in appserver/static/ui/assets/
- [x] Gateway /ui/commands returns command list
- [x] Gateway /ui/health returns ok status
- [x] CORS headers present on preflight requests
- [x] User verified UI renders in Splunk browser
