# Project Research Summary

**Project:** Splunk Ninja UI v1.2 — Smart Forms & Live Pipeline
**Domain:** React SPA embedded in Splunk Enterprise 9.4+, real-time agent orchestration via FastAPI Gateway
**Researched:** 2026-04-13
**Confidence:** HIGH (all research from direct codebase inspection, no external sources required)

---

## Executive Summary

The v1.2 milestone is an incremental enhancement to an already-deployed React control plane. The core architecture (FastAPI gateway, Zustand store, SSE streaming, PipelineDAG, ThemesView carousel) is established and working. This milestone fixes one confirmed bug (pipeline DAG step detection), replaces a generic form with per-command smart forms, restructures the Themes page, and adds a structured audit log. Zero new runtime dependencies are needed — every capability is achievable with the installed stack (React 19, Zustand 5, shadcn/ui, Framer Motion, FastAPI, Pydantic).

The most critical issue to address first is the SSE step detection bug in `session.py`. The current keyword-scan approach against freeform agent text is unreliable — `session.current_step` often stays `None` during real runs, meaning all pipeline DAG nodes remain idle. The fix is to detect step transitions from structured `tool_use` events (when the orchestrator invokes a sub-agent), with text scanning as a fallback. This fix is a prerequisite for the audit log feature, which requires reliable `event.step` tagging for per-agent grouping.

The smart form architecture should use a static dispatch table (`COMMAND_FORMS: Record<string, FormComponent>`) that maps command slugs to dedicated form components, all implementing a shared `SmartFormProps` interface. This avoids gateway-side schema parsing (ruled out as anti-pattern in D-15) and keeps the gateway's `arguments: str` contract intact. The Themes page restructure removes the synthetic `THEME_COMMANDS` / `CommandGrid` pattern in favor of a two-tab layout (Browse / Create) using a local `browseTab` state variable — no new page state machine transitions needed.

---

## Key Findings

### Recommended Stack

No new packages are needed for v1.2. All required components exist in `apps_source/Splunk_Ninja/ui-src/`. The shadcn/ui primitives already copied into `src/components/ui/` — including `input.tsx`, `textarea.tsx`, `select.tsx`, `checkbox.tsx`, `badge.tsx`, `separator.tsx` — cover every smart form field type needed. The only possibly-missing shadcn component is `Tabs`, but it can be substituted with two `<Button variant="ghost">` pills using local state, avoiding any install command.

**Core technologies and their v1.2 roles:**

- **React 19 + Zustand 5:** No changes to framework; extend `workflowStore` with `auditEvents: AuditEvent[]` and `dashboardList: string[]`
- **Framer Motion 12:** Unchanged; import from `'framer-motion'` not `'framer-motion/react'` (confirmed v1.1 pitfall)
- **shadcn/ui (component source):** Add `AuditLog.tsx`, `ThemeCreateForm.tsx`, 8 command-specific form components — all built from existing primitives
- **FastAPI + Pydantic:** Extend `session.py` with `SUBAGENT_TO_STEP` mapping; extend `router.py` `/ui/context` to return `dashboards` list
- **Tailwind CSS v4:** Uses `@theme inline {}` block — no `tailwind.config.js`, do not create one
- **TypeScript 5.9 strict mode:** `args_schema?: ArgField[]` addition to `CommandMeta` must be optional for backward compat

### Expected Features

**Must have (milestone fails without these):**
- Pipeline DAG step detection fix — nodes never light up during real execution without this
- Command-specific forms for `create`, `deploy`, `validate`, `fix` (the 4 highest-frequency commands)
- ThemesView restructured to two-tab layout (Browse / Create) within browse state
- Theme Create form with structured fields (prompt textarea, style select, hex palette input)

**Should have (high value, realistic within milestone):**
- Audit log with per-agent accordion sections (replaces flat LogTerminal)
- Command-specific forms for remaining 6 commands (`update`, `optimize`, `pull`, `review`)
- Inline theme color swatches in theme dropdown fields (zero new data fetches — `themeList` already in store)
- `useWorkflowSSE` shared hook (extract duplicated SSE handler from both views — prerequisite for audit log correctness)

**Defer to v1.3+:**
- Palette preview card (requires new `/ui/preview-palette` gateway endpoint; low user impact vs. effort)
- DAG node animation polish beyond 4 status states
- File list lazy-load per app in DashboardFilePicker (app dropdown alone is sufficient for MVP)
- Dynamic form field generation from agent markdown parsing (ruled out as anti-pattern D-15)

### Architecture Approach

The architecture follows an established dispatch-table pattern: `DashboardsView` resolves the correct form component via `getCommandForm(commandName)` which consults a static `COMMAND_FORMS` registry. All form components share a `SmartFormProps` interface (`command`, `onBack`, `onRun`) and assemble a CLI-compatible args string. The gateway receives `arguments: str` and passes it directly to the `claude` CLI subprocess — no schema translation layer needed or desired.

