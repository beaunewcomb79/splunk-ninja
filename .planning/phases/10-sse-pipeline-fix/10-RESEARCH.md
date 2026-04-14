# Phase 10: SSE Pipeline Fix - Research

**Researched:** 2026-04-13
**Domain:** React SSE event handling, FastAPI stream-json routing, Zustand state management
**Confidence:** HIGH — all findings from direct codebase inspection

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
None — auto-generated context (discuss skipped for infrastructure phase).

### Claude's Discretion
All implementation choices are at Claude's discretion — infrastructure phase with clear requirements from ROADMAP and research. Key research findings to guide decisions:

- Root cause: `session.py` line ~213 scans free-form agent text for keywords like "Builder" — unreliable during real execution
- Fix approach: Either structured `tool_use` event detection (SUBAGENT_TO_STEP map) or frontend-side normalization of SSE events
- Shared hook: Extract `parseBubbleMessage`, `formatLogLine`, `handleSSEEvent` from both views into `useWorkflowSSE`
- Step transition: When a new step starts, auto-mark previous step as complete
- Dead code: WorkflowRunner.tsx, InfoBubble.tsx, useElapsedTimer.ts are all confirmed unreachable

### Deferred Ideas (OUT OF SCOPE)
None — infrastructure phase.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PIP-01 | Pipeline DAG icons animate with correct status (idle/running/complete/error) during real agent execution — not just when step text matches keywords | SUBAGENT_TO_STEP map in session.py + step-transition auto-complete logic in frontend |
| PIP-02 | Shared SSE event handler extracted from DashboardsView and ThemesView into a reusable hook (useWorkflowSSE) that both views consume | `parseBubbleMessage`, `formatLogLine`, `handleSSEEvent` are verbatim duplicates — extraction is mechanical |
| PIP-03 | Step-transition logic automatically marks the previous step complete when a new step starts | `updateStep(previousRunningStep, 'complete')` guard before each `updateStep(event.step, 'running')` call |
| PIP-05 | Dead code cleanup — remove WorkflowRunner.tsx, InfoBubble.tsx, useElapsedTimer.ts | Confirmed unreachable: only referenced within their own files or stale comments |
</phase_requirements>

---

## Summary

Phase 10 is a focused infrastructure fix affecting three layers: the gateway stream router (`session.py`), the shared SSE hook (`useWorkflowSSE`), and two frontend views. The core bug is in `session.py` line 213 — step detection relies on scanning free-form text output for keywords like "Builder". During real agent execution the orchestrator command does not necessarily print those keywords as standalone words, so `session.current_step` stays `None` throughout the run and all six DAG nodes remain idle.

The fix has two mandatory parts: (1) detect step transitions from structured `tool_use` events when the orchestrator invokes a sub-agent via a `SUBAGENT_TO_STEP` dict, and (2) add step-transition auto-complete logic in the frontend so that when `event.step` changes to a new value, the previously `running` node is automatically marked `complete`. Additionally, the `complete` and `error` events from `session.py` do not currently include `session.current_step` in their payload, meaning the final node never turns green even when the fix lands — a one-line addition to both branches of the result handler.

The hook extraction (PIP-02) is mechanical: `parseBubbleMessage`, `formatLogLine`, and the full `handleSSEEvent` switch block are verbatim copies between `DashboardsView.tsx` and `ThemesView.tsx`. Extracting them into `hooks/useWorkflowSSE.ts` eliminates the duplication before any Phase 11 audit log work adds new event types. Dead code removal (PIP-05) is also mechanical — the three files are confirmed unreachable with no live imports.

**Primary recommendation:** Fix `session.py` first (gateway change), then add step-transition logic to the shared hook, then wire both views to `useWorkflowSSE`, then remove dead code. Each step is independently verifiable.

---

## Standard Stack

### Core (unchanged for this phase — no new installs)

