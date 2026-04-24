# Project Research Summary

**Project:** Splunk Ninja UI v2.3 — Animated Preview, Dashboard Sync, Agent SDK Hooks, apps→projects Rename
**Domain:** React + FastAPI AI-workflow control plane with live construction preview
**Researched:** 2026-04-13 / 2026-04-14
**Confidence:** HIGH — all four research files grounded in direct code inspection or verified library/API docs

## Executive Summary

v2.3 is a polish-and-capability milestone for an existing, production-quality codebase. No new dependencies are required: Framer Motion 12, Tailwind CSS v4, and claude-agent-sdk 0.1.59 already provide every primitive needed. The milestone has four independent tracks — animated construction preview, apps→projects rename, dashboard sync status, and Agent SDK hook integration — each of which is well-scoped but has at least one load-bearing gotcha that can silently corrupt data if missed. The research is unusually high-confidence because every finding was verified against live installed packages and actual source files.

The highest-risk item is the `apps/` → `projects/` rename. The word "apps" is load-bearing in eight distinct layers (Python regex, Python path guard, TypeScript index arithmetic, agent instruction markdown files, shell script examples, CLAUDE.md docs, Zustand store field names, and the filesystem itself). A partial rename silently breaks the KV Store build record pipeline — builds succeed but are never recorded, and the deploy button rejects all requests with HTTP 400. The rename must be executed as a single atomic commit: filesystem move, all code string updates, and all agent `.md` instruction updates together.

The animated construction preview is the hero user-experience feature. The research shows a clear, low-risk implementation: a CSS-only shimmer skeleton (15 lines of `@keyframes` in `index.css`) with Framer Motion `staggerChildren` for the entrance animation. The one performance trap to avoid is Framer Motion's `layout` prop on skeleton panels — it causes reflow thrashing alongside the existing pipeline DAG nodes. The skeleton should render all panels simultaneously with CSS shimmer, not stagger-in with layout animations.

## Key Findings

### Recommended Stack

All capabilities are already installed. No `npm install` or `pip install` is required for any v2.3 feature.

**Core technologies:**
- `framer-motion` 12.38.0: staggered panel reveal and skeleton→real cross-fade — `staggerChildren` + `AnimatePresence`; `filter: blur()` animates as a CSS string in FM12, no special API needed
- `tw-animate-css` 1.4.0 + custom `@keyframes`: skeleton shimmer base — `animate-pulse` for structure, a 15-line `shimmer-sweep` keyframe for the moving shine; avoids `react-loading-skeleton` (10KB for functionality achievable in CSS)
- `claude-agent-sdk` 0.1.59: `HookEvent` callbacks (`PreToolUse`, `PostToolUse`, `SubagentStart`, `SubagentStop`, `Notification`) — all confirmed present in the installed `types.py`; hooks require streaming input mode (async generator prompt, not plain string)
- `httpx` 0.25+ (gateway): Splunk REST upsert for dashboard sync — POST to named resource for update, POST to collection with `name` param for create; PUT is not accepted for creation

**Critical version note:** `canUseTool` and hook callbacks in claude-agent-sdk 0.1.59 require streaming mode. A plain `prompt=str` call silently drops Q&A and hook events. The gateway must use `ClaudeSDKClient` as an async context manager with an async generator prompt and a dummy `PreToolUse` hook to keep the stream alive.

### Expected Features

**Must have (table stakes — P1 for v2.3):**
- Skeleton dashboard preview visible from the first SSE event (hardcoded default: 3 KPI + 1 chart + 1 table), shimmer animation, theme colors from form submission applied immediately
- Status text line below preview naming the current operation from `tool_start` SSE events
- Agent phase transitions: SKELETON → STRUCTURED → THEMED → VALIDATED → COMPLETE, each triggered by `agent_complete` SSE events
- Build completion stats card replacing the current output file list: panel count, data source count, duration, validation badge, theme name, View in Splunk button
- Framer Motion stagger on preview panel entrance (120ms `staggerChildren`)