The ThemesView restructure collapses from a 3-state machine (`browse | form | running`) to a 2-state machine (`browse | running`) with an internal `browseTab: 'browse' | 'create'` local variable. This eliminates the `selectedCommand`, `agentDescription`, `THEME_COMMANDS`, and `CommandGrid` concepts from ThemesView entirely.

**Major components and responsibilities for v1.2:**

1. `components/dashboard/forms/index.ts` — dispatch table; `getCommandForm(slug)` returns the right form component or `CommandForm` fallback
2. `components/dashboard/forms/DashboardFilePicker.tsx` — shared file selector sub-component used by 6 form types; reads `workflowStore.dashboardList` (new field)
3. `components/themes/ThemeCreateForm.tsx` — prompt-driven theme creation with description textarea, style select, optional hex palette; calls `handleRun('dash:studio:theme', assembledArgs)`
4. `components/workflow/AuditLog.tsx` — groups `auditEvents` by `stepName`; renders per-agent accordion with Badge, Separator, timestamped rows using existing shadcn installs
5. `hooks/useWorkflowSSE.ts` — extracts duplicated SSE handler from `DashboardsView` and `ThemesView`; single source of truth for all event routing
6. `agent-gateway/src/ui/session.py` — adds `SUBAGENT_TO_STEP` dict; detects step from `tool_use` events (structured) before falling back to text scanning
7. `agent-gateway/src/ui/router.py` — extends `/ui/context` response to include `dashboards: list[str]` (scanned from `apps/*/dashboards/*.json`)

**Dead code to remove:** `components/workflow/WorkflowRunner.tsx`, `components/pipeline/InfoBubble.tsx`, `hooks/useElapsedTimer.ts`

### Critical Pitfalls

The research identified 10 v1.2-specific pitfalls (15-24). The top 5 ordered by impact:

1. **SSE step detection fails on freeform text (Pitfall 15)** — `session.current_step` stays `None`; all DAG nodes remain idle during real runs. Fix: detect from `tool_use` events using `SUBAGENT_TO_STEP` map. Must be solved before any animation work.

2. **`complete` event carries no `step` field — last node never turns green (Pitfall 19)** — Gateway `result` branch does not attach `session.current_step` to the completion event. Fix: one-line addition in `session.py`. Companion fix to Pitfall 15.

3. **Smart form stale state when switching commands (Pitfall 17)** — React reconciler reuses component instances without explicit `key`. Fix: always pass `key={selectedCommand.name}` to the form dispatch router. Non-negotiable from day one of form implementation.

4. **Duplicated SSE handler across views drifts out of sync (Pitfall 21)** — Two identical copies of `handleSSEEvent` will diverge when audit log event type is added. Fix: extract `useWorkflowSSE` hook before adding any new event types in v1.2.

5. **`/ui/context` fetch races with smart form render — dropdowns empty on fast selection (Pitfall 24)** — Context fetch is per-view-mount; fast command selection can show empty dropdowns. Fix: move context fetch to app initialization in `main.tsx`; add skeleton shimmer to dropdowns while loading.

---

## Implications for Roadmap

Based on dependency analysis across all four research files, the work naturally sequences into three phases with an optional fourth.

### Phase 1: SSE Pipeline Fix + Shared Hook Foundation

**Rationale:** Everything else in v1.2 depends on reliable `event.step` tagging. The audit log needs it for per-agent grouping. Chat bubbles need it for correct icon display. Fixing this first unblocks all downstream work. Extracting `useWorkflowSSE` at this point — before adding the audit log event type — prevents the drift problem from compounding.

**Delivers:** Working pipeline DAG animation during real agent execution; complete event marks final node green; shared SSE hook eliminates code duplication.

**Addresses:** Table-stakes feature "Pipeline DAG icons light up correctly during real agent execution"

**Implements:** `session.py` SUBAGENT_TO_STEP map; `complete`/`error` events gain `step` field; `useWorkflowSSE` hook extraction from both views

**Avoids:** Pitfalls 15 (text scan unreliable), 19 (last node stuck running), 21 (duplicated handler divergence)

### Phase 2: Smart Command Forms

**Rationale:** The dispatch table pattern and `DashboardFilePicker` sub-component are foundational to all 8 command forms. Build the infrastructure first, then populate individual forms. Context fetch timing must be resolved at phase start so dropdowns work correctly from day one.

**Delivers:** Per-command forms for all 8 commands; `DashboardFilePicker` shared component; theme swatches in dropdowns; context fetch moved to app init

**Uses:** Existing shadcn primitives (Input, Textarea, Select, Checkbox); `workflowStore.dashboardList` (new field); `/ui/context` extended with `dashboards` list

**Implements:** `components/dashboard/forms/` directory with dispatch table; `workflowStore` `dashboardList` field; `router.py` context extension

**Avoids:** Pitfalls 16 (args string contract — define per command from .md files), 17 (stale state via `key` prop), 18 (store cross-contamination — reset on mount), 22 (validation messaging), 24 (context fetch timing)

### Phase 3: Themes Page Restructure + Theme Create Form

**Rationale:** ThemesView restructure is isolated from DashboardsView and can proceed in parallel with or after Phase 2. The `browseTab` pattern depends on Phase 1 SSE fix being in place for the `running` state. ThemeCreateForm follows the same SmartFormProps contract established in Phase 2.