| Library | Version | Purpose | Relevant to Phase 10 |
|---------|---------|---------|----------------------|
| React | 19.x | Component rendering | View changes in DashboardsView, ThemesView |
| Zustand | 5.x | State store | `workflowStore.steps` read in hook for transition logic |
| Framer Motion | 12.x | Animation | No changes — PipelineDAG/PipelineNode unchanged |
| TypeScript | 5.9 (strict) | Type safety | New hook must export correct SSEEvent-compatible types |
| FastAPI | 0.100+ | Gateway API | `session.py` change stays within existing framework |

[VERIFIED: codebase — package.json at `apps_source/Splunk_Ninja/ui-src/package.json`]

**No new packages required for Phase 10.**

---

## Architecture Patterns

### Recommended Project Structure (Phase 10 delta)

```
ui-src/src/
├── hooks/
│   ├── useSSEStream.ts          (unchanged — low-level EventSource hook)
│   ├── useWorkflowSSE.ts        (NEW — extracted SSE handler + step-transition logic)
│   ├── useGatewayHealth.ts      (unchanged)
│   ├── useThemeList.ts          (unchanged)
│   └── useElapsedTimer.ts       (REMOVE — only used by InfoBubble)
├── views/
│   ├── DashboardsView.tsx       (MODIFIED — replace inline handler with useWorkflowSSE)
│   └── ThemesView.tsx           (MODIFIED — replace inline handler with useWorkflowSSE; remove agentDescription fetch + THEME_COMMANDS)
├── components/
│   ├── pipeline/
│   │   ├── PipelineDAG.tsx      (unchanged)
│   │   ├── PipelineNode.tsx     (unchanged)
│   │   ├── ChatBubble.tsx       (unchanged)
│   │   └── InfoBubble.tsx       (REMOVE — dead code since v1.1)
│   └── workflow/
│       └── WorkflowRunner.tsx   (REMOVE — dead code since v1.1)

agent-gateway/src/ui/
└── session.py                   (MODIFIED — SUBAGENT_TO_STEP; step field on complete/error)
```

### Pattern 1: SUBAGENT_TO_STEP Gateway Detection

**What:** Map structured `tool_use` event sub-agent names to canonical `PIPELINE_STEPS` values. This fires when the orchestrator invokes a sub-agent tool, which is far more reliable than scanning freeform prose.

**When to use:** The orchestrator command (`dash:studio:create`) calls sub-agent commands via tool calls. The claude CLI emits these as `tool_use` stream-json lines with a tool name and `tool_input` containing the sub-agent identifier.

**Insertion point in session.py:** Inside the `item_type == "tool_use"` branch, before the `AskUserQuestion` check.

**Example (verified pattern from session.py lines 222-253):**

```python
# session.py addition at top of module (after PIPELINE_STEPS)
SUBAGENT_TO_STEP: dict[str, str] = {
    "Dashboard Builder":   "Builder",
    "Dashboard Optimizer": "Optimizer",
    "Dashboard Viz Tuner": "Viz Tuner",
    "Theme Builder":       "Theme Builder",
    "Dashboard Validator": "Validator",
    "Dashboard Deploy":    "Deploy",
}

# In _route_stream_json_line, tool_use branch — BEFORE AskUserQuestion check:
elif item_type == "tool_use":
    tool_name = item.get("name", "")
    tool_id = item.get("id", "")
    tool_input = item.get("input", {})

    # Step detection from sub-agent dispatch (primary — more reliable than text scan)
    subagent = tool_input.get("subagent_type", "")
    if subagent in SUBAGENT_TO_STEP:
        session.current_step = SUBAGENT_TO_STEP[subagent]

    if tool_name == "AskUserQuestion":
        # ... existing Q&A logic unchanged ...
    else:
        await _enqueue_event(
            session,
            "tool_use",
            {
                "step": session.current_step,   # ADD this field
                "tool": tool_name,
                "input": str(tool_input)[:200],
            },
        )
```