**Should have (competitive differentiators — P2 after validation):**
- Template-aware skeleton: Builder agent's first `Read` tool call reveals the template → use real panel count/types instead of hardcoded default
- LLM cost and token count in stats card (requires `ResultMessage.usage` from Agent SDK)
- Tab count in stats card (requires JSON parsing after `complete` event)

**Defer (v2.4+):**
- Panel names revealed mid-build (requires fragile JSON fragment parsing — high risk, moderate gain)
- Live actual-screenshot preview during build (requires deploying on every save — 2-5s per reload, race conditions)
- Real-time streaming JSON viewer (raw JSON is unreadable to the dashboard-builder audience)
- Typewriter effect for status text (creates a backlog with fast tool calls)

### Architecture Approach

The system is a three-layer stack: React SPA inside Splunk Web (port 8000), FastAPI gateway (port 8443) spawning Claude SDK agents with `cwd=/opt/projects/splunk-ninja`, and Splunk Enterprise as deployment target. The gateway is the integration hub — SSE streaming, KV Store CRUD, Splunk REST interaction, and agent lifecycle. React reads from Zustand (`workflowStore`) and communicates with the gateway exclusively via HTTPS + Bearer token.

**Major components and their v2.3 touch points:**
1. `session.py` — `_FILE_PATH_RE` regex and `SUBAGENT_TO_STEP` map must update atomically with the filesystem rename; new hook callbacks registered here
2. `router.py` — path validator (`"apps/"` → `"projects/"`), directory scan path, `/ui/deploy` upsert pattern
3. `workflowStore.ts` — add `buildUsage: UsageStats | null`; add step cleanup in `completeSession` to mark stuck "running" steps as complete
4. `useWorkflowSSE.ts` — pass `usage` to `completeSession`; `parseDashboardPath` must handle both `"apps/"` and `"projects/"` prefixes for backward compat
5. `OutputCard.tsx` → `BuildStatsCard` — replaces file list with metrics grid; "View in Splunk" URL sourced from gateway-returned deploy URL

**Known bug:** `OutputCard.tsx:73` constructs Splunk URL as `/app/${app}/${viewName}` — missing required `/en-US/` prefix. `BuildDetailPopup.tsx` already uses the correct pattern.

### Critical Pitfalls

1. **Rename is atomic or it breaks silently** — `_FILE_PATH_RE` in `session.py`, the `startswith("apps/")` guard in `router.py`, the directory scan in `/ui/context`, all TypeScript `indexOf('apps')` calls, and all `.claude/commands/dash/studio/*.md` agent instructions must change in the same commit as `git mv apps projects`. Missing any one causes: empty `output_files` in SSE complete events, HTTP 400 on deploy, empty dropdown lists, or agents writing to the old path.

2. **Splunk REST POST creates, POST to named resource updates — no PUT for creation** — `/ui/deploy` must implement upsert: POST to named resource first (update), fall back to POST to collection on 404 (create). Treating 409 as an error or adding auto-deploy on page load without upsert causes gateway 500s on every re-deploy.

3. **View in Splunk URL must come from the gateway, not be locally constructed** — `parseDashboardPath` always returns the filesystem project directory name (e.g., `"Splunk_Ninja"`) regardless of actual deploy target. Store the gateway-returned `{url}` from `/ui/deploy` in `workflowStore` and use it as the link.

4. **No Framer Motion `layout` on skeleton panels** — the pipeline DAG already has 6 animated `motion.div` nodes. Adding `layout` to skeleton panels forces `getBoundingClientRect()` on every frame, causing reflow thrashing. Use CSS-only shimmer; a single entrance `motion.div` wrapper for the preview container is fine.