**Delivers:** Two-tab layout (Browse / Create) within browse state; `ThemeCreateForm` with structured fields; carousel preserved inside Browse tab; dead code removed (THEME_COMMANDS, CommandGrid, agentDescription fetch)

**Implements:** `ThemesView` 2-state machine with `browseTab`; `ThemeCreateForm.tsx`; AnimatePresence scope adjusted to not unmount carousel on tab switch

**Avoids:** Pitfalls 20 (store reset clearing themeList — audit reset coverage), 23 (carousel scroll position lost on AnimatePresence unmount)

### Phase 4: Audit Log (conditional — "should have")

**Rationale:** Per-agent accordion sections require reliable step tagging from Phase 1. This phase adds the `auditEvents` slice to workflowStore, populates it from `useWorkflowSSE`, and renders AuditLog. It is "should have" — the milestone succeeds without it if time is constrained.

**Delivers:** `AuditLog.tsx` with per-agent accordion; `auditEvents: AuditEvent[]` in workflowStore; LogPanel toggle between Audit and Raw views; dead code cleanup

**Implements:** `workflowStore` AuditEvent slice; `AuditLog.tsx`; LogPanel audit/raw toggle

**Dependency:** Phase 1 must be complete — requires `useWorkflowSSE` hook and reliable `event.step` tagging

### Phase Ordering Rationale

- Phase 1 must come first: `event.step` reliability is a precondition for audit log correctness, chat bubble accuracy, and ability to validate that smart forms trigger correct step transitions during test runs
- Phase 2 and Phase 3 have no hard dependency on each other — they can run in parallel or be reordered based on priority
- Phase 4 depends on Phase 1; it can be developed alongside Phase 2/3 but should not be integrated until Phase 1 is deployed and validated
- The `useWorkflowSSE` extraction in Phase 1 is explicitly a precondition for Phase 4 — do not add new event types to the duplicated handler

### Research Flags

**No additional research phases needed.** All four phases have well-documented patterns derived from direct code inspection. The only validation needed before Phase 1 implementation:

Capture a real `stream-json` output from `dash:studio:create` and confirm the exact `tool_use` event structure the Claude CLI emits when dispatching a sub-agent. Specifically: verify the tool name and that `tool_input.subagent_type` contains the agent display name. This is a 10-minute manual test, not a research phase.

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All package versions confirmed from `package.json`, `pyproject.toml`, and installed `src/components/ui/` directory listing. Zero new dependencies needed. |
| Features | HIGH | Requirements confirmed from `.planning/PROJECT.md` and direct inspection of all referenced source files. Per-command form specs validated against command `.md` files. |
| Architecture | HIGH | Component responsibilities, data flow, and integration points derived entirely from direct code inspection. No assumptions from external sources. |
| Pitfalls | HIGH (v1.2, Pitfalls 15-24) / MEDIUM (infrastructure, Pitfalls 1-6) | v1.2 pitfalls directly observed from codebase; original pitfalls apply to any Splunk React app but were not re-verified for this milestone. |

**Overall confidence:** HIGH

### Gaps to Address

- **Sub-agent tool name in stream-json:** `SUBAGENT_TO_STEP` mapping assumes Claude CLI emits `tool_use` events with a specific tool name and `subagent_type` field when dispatching sub-agents. Validate with one real captured run before committing the gateway change. If the structure differs, text-scan fallback still provides partial functionality.
- **Tabs component presence:** Research identified `Tabs` as possibly missing from `src/components/ui/`. The two-button pill alternative eliminates this dependency entirely — prefer that approach.
- **`reset()` behavior on store fields:** Confirmed `themeList`/`appList`/`indexList` are currently excluded from `reset()`, but re-verify if any store changes touch the reset implementation in Phase 2.

---

## Sources

### Primary (HIGH confidence — direct code inspection)

- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/package.json` — all frontend package versions
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/ui/` — installed shadcn components
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py` — SSE step detection root cause (line 213)
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/introspect.py` — confirmed no args_schema parsing
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/router.py` — /ui/context, /ui/commands, /ui/themes endpoints
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — 3-state machine, SSE handler
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx` — THEME_COMMANDS pattern, browse/form/running states
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx` — existing generic form
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx` — AGENT_ICONS map, step model
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — Zustand store shape, INITIAL_STEPS
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts` — SSE event types, Last-Event-ID
- `/opt/projects/splunk-ninja/.claude/commands/dash/studio/` — all 8 command markdown files (argument specs)
- `/opt/projects/splunk-ninja/.planning/PROJECT.md` — milestone requirements, active features, D-15 decision

### Secondary (MEDIUM confidence — community consensus)

- Pitfalls 1-6 (AMD/RequireJS war, CSP restrictions, SSE browser limits, proxy timeouts, subprocess hangs, CLI Q&A translation) — observed patterns in Splunk developer community and GitHub issues; applicable to any Splunk React app

---
*Research completed: 2026-04-13*
*Ready for roadmap: yes*