**Note on `subagent_type` field:** The exact field name in `tool_input` for sub-agent dispatch must be validated against a real `stream-json` capture before the plan executes. See Open Questions. The text-scan fallback on lines 212-215 provides partial coverage if the field name differs.

**ALSO required — step field on complete/error events.** Currently session.py lines 288 and 294-298 do NOT include `session.current_step`:

```python
# ERROR branch (line 288) — add step:
await _enqueue_event(session, "error", {"message": error_msg, "step": session.current_step})

# COMPLETE branch (line 294-298) — add step:
await _enqueue_event(
    session,
    "complete",
    {"output_files": session.output_files, "result": result_text, "step": session.current_step},
)
```

[VERIFIED: direct inspection of session.py lines 246-298]

### Pattern 2: Step-Transition Auto-Complete in Frontend

**What:** When `event.step` changes to a new value that differs from the currently `running` node, mark the previous `running` node `complete` before starting the new one.

**Where:** Inside the `useWorkflowSSE` hook, in the `progress` and `tool_use` cases.

**Example (derived from existing DashboardsView.tsx handleSSEEvent):**

```typescript
// In useWorkflowSSE — enhanced progress handler:
case 'progress': {
  const logLine = formatLogLine(event)
  if (logLine) appendLogLine(logLine)
  if (event.step) {
    // Transition: auto-complete the previously running step when a new step appears
    const currentRunning = steps.find((s) => s.status === 'running')
    if (currentRunning && currentRunning.name !== event.step) {
      updateStep(currentRunning.name, 'complete')
    }
    updateStep(event.step, 'running', undefined, parseBubbleMessage(event) ?? event.message)
  }
  break
}
```

This requires `steps` from the store — add it to the values returned by the hook or passed in as a parameter. The cleanest approach is to read `steps` inside the hook from `useWorkflowStore` directly (same pattern as `appendLogLine`, `updateStep`, etc.).

[VERIFIED: derived from direct inspection of workflowStore.ts and DashboardsView.tsx]

### Pattern 3: useWorkflowSSE Hook Extraction

**What:** Extract the three shared items (`parseBubbleMessage`, `formatLogLine`, `handleSSEEvent`) from both views into a single hook. The hook encapsulates all SSE-to-store routing and returns no values (side-effect-only hook).

**Signature:**

```typescript
// hooks/useWorkflowSSE.ts
export function useWorkflowSSE(
  gatewayUrl: string,
  sessionId: string | null,
  authToken: string,
  selectedCommand: CommandMeta | null,
): void
```

The hook calls `useSSEStream` internally with the extracted `handleSSEEvent` callback, and reads all needed store actions (`appendLogLine`, `updateStep`, `setQuestion`, `completeSession`, `failSession`, `steps`, `sessionId`, `argumentInput`, `sessionStartedAt`) directly from `useWorkflowStore`.

**After extraction, DashboardsView and ThemesView both replace:**

```typescript
// BEFORE (per-view boilerplate):
const handleSSEEvent = useCallback((event: SSEEvent) => { /* 50 lines */ }, [...deps])
useSSEStream(gatewayUrl, sessionId, authToken, handleSSEEvent)

// AFTER (single hook call):
useWorkflowSSE(gatewayUrl, sessionId, authToken, selectedCommand)
```

**`saveRunHistory` call:** This is currently inside the `complete` and `error` cases in both views. It references `selectedCommand` (local state) and `argumentInput` (store). The hook receives `selectedCommand` as a parameter to preserve this — do not put selectedCommand in the store to satisfy the hook's needs.

[VERIFIED: DashboardsView.tsx lines 155-224, ThemesView.tsx lines 190-258 — exact structural duplicates]

### Pattern 4: Dead Code Removal — Safe Deletion Criteria

**Confirmed unreachable files:**