5. **Agent SDK hooks require streaming mode and a dummy PreToolUse hook** — `SubagentStop` may not fire on abnormal exit. Keep keyword-detection step auto-complete as the primary fallback. Add a terminal cleanup pass in `completeSession`: mark any step still in "running" as "complete" when the workflow completes.

## Implications for Roadmap

### Phase 1: Atomic apps→projects Rename

**Rationale:** The rename is a prerequisite for every other track — all new code should be written against the `projects/` convention. Highest blast-radius pitfall in the research; completing it first eliminates mixed-state risk for subsequent phases.

**Delivers:** Clean `projects/` convention in gateway, frontend, agent instructions, and scripts; KV Store backward-compat fallback for existing `"apps/"` records; Zustand store field names aligned with terminology (`projectList`, `selectedProject`).

**Addresses:** Pitfall 1 (regex + path validator + agent `.md` instructions).

**Avoids:** Split-commit rename leaving the system in a broken intermediate state.

**Research flag:** No additional research needed. Full touch-point map is in ARCHITECTURE.md with exact file:line references.

### Phase 2: Fix View in Splunk Link + BuildStatsCard

**Rationale:** These two changes share the same data flow touch points (`complete` SSE event → `useWorkflowSSE` → `workflowStore` → display component). Combining them avoids touching `useWorkflowSSE` twice. The link fix is a prerequisite for the stats card's primary CTA working correctly.

**Delivers:** Correct `/en-US/app/...` URL construction; stats card with panel count, data source count, duration, validation badge, theme name, and working View in Splunk button; `buildUsage` state in `workflowStore`.

**Uses:** `ResultMessage.usage` already present in `session.py` `complete` event payload — just needs wiring to the store.

**Avoids:** Pitfall 3 (wrong-app URL); the `OutputCard.tsx:73` `/en-US/` bug.

**Research flag:** No additional research needed — standard Zustand + React component work.

### Phase 3: Animated Construction Preview

**Rationale:** Hero UX feature; depends on Phase 2's data flow being stable. Can use existing keyword-detection SSE events as the phase-transition trigger for v2.3, making it independent of Phase 4's hook work.

**Delivers:** CSS skeleton shimmer from first SSE event; theme colors applied from form submission; agent phase state machine (SKELETON → STRUCTURED → THEMED → VALIDATED → COMPLETE); Framer Motion stagger entrance; status text naming the current operation.

**Uses:** `skeleton-shimmer` CSS class (15 lines in `index.css`); `containerVariants` + `panelVariants` with `staggerChildren: 0.12`; `AnimatePresence` for cross-fade; theme JSON from workflow form.

**Avoids:** Pitfall 4 (no `layout` prop — CSS-only shimmer); rendering preview inside the blurred form layer (must be in running overlay at `z-20`).

**Research flag:** The phase state machine trigger mapping (which SSE event → which visual phase) is product judgment, not a technical gap. Settle during planning — no external research needed.

### Phase 4: Agent SDK Progress Hooks

**Rationale:** Upgrades event fidelity, making Phase 3's preview more reliable by replacing keyword heuristics with structured lifecycle events. Comes last because the preview and stats card are useful with existing events, and SDK hooks carry the most integration risk.

**Delivers:** `PreToolUse` / `PostToolUse` hooks emitting `tool_start` / `tool_end` SSE events; `SubagentStart` / `SubagentStop` hooks driving pipeline DAG; terminal cleanup in `completeSession`; `agent_id_map` for multi-agent tool attribution.

**Uses:** All `HookEvent` types confirmed in claude-agent-sdk 0.1.59 `types.py`; `_make_hooks(session)` factory pattern from STACK.md.

**Avoids:** Pitfall 5 (hooks supplementary, not primary — keyword detection stays as fallback); SDK streaming mode requirement (async generator + dummy `PreToolUse` hook).

**Research flag:** NEEDS RESEARCH. The three-way interaction of `canUseTool` Q&A + `PreToolUse` progress hooks + async generator prompt in streaming mode is not end-to-end verified. Plan a proof-of-concept test before full implementation.

