# Phase 2: Workflow Runner - Context

**Gathered:** 2026-04-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Gateway API extensions for workflow execution (SSE streaming, session management, agent introspection, cancel, deploy) plus React UI for command palette, real-time step-level progress, interactive Q&A, abort, output artifact display, and one-click deploy. Extends the Phase 1 `/ui/` router and React shell. Dashboard commands only for v1.

</domain>

<decisions>
## Implementation Decisions

### Agent Execution Strategy
- **D-05:** Gateway execution model is at Claude's discretion — choose the best approach for spawning/running Claude Code dashboard agents based on codebase analysis (subprocess CLI, Anthropic SDK tool loops, or hybrid)
- **D-06:** Real-time I/O captured via structured stdout markers — agent process writes JSON-tagged lines, gateway parses line-by-line and forwards as SSE events
- **D-07:** AskUserQuestion interactions bridged via stdin/stdout protocol — gateway detects question markers in stdout, pauses SSE stream to emit `question` event, waits for REST POST answer, pipes answer JSON back to the agent process
- **D-08:** Maximum 1 concurrent workflow session — single-user v1 per PROJECT.md constraints; simpler state management, avoids resource contention with LLM API calls

### Streaming Protocol
- **D-09:** SSE (Server-Sent Events) for real-time streaming — server→client for progress events, REST POST for client→server (answers, cancel). Single multiplexed stream per session avoids HTTP/1.1 6-connection limit.
- **D-10:** 6 SSE event types per GW-04: `progress`, `question`, `tool_use`, `heartbeat`, `complete`, `error` — each includes session_id, timestamp, and type-specific payload
- **D-11:** Event buffer of last 500 events per session with `Last-Event-ID` support — client sends Last-Event-ID header on reconnect, gateway replays missed events
- **D-12:** 15-second heartbeat keepalive (GW-05) — prevents proxy timeout while being network-efficient

### Command Palette & Parameter Forms
- **D-13:** Commands grouped by namespace prefix (`dash:studio`, `ml`, `sys`) — natural hierarchy from file paths, matches existing slash-command structure
- **D-14:** Command metadata parsed from `.claude/commands/**/*.md` files at gateway startup — extract description and namespace, cache structured metadata
- **D-15:** Single text input for arguments — power-user raw argument string, no dynamic form generation needed
- **D-16:** Only `dash:studio/*` commands exposed in UI for v1 — per PROJECT.md "Dashboard agents only for v1"

### Run Lifecycle & History
- **D-17:** Run history stored in KV Store collection — persistent across gateway restarts, queryable from Splunk dashboards (Phase 4), consistent with settings pattern
- **D-18:** Workflow completion shows file paths (JSON/XML) with copy button, dashboard name, theme name, and a "Deploy" button
- **D-19:** Deploy via gateway — POST to `/ui/deploy` → gateway runs deploy script → returns live Splunk URL → frontend shows clickable link
- **D-20:** Abort requires confirmation dialog → POST to `/ui/cancel/{session_id}` → SIGTERM to agent process → clean up session → SSE error event with "cancelled" status

### Claude's Discretion
- Agent execution model choice (D-05) — evaluate subprocess vs SDK vs hybrid during research/planning
- Internal session state management data structures
- SSE event payload schemas (within the 6-type framework)
- Error recovery and retry strategies
- UI component decomposition and state management patterns (extending Zustand store)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — GW-04 through GW-09 (streaming, session, cancel, buffer, watchdog), WF-01 through WF-14 (workflow runner)

### Project context
- `.planning/PROJECT.md` — Constraints: separation (gateway/app different servers), agent introspection (dynamic not hardcoded), real-time (SSE required)
- `.planning/ROADMAP.md` §Phase 2 — Success criteria (5 items), dependency on Phase 1

### Phase 1 foundation (extend these)
- `agent-gateway/src/ui/router.py` — Existing /ui/ router with health and config endpoints, bearer token auth pattern
- `agent-gateway/src/main.py` — FastAPI app structure, lifespan, router mounting at line 128
- `agent-gateway/src/router.py` — HookRouter pattern: TaskInfo, dispatch, semaphore, task lifecycle (reference for session management)
- `agent-gateway/src/config.py` — Pydantic Settings, env vars, GatewayConfig class
- `agent-gateway/src/agents/base.py` — BaseModule pattern: get_tools(), build_context(), handle() (reference for agent execution)

### React frontend (extend these)
- `apps_source/Splunk_Ninja/ui-src/src/App.tsx` — Route configuration (PipelineView is placeholder at /pipeline)
- `apps_source/Splunk_Ninja/ui-src/src/stores/gatewayStore.ts` — Zustand store pattern (extend for workflow state)
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useGatewayHealth.ts` — Polling pattern (reference for SSE hook)
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — KV Store integration pattern (reuse for run history)
- `apps_source/Splunk_Ninja/ui-src/src/views/PipelineView.tsx` — Placeholder to replace with workflow runner

### Agent/command definitions (introspect these)
- `.claude/agents/*.md` — Agent definitions with YAML frontmatter (name, description, model, tools)
- `.claude/commands/dash/studio/*.md` — Dashboard command definitions (description line + argument parsing)

### Existing infrastructure
- `agent-gateway/src/splunk/models.py` — Pydantic models: AlertPayload, ModuleResult, Finding, Action, TaskInfo patterns
- `agent-gateway/src/splunk/client.py` — Async Splunk REST client
- `agent-gateway/src/splunk/hec.py` — HEC batch writer

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `agent-gateway/src/ui/router.py`: /ui/ APIRouter with bearer token auth — extend with new endpoints
- `agent-gateway/src/router.py`: HookRouter with TaskInfo, dispatch, semaphore — pattern for session management
- `apps_source/Splunk_Ninja/ui-src/src/stores/gatewayStore.ts`: Zustand store — extend for workflow state
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts`: KV Store CRUD helpers — reuse for run history
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useGatewayHealth.ts`: Polling hook — reference for SSE hook
- `apps_source/Splunk_Ninja/ui-src/src/components/health/HealthDot.tsx`: Status indicator — reuse pattern for step status

### Established Patterns
- Zustand for global state (lightweight, no boilerplate)
- Tailwind CSS v4 for styling (dark theme, utility classes)
- ShadCN UI for component primitives
- Pydantic for gateway request/response validation
- asyncio.Semaphore for concurrency control
- KV Store via Splunk session cookie for persistence

### Integration Points
- `/ui/` router prefix — all new gateway endpoints go here
- `PipelineView.tsx` — replace placeholder with workflow runner UI
- `gatewayStore.ts` — add workflow state (active session, command list, run history)
- `App.tsx` routes — /pipeline route already exists, just replace the component content
- `agent-gateway/src/main.py` lifespan — add command introspection at startup

</code_context>

<specifics>
## Specific Ideas

No specific requirements beyond the decisions above — open to standard approaches for implementation details.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>