| File | Why Unreachable | Import scan result |
|------|-----------------|--------------------|
| `components/workflow/WorkflowRunner.tsx` | Absorbed into DashboardsView in v1.1 | No live import found in any .tsx/.ts file |
| `components/pipeline/InfoBubble.tsx` | Replaced by ChatBubble in v1.1 | Only self-references; not imported anywhere else |
| `hooks/useElapsedTimer.ts` | Only consumer was InfoBubble | Only referenced in InfoBubble.tsx and a stale comment in useThemeList.ts |

[VERIFIED: Grep across all .tsx/.ts files — no live imports found]

**Stale comment in workflowStore.ts line 17:** `actionText?: string // Last progress message for this step (drives InfoBubble)` — update comment to remove "drives InfoBubble" reference, since InfoBubble is removed. ChatBubble now consumes actionText.

**Stale comment in useThemeList.ts line 7:** References `WorkflowRunner` — update the comment.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSE connection management | Custom reconnection logic | Existing `useSSEStream` hook (unchanged) | Already handles Last-Event-ID, auto-reconnect, EventSource lifecycle |
| Step status machine | Custom status tracking | `workflowStore.updateStep` (unchanged) | Already handles `idle/running/complete/error` transitions and `runningStartedAt` |
| Sub-agent name mapping | Regex against agent display names | `SUBAGENT_TO_STEP` dict (explicit allowlist) | Exact string match is more reliable and auditable than regex |

---

## Common Pitfalls

### Pitfall 1: `subagent_type` field name not confirmed
**What goes wrong:** `SUBAGENT_TO_STEP` mapping assumes `tool_input.get("subagent_type", "")` is the correct field. If the Claude CLI uses a different key (e.g., `agent_type`, `name`, `command`), the detection silently falls back to text scanning.
**Why it happens:** The exact stream-json structure for sub-agent dispatch has not been captured from a live run in this codebase.
**How to avoid:** Capture a real stream-json log before implementing. Alternatively, add a `logger.debug("tool_use: name=%s input=%s", tool_name, tool_input)` line and run a real workflow to inspect the payload on first execution.
**Warning signs:** All DAG nodes remain idle despite the gateway fix being deployed.

[ASSUMED — exact tool_input field key for sub-agent dispatch not verified against live capture]

### Pitfall 2: `complete` event step field stays None if no step was ever detected
**What goes wrong:** Even after adding `"step": session.current_step` to the complete event, if `current_step` was never set during the run (SUBAGENT_TO_STEP miss + text scan miss), the complete event carries `step: null`, the frontend `if (event.step)` guard is falsy, and the final node never turns green.
**Why it happens:** Both detection methods can miss if the agent output is unexpected.
**How to avoid:** After the gateway fix, verify with a real run that at least one step is detected. The `complete` event will then carry the last detected step. For the case where no step was ever detected, the final node stays `running` rather than turning green — this is acceptable degraded behavior.
**Warning signs:** `event.step` is `null` on the complete event in the SSE event log.

[VERIFIED: session.py line 88 `current_step: str | None = None` — confirmed it starts as None]