### Phase Ordering Rationale

- Rename first eliminates path inconsistency that would otherwise require double-updating every new file in subsequent phases.
- Stats card + link fix before the preview because the preview's Phase 5 completion state renders the stats card — the card must exist and work before the preview can reveal it.
- Preview before hooks because the preview degrades gracefully on keyword-detection events; hooks add precision but are not blocking for v2.3.
- Hooks last because they introduce the most SDK integration risk and should not gate the other three tracks.

### Research Flags

Phases needing deeper research during planning:
- **Phase 4 (Agent SDK Hooks):** Three-way coexistence of `canUseTool` + `PreToolUse` hooks + async generator streaming mode is not documented end-to-end. Proof-of-concept required before designing the full implementation.

Phases with standard patterns (skip research-phase):
- **Phase 1 (Rename):** Full touch-point map already documented with exact file:line references.
- **Phase 2 (Stats card + link fix):** Standard React/Zustand work with known data sources.
- **Phase 3 (Animated preview):** Framer Motion patterns and CSS shimmer fully specified in STACK.md.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | Verified against installed packages — `types.py` inspection, FM12 docs, existing `index.css` patterns |
| Features | MEDIUM-HIGH | UX patterns from v0/Bolt/Lovable; implementation from direct code inspection; product priorities are judgment calls |
| Architecture | HIGH | 100% from direct code inspection — no inference. Every file:line reference verified. |
| Pitfalls | HIGH | Critical pitfalls verified against actual code paths. SDK streaming mode pitfall verified against official docs. |

**Overall confidence:** HIGH

### Gaps to Address

- **Phase state machine trigger events:** The mapping of `agent_complete` SSE events to the five visual phases is a design decision, not a technical research gap. Settle in roadmap planning.
- **KV Store backward compatibility:** The `parseDashboardPath` backward-compat fallback (`indexOf('projects') !== -1 ? ... : indexOf('apps')`) is specified but not yet implemented. Verify all consumers (build popup, build detail link, deploy button) are covered before marking the rename complete.
- **Stats card `build_metadata` event:** Panel/datasource/tab counts require reading the built JSON after the `complete` event. The gateway emitting a `build_metadata` SSE event with pre-computed counts is cleaner than client-side JSON fetching — validate this approach during Phase 2 planning.

## Sources

### Primary (HIGH confidence)
- `agent-gateway/src/ui/session.py` — `_FILE_PATH_RE` line 93; `complete` event payload lines 484-496; `SUBAGENT_TO_STEP` dict
- `agent-gateway/src/ui/router.py` — path validator line 402; `/ui/context` lines 199-231; deploy endpoint lines 446-449
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — `saveBuildRecord` call site; step auto-complete logic
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — `completeSession` action; log caps
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — `parseDashboardPath` line 152; `BuildRecord` interface line 123
- `/home/ec2-user/.local/lib/python3.11/site-packages/claude_agent_sdk/types.py` — all `HookEvent` types confirmed present
- Splunk Enterprise 9.4 REST API docs (2025-07-03) — views create/update endpoint behavior

### Secondary (MEDIUM confidence)
- v0.dev, Bolt.new, Lovable UX patterns — skeleton loading, progressive reveal, status text conventions
- AG-UI event schema (docs.ag-ui.com) — agent status monitoring event naming
- LogRocket async workflow UX study — success summary design principles
- Motion.dev stagger docs — `staggerChildren` and `staggerDirection` API

### Tertiary (LOW confidence)
- claude-agent-sdk streaming mode + `canUseTool` + hook coexistence — official docs confirm streaming mode requirement; multi-turn Q&A + hook three-way coexistence not end-to-end verified; needs proof-of-concept

---
*Research completed: 2026-04-14*
*Ready for roadmap: yes*