### Pitfall 3: `useWorkflowSSE` hook deps array staleness
**What goes wrong:** `handleSSEEvent` in both views uses `useCallback` with a deps array. When extracted to a hook, the deps become implicit through closure — any missed store action reference causes stale closures.
**Why it happens:** React hooks have subtle capture semantics; store actions from Zustand are stable references (won't cause stale closures), but `selectedCommand` (local state) and `sessionStartedAt` (store value that changes) do require correct capture.
**How to avoid:** The hook receives `selectedCommand` as a parameter (changes when user selects a new command — forces correct capture). Store actions are stable Zustand references. Read `sessionStartedAt` and `argumentInput` from the store inside the callback, not from a closure over the mount-time value.
**Warning signs:** Run history records show wrong `command` or wrong `arguments` after a second run.

[VERIFIED: DashboardsView.tsx lines 213-223 — existing deps array as reference]

### Pitfall 4: `tool_use` event missing `step` field causes bubble silence
**What goes wrong:** Currently the `tool_use` event payload in `_enqueue_event` (session.py line 249-252) does NOT include `step`. The frontend `tool_use` case calls `updateStep(event.step, ...)` which is a no-op when `event.step` is undefined. Even after the SUBAGENT_TO_STEP fix sets `session.current_step`, if the `step` field isn't included in the `tool_use` event payload, the DAG nodes won't animate during tool calls.
**How to avoid:** Add `"step": session.current_step` to the `tool_use` `_enqueue_event` call, not just to the step-detection logic.
**Warning signs:** DAG nodes don't animate even though SUBAGENT_TO_STEP is firing (confirm via session logs).

[VERIFIED: session.py lines 246-252 — `step` field absent from tool_use payload]

### Pitfall 5: Removing InfoBubble before removing its import in PipelineNode
**What goes wrong:** TypeScript build fails if InfoBubble is deleted before all its import sites are cleaned.
**How to avoid:** Search for all import sites before deletion. Confirmed: InfoBubble is not imported in PipelineNode or any other live file. Only self-references and stale comments.
**Warning signs:** `Cannot find module '@/components/pipeline/InfoBubble'` build error.

[VERIFIED: Grep across all .tsx/.ts files]

---

## Code Examples

### Complete session.py changes (verified against current state)

**Change 1 — Add SUBAGENT_TO_STEP constant (after PIPELINE_STEPS on line 46):**
```python
# Source: session.py line 46 (insertion point)
SUBAGENT_TO_STEP: dict[str, str] = {
    "Dashboard Builder":   "Builder",
    "Dashboard Optimizer": "Optimizer",
    "Dashboard Viz Tuner": "Viz Tuner",
    "Theme Builder":       "Theme Builder",
    "Dashboard Validator": "Validator",
    "Dashboard Deploy":    "Deploy",
}
```

**Change 2 — Detect step from tool_use before AskUserQuestion check (line 222 insertion):**
```python
# Source: session.py lines 222-253 (current tool_use branch)
elif item_type == "tool_use":
    tool_name = item.get("name", "")
    tool_id = item.get("id", "")
    tool_input = item.get("input", {})

    # Primary step detection: structured sub-agent dispatch
    subagent = tool_input.get("subagent_type", "")
    if subagent in SUBAGENT_TO_STEP:
        session.current_step = SUBAGENT_TO_STEP[subagent]

    if tool_name == "AskUserQuestion":
        # ... unchanged Q&A block ...
    else:
        await _enqueue_event(
            session,
            "tool_use",
            {
                "step": session.current_step,  # ADDED
                "tool": tool_name,
                "input": str(tool_input)[:200],
            },
        )
```

**Change 3 — Add step to error event (line 288):**
```python
# Source: session.py line 288 (current)
# BEFORE: await _enqueue_event(session, "error", {"message": error_msg})
# AFTER:
await _enqueue_event(session, "error", {"message": error_msg, "step": session.current_step})
```

**Change 4 — Add step to complete event (lines 294-298):**
```python
# Source: session.py lines 294-298 (current)
await _enqueue_event(
    session,
    "complete",
    {
        "output_files": session.output_files,
        "result": result_text,
        "step": session.current_step,  # ADDED
    },
)
```

### useWorkflowSSE hook skeleton

```typescript
// Source: DashboardsView.tsx lines 45-70 + 155-224 (extraction target)
// hooks/useWorkflowSSE.ts

import { useCallback } from 'react'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useSSEStream, type SSEEvent } from '@/hooks/useSSEStream'
import { saveRunHistory } from '@/lib/splunk'
import type { CommandMeta } from '@/stores/workflowStore'

function parseBubbleMessage(event: SSEEvent): string | null {
  if (event.type === 'progress' && event.message) {
    return event.message.replace(/^\[tool\]\s*/, '')
  }
  if (event.type === 'tool_use' && event.tool) {
    const input = event.input ?? ''
    return `${event.tool}: ${input}`.slice(0, 60)
  }
  return null
}

function formatLogLine(event: SSEEvent): string | null {
  const time = new Date().toLocaleTimeString('en-US', { hour12: false })
  const agent = event.step ?? 'system'
  if (event.type === 'progress' && event.message) {
    return `[${time}] [${agent}] ${event.message}`
  }
  if (event.type === 'tool_use' && event.tool) {
    return `[${time}] [${agent}] [tool] ${event.tool}: ${event.input ?? ''}`
  }
  return null
}

export { parseBubbleMessage, formatLogLine }  // exported for tests if needed

export function useWorkflowSSE(
  gatewayUrl: string,
  sessionId: string | null,
  authToken: string,
  selectedCommand: CommandMeta | null,
): void {
  const {
    steps,
    sessionId: storeSessionId,
    argumentInput,
    sessionStartedAt,
    appendLogLine,
    updateStep,
    setQuestion,
    completeSession,
    failSession,
  } = useWorkflowStore()

  const handleSSEEvent = useCallback(
    (event: SSEEvent) => {
      switch (event.type) {
        case 'progress': {
          const logLine = formatLogLine(event)
          if (logLine) appendLogLine(logLine)
          if (event.step) {
            const currentRunning = steps.find((s) => s.status === 'running')
            if (currentRunning && currentRunning.name !== event.step) {
              updateStep(currentRunning.name, 'complete')
            }
            updateStep(event.step, 'running', undefined, parseBubbleMessage(event) ?? event.message)
          }
          break
        }
        case 'question':
          if (event.questions && event.tool_use_id) {
            setQuestion({ tool_use_id: event.tool_use_id, questions: event.questions })
          }
          break
        case 'tool_use': {
          const logLine = formatLogLine(event)
          if (logLine) appendLogLine(logLine)
          if (event.step) {
            const currentRunning = steps.find((s) => s.status === 'running')
            if (currentRunning && currentRunning.name !== event.step) {
              updateStep(currentRunning.name, 'complete')
            }
            updateStep(event.step, 'running', undefined, parseBubbleMessage(event) ?? undefined)
          }
          break
        }
        case 'heartbeat':
          break
        case 'complete':
          completeSession(event.output_files ?? [])
          if (event.step) updateStep(event.step, 'complete')
          saveRunHistory({
            session_id: storeSessionId ?? '',
            command: selectedCommand?.name ?? '',
            arguments: argumentInput,
            status: 'complete',
            started_at: new Date().toISOString(),
            duration_ms: sessionStartedAt ? Date.now() - sessionStartedAt : null,
            output_files: event.output_files ?? [],
          }).catch(() => {})
          break
        case 'error':
          failSession(event.message ?? 'Unknown error')
          if (event.step) updateStep(event.step, 'error', event.message)
          saveRunHistory({
            session_id: storeSessionId ?? '',
            command: selectedCommand?.name ?? '',
            arguments: argumentInput,
            status: 'error',
            started_at: new Date().toISOString(),
            duration_ms: sessionStartedAt ? Date.now() - sessionStartedAt : null,
            output_files: [],
            error_message: event.message,
          }).catch(() => {})
          break
      }
    },
    [
      steps,
      appendLogLine,
      updateStep,
      setQuestion,
      completeSession,
      failSession,
      storeSessionId,
      selectedCommand,
      argumentInput,
      sessionStartedAt,
    ],
  )

  useSSEStream(gatewayUrl, sessionId, authToken, handleSSEEvent)
}
```

### View changes after hook extraction

**DashboardsView.tsx — remove ~50 lines, add 1:**
```typescript
// REMOVE: parseBubbleMessage function (lines 45-54)
// REMOVE: formatLogLine function (lines 60-70)
// REMOVE: handleSSEEvent useCallback (lines 156-224)
// REMOVE: useSSEStream call (line 227)
// ADD import: import { useWorkflowSSE } from '@/hooks/useWorkflowSSE'
// ADD single hook call (replaces both removed items):
useWorkflowSSE(gatewayUrl, sessionId, authToken, selectedCommand)
// REMOVE from store destructure: setQuestion, completeSession, failSession,
//   sessionId, argumentInput, sessionStartedAt (now consumed inside hook)
//   KEEP if used elsewhere in the view: completeSession drives OutputCard visibility
//   check each one individually before removing from destructure
```

**ThemesView.tsx — same removals + additional cleanup:**
```typescript
// REMOVE: parseBubbleMessage (lines 66-75)
// REMOVE: formatLogLine (lines 81-91)
// REMOVE: handleSSEEvent useCallback (lines 190-258)
// REMOVE: useSSEStream call (line 261)
// REMOVE: THEME_COMMANDS constant (lines 45-58) — NOT in scope for Phase 10 (Phase 10 only)
// REMOVE: agentDescription state + /ui/agents fetch (lines 117-187) — NOT in scope for Phase 10
// NOTE: THEME_COMMANDS and agentDescription removal is Phase 13 scope — do NOT remove in Phase 10
// ADD import: import { useWorkflowSSE } from '@/hooks/useWorkflowSSE'
// ADD: useWorkflowSSE(gatewayUrl, sessionId, authToken, selectedCommand)
```

**Scope clarification for ThemesView:** Phase 10 touches only the SSE handler extraction from ThemesView. The THEME_COMMANDS removal and browseTab restructure are Phase 13 (Themes Page Restructure). Do not conflate them.

---

## SSE Event to DAG Node Mapping (verified)

| SSE event type | `event.step` value (after fix) | DAG action |
|---------------|-------------------------------|------------|
| `progress` | `"Builder"` | Builder → running; bubble shows message |
| `tool_use` | `"Builder"` | Builder → running; bubble shows tool:input |
| `progress` | `"Optimizer"` | Builder → complete; Optimizer → running |
| `progress` | `"Theme Builder"` | Previous running step → complete; Theme Builder → running |
| `complete` | last active step name | completeSession; final step → complete |
| `error` | step name if any was set | That step → error |
| `heartbeat` | (absent) | No DAG change |
| `question` | (absent) | No DAG change; QuestionForm overlaid |

---

## Don't Hand-Roll: Dead Code Removal Order

Remove in this order to avoid TypeScript cascade errors:

1. Delete `hooks/useElapsedTimer.ts`
2. Delete `components/pipeline/InfoBubble.tsx` (only consumer of useElapsedTimer)
3. Delete `components/workflow/WorkflowRunner.tsx` (no dependencies on 1 or 2)
4. Update stale comment in `workflowStore.ts` line 17
5. Update stale comment in `hooks/useThemeList.ts` line 7

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Text keyword scanning for step detection | Structured tool_use event detection | Phase 10 | Reliable step transitions during real execution |
| Duplicate `handleSSEEvent` in two views | Single `useWorkflowSSE` hook | Phase 10 | One place to add new event types for Phase 11 audit log |
| Steps stay `running` until workflow ends | Auto-complete on step transition | Phase 10 | Visual correctness — completed steps turn green |
| `complete`/`error` events carry no `step` | Both events include `session.current_step` | Phase 10 | Final node turns green on workflow completion |

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Claude CLI emits `tool_use` events for sub-agent dispatch with `tool_input.get("subagent_type")` as the sub-agent identifier | Pattern 1 — SUBAGENT_TO_STEP | If field name differs, detection silently falls back to text scan; nodes may still not animate |
| A2 | Sub-agent display names in tool_input match the keys in SUBAGENT_TO_STEP exactly ("Dashboard Builder", "Theme Builder", etc.) | Pattern 1 | Mismatch means no step detection via tool_use; text scan fallback still provides partial coverage |

---

## Open Questions

1. **Exact `tool_input` field for sub-agent dispatch**
   - What we know: The Claude CLI emits `tool_use` stream-json events when the orchestrator invokes sub-agents. The gateway's `_route_stream_json_line` already handles these events at line 222.
   - What's unclear: The exact key in `tool_input` that contains the sub-agent display name. Research assumes `subagent_type` based on documented Claude CLI tool-use schema patterns.
   - Recommendation: Add `logger.debug("tool_use event: name=%r input=%r", tool_name, tool_input)` to session.py as the first task in the wave. Run one real `dash:studio:create` workflow with `LOG_LEVEL=DEBUG` and capture the output. Adjust SUBAGENT_TO_STEP key lookup before committing the mapping. This is a 5-minute validation, not a blocker for writing the code — write the code with `subagent_type` as the assumed key and validate before ship.

2. **Are `steps` in useWorkflowSSE hook always current?**
   - What we know: `steps` is destructured from `useWorkflowStore()` inside the hook. Zustand subscriptions re-render when store state changes.
   - What's unclear: Because `steps` is included in `useCallback` deps, `handleSSEEvent` is re-created on every step state change. With 6 steps and rapid SSE events, this could create excessive callback recreation.
   - Recommendation: This is a minor performance concern, not a correctness concern. Acceptable for Phase 10. If step-transition fires frequently enough to cause visible lag, use `useWorkflowStore.getState().steps` inside the callback (bypassing subscription) in a follow-up.

---

## Environment Availability

Step 2.6: SKIPPED — Phase 10 is purely code changes in existing React/Python files. No external tools, services, or CLIs beyond the existing development environment are required. The gateway and Splunk instance are pre-existing.

---

## Project Constraints (from CLAUDE.md)

| Directive | Applies to Phase 10 |
|-----------|---------------------|
| Python 3.9 compatibility (`asyncio.wait_for` not `asyncio.timeout`) | Yes — session.py already uses `asyncio.wait_for`; no new async primitives added |
| FastAPI 0.100+ | Yes — session.py changes stay within existing framework |
| Framer Motion: import from `'framer-motion'` not `'framer-motion/react'` | Yes — no Framer Motion changes in Phase 10 |
| Tailwind v4: `@theme inline {}` block — no `tailwind.config.js` | N/A — no Tailwind changes |
| TypeScript strict mode | Yes — new hook must be fully typed; no `any` |
| All IDs use `ds_`, `viz_`, `input_` prefixes | N/A — no dashboard JSON changes |
| Validate before presenting output complete | N/A — no dashboard changes |

---

## Sources

### Primary (HIGH confidence — direct code inspection)

- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py` — confirmed bug location (line 213), tool_use branch structure (lines 222-253), complete/error event payload (lines 288-298)
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — SSE handler structure, store destructure, exact duplicate code
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx` — confirmed duplicate SSE handler, THEME_COMMANDS pattern
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts` — SSEEvent interface, event type list
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — StepState shape, updateStep signature, reset() exclusions
- `/opt/projects/splunk-ninja/.planning/research/ARCHITECTURE.md` — SSE fix approach, SUBAGENT_TO_STEP pattern, hook extraction design
- `/opt/projects/splunk-ninja/.planning/research/SUMMARY.md` — confirmed pitfall priorities, confirmed no new packages needed
- `/opt/projects/splunk-ninja/.planning/research/PITFALLS.md` — Pitfalls 15, 19, 21 directly addressing Phase 10 scope

### Secondary (HIGH confidence — grep verification)

- Dead code import scan: `WorkflowRunner`, `InfoBubble`, `useElapsedTimer` — confirmed no live imports via grep across all .tsx/.ts files in ui-src/src

---

## Metadata

**Confidence breakdown:**
- Gateway fix (SUBAGENT_TO_STEP): MEDIUM — logic is solid; exact field name in tool_input is ASSUMED
- Step-transition auto-complete: HIGH — derived directly from existing store shape and event type definitions
- Hook extraction: HIGH — mechanical extraction of verbatim duplicate code
- Dead code removal: HIGH — import scan confirmed no live consumers

**Research date:** 2026-04-13
**Valid until:** 2026-05-13 (stable codebase — no external API dependencies)
