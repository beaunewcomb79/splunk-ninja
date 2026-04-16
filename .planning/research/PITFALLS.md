# Pitfalls Research

**Domain:** Splunk Ninja UI v2.3 — Projects, Sync, Live Preview & Polish
**Researched:** 2026-04-13
**Confidence:** HIGH (grounded in direct code inspection of session.py, router.py, useWorkflowSSE.ts, BuildDetailPopup.tsx, PipelineNode.tsx, splunk.ts, and .claude/commands/dash/studio/*.md)

---

## Critical Pitfalls

### Pitfall 1: Renaming `apps/` to `projects/` — The Regex and Path Validator Are Load-Bearing

**What goes wrong:**
`session.py` line 93 contains `_FILE_PATH_RE = re.compile(r"apps/[^\s]+/dashboards/[^\s]+\.(?:json|xml)")`. This regex extracts output file paths from the agent's final result text and populates `session.output_files`, which drives the SSE `complete` event's `output_files` payload. If the directory is renamed without updating this regex, the complete event emits `output_files: []`. The React `useWorkflowSSE.ts` handler only calls `saveBuildRecord` when `jsonFile` is found in `outputFiles` — so every build silently fails to record to the KV Store builds collection.

Additionally, `router.py` line 402 hard-validates `json_file.startswith("apps/")` in the `/ui/deploy` endpoint. After the rename, all deploy requests return HTTP 400 "path traversal rejected."

The `/ui/context` endpoint (router.py line 201) scans `project_root / "apps"` for app directories. After rename, this returns empty `apps` and `dashboards` lists, breaking command form dropdowns.

**Why it happens:**
The rename is a filesystem-level change but the code references are scattered across at least 8 files in 4 layers: Python gateway, shell scripts, React hooks/components, and agent instruction markdown files.

**How to avoid:**
Before the filesystem rename, run this grep across the entire repo to find every occurrence:
`grep -r '"apps/"' --include="*.py" --include="*.ts" --include="*.tsx" --include="*.sh" --include="*.md"`.

The complete list of files requiring changes:
- `agent-gateway/src/ui/session.py` — `_FILE_PATH_RE` regex (line 93)
- `agent-gateway/src/ui/router.py` — path validator (line 402), directory scan (lines 201, 231), docstring examples (lines 87, 102)
- `scripts/deploy-dashboard.sh` — usage examples (lines 40-41, 54)
- `scripts/benchmark-dashboard.py` — path inference comment and examples
- `scripts/design-analyzer.py` — example in docstring
- `.claude/commands/dash/studio/create.md` — all `apps/<APP_NAME>/` references (20+ occurrences)
- `.claude/commands/dash/studio/review.md`, `deploy.md`, `update.md`, `theme.md` — path examples
- `CLAUDE.md` — project structure section, all `apps/<app>/` references

Update all of these atomically in the same commit as the filesystem rename.

**Warning signs:**
- `output_files: []` in SSE complete events after a successful build
- HTTP 400 "path traversal rejected" from `/ui/deploy`
- `/ui/context` returns empty `apps` and `dashboards` lists
- KV Store builds collection stays empty after completed runs

**Phase to address:** The rename phase — do not split filesystem rename and code changes across phases.

---

### Pitfall 2: Dashboard Sync Creates 409 Conflict for Already-Deployed Views

**What goes wrong:**
The `/ui/deploy` endpoint POSTs to `servicesNS/nobody/{app}/data/ui/views`. Splunk returns HTTP 409 when a view with that name already exists. The current endpoint (router.py lines 446-449) only accepts 200 and 201 as success — any 409 returns a 500 to the caller.

If the v2.3 milestone adds "sync from gateway to search head on page load" that includes a deploy step, every sync of a previously-deployed dashboard will fail with a gateway 500.

**Why it happens:**
The Splunk views REST API uses POST to create (returns 201) but requires a PUT to the specific resource URI (`/views/{name}`) to update an existing view. The current endpoint does not implement upsert.

**How to avoid:**
Define "sync" strictly as read-only: the sync operation reads file metadata from `apps/` (or `projects/` after rename) and populates the builds list — it does NOT push to Splunk. Dashboard deployment remains an explicit user action only.

If upsert is needed for the deploy endpoint specifically, implement the pattern: POST first, if 409, PUT to `/servicesNS/nobody/{app}/data/ui/views/{name}`.

**Warning signs:**
- "Splunk REST API returned 409" in gateway logs after attempting sync
- HTTP 500 from `/ui/deploy` for any dashboard that was previously deployed

**Phase to address:** Dashboard sync phase — clarify in the plan that sync = file-list awareness, not Splunk push.

---

### Pitfall 3: "View in Splunk" URL Always Points to `Splunk_Ninja` App Regardless of Deploy Target

**What goes wrong:**
`BuildDetailPopup.tsx` constructs the Splunk URL as `/en-US/app/${splunkApp}/${viewName}`. The `splunkApp` falls back to `pathApp` from `parseDashboardPath(build.file_path)`. That parsed app comes from the local file path `apps/Splunk_Ninja/dashboards/...`, which is always `Splunk_Ninja` regardless of where the user actually deployed the dashboard.

When a user creates a dashboard targeting app `search`, the `splunk_app_target` field in the KV Store record is populated from `parsed.app` (the local file path), not from the actual deploy target. The "View in Splunk" link therefore opens `/app/Splunk_Ninja/...` and shows "Dashboard not found."

**Why it happens:**
The file save path (`apps/Splunk_Ninja/dashboards/`) and the Splunk deployment target (user-selected per-run) are decoupled. The KV Store `BuildRecord.splunk_app_target` field exists for this purpose but is populated from the wrong source.

**How to avoid:**
Pass the target Splunk app from the initial run request through to the SSE complete event. Options:
1. Include `splunk_app` in the `RunRequest` body and store it on the `SessionInfo`.
2. Emit it in the `complete` event payload from `_route_sdk_message`.
3. Have the `saveBuildRecord` call in `useWorkflowSSE.ts` use the `selectedApp` from the workflow store rather than deriving it from the file path.

Option 3 is the least invasive: `parsedApp` is replaced with `useWorkflowStore.getState().selectedApp || parsed.app`.

**Warning signs:**
- "View in Splunk" link goes to `Splunk_Ninja` app when user created for a different app
- Link opens Splunk but shows "Dashboard not found in this app"

**Phase to address:** The "Fix View in Splunk link" feature in the polish phase.

---

### Pitfall 4: Animated Construction Preview — Avoid Framer Motion `layout` on Skeleton Panels

**What goes wrong:**
The `PipelineDAG` component already renders 6 animated `motion.div` nodes with SVG rings, CSS glow filters, and `ChatBubble` components. If the animated dashboard construction preview uses Framer Motion's `layout` prop on skeleton panels (a common pattern for "appear and arrange" animations), every panel appearance triggers a full DOM layout pass. With 6 pipeline nodes + 5 connectors + N skeleton panels all animating simultaneously, the browser reflows on every frame. On the Linux VMs that typically run Splunk Enterprise, this drops below 60fps.

**Why it happens:**
`layout` prop forces Framer Motion to read `getBoundingClientRect()` on all `layout`-annotated elements each animation frame to detect position changes. This is a batched read but still requires a synchronous reflow. The existing pipeline nodes correctly use variant-based animation (`animate={status}`) without `layout`, which avoids this. Skeleton preview panels with `layout` break that contract.

**How to avoid:**
- Use CSS `@keyframes` (Tailwind's `animate-pulse` or a custom `shimmer` keyframe) for the skeleton shimmer effect.
- Use a single `motion.div` wrapping the preview container with `initial={{ opacity: 0 }} animate={{ opacity: 1 }}` for the entrance only.
- Do not use `AnimatePresence` with `layout` on individual skeleton panels.
- The preview should render immediately (all panels at once) with a shimmer, not stagger-in with layout animations.

**Warning signs:**
- Chrome DevTools Performance panel shows "Layout Forced" warnings during an active build
- ChatBubble updates cause the skeleton panels to stutter
- Frame rate drops below 60fps when SSE events arrive rapidly

**Phase to address:** Animated construction preview implementation phase.

---

### Pitfall 5: Agent SDK Hooks for `agent_start`/`agent_complete` Are Supplementary, Not Primary

**What goes wrong:**
The v2.3 milestone targets "Structured lifecycle events: tool_start, tool_end, agent_start, agent_complete" and "Pipeline DAG driven by real events, not keyword heuristics." The current `session.py` has `SUBAGENT_TO_STEP` keyword detection as the primary mechanism.

The `ClaudeAgentOptions` in `_run_agent_task` sets `hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[])]}` — currently empty hooks. If the implementation adds SubagentStart/SubagentStop hooks expecting reliable completion events, there is a risk that abnormal agent exits (timeout, tool failure, SIGTERM) do not fire the stop hook. The pipeline DAG would then show a step stuck in "running" after the workflow completes.

**Why it happens:**
SDK lifecycle hooks are best-effort notifications. The SubagentStop hook may not fire when an agent exits via exception path (not a clean ResultMessage). The current fallback — step-transition auto-complete in `useWorkflowSSE.ts` (marking the previous running step complete when a new step starts) — handles this case but only works when a subsequent step starts.

**How to avoid:**
Keep the step-transition auto-complete logic as the primary fallback. Add hook-based events as supplementary signals. Add a terminal cleanup pass: when the `complete` SSE event fires, mark all steps that are still in "running" state as "complete" in the workflow store.

The `completeSession` action in `workflowStore.ts` currently only sets `outputFiles` and `phase` — it does not clean up step states. Add a step cleanup pass there.

**Warning signs:**
- Pipeline DAG shows a step in "running" state after workflow reaches "complete" phase
- Build records in KV Store show no completion state for some steps

**Phase to address:** Agent communication upgrade phase — implement hooks as supplementary to keyword detection.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| `_FILE_PATH_RE` hardcoded to `apps/` | Simple, no SDK changes | Breaks silently on directory rename — `output_files` becomes empty | Never after v2.3 rename — must update atomically |
| `startswith("apps/")` path validator | Simple traversal protection | Must be updated for every directory rename | Never — replace with configurable prefix or derive from project root |
| `parseDashboardPath` derives `app` from file path | Simple parsing | Always returns `Splunk_Ninja` regardless of deploy target | Never for "View in Splunk" link — track actual deploy target separately |
| `saveBuildRecord` fire-and-forget | Non-blocking UI | Silent data loss when KV Store unavailable; no retry or user feedback | Acceptable for analytics; not for primary build records |
| Builds section fetches only on mount | Simple implementation | List goes stale after completing a run; user must navigate away and back | Never for v2.3 — add refetch on session complete |
| `appList` derived from local filesystem `apps/` | No Splunk dependency | Shows filesystem apps, not what Splunk actually has installed | Acceptable for MVP; should be reconciled with live Splunk apps eventually |

---

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Splunk REST views API | POST for both create and update | POST creates (returns 201); PUT updates existing at `/views/{name}` (returns 200) |
| Splunk KV Store (gateway proxy) | Assuming always returns JSON array | Both `[]` and `{"entry": [...]}` shapes exist; router.py lines 496-502 already handle both |
| Splunk Web URL for deployed dashboards | Using absolute `http://hostname:8000/app/...` | Use relative `/en-US/app/{app}/{view}` — browser is already on Splunk Web origin |
| Splunk dashboard XML | Posting raw JSON instead of XML envelope | The REST endpoint requires `<dashboard version="1.1" theme="dark">...</dashboard>` wrapper |
| `_FILE_PATH_RE` → `output_files` → `saveBuildRecord` chain | Not realizing file detection drives KV Store save | If regex fails to match, `output_files` is empty, `jsonFile` is undefined, `saveBuildRecord` never fires |
| Directory rename | Updating Python but not `.claude/commands/*.md` agent instructions | Agents write files to the path specified in their instructions — if not updated, agents save to old path |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Framer Motion `layout` on skeleton panels alongside pipeline node animations | Frame drops, layout thrashing in DevTools | CSS-only shimmer; single entrance motion.div for container | Any time 3+ panels animate simultaneously with pipeline nodes |
| `appendLogLine` unbounded during long builds | Memory growth; UI slowdown after 5000 lines | Already capped at 5000 — but verify `agentLogs` per-step 500-entry cap is enforced in all code paths | 30+ min builds with dense tool output |
| `useWorkflowSSE` `handleSSEEvent` re-renders on each `steps` change | Stale closure risk if steps array mutates frequently | `steps` in dep array is intentional for auto-complete — monitor for unnecessary re-renders during rapid SSE events | When 10+ SSE events/second arrive (active Builder phase) |
| Builds section not refreshing after run | User must navigate away to see new build | Refetch or optimistic append on session complete | After every completed run |

---

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| Updating `startswith("apps/")` to `startswith("projects/")` without also calling `.resolve()` | Path traversal still possible with `projects/../../etc/passwd` | After rename, validate: `resolved_path = (project_root / json_path).resolve()`, assert it is under `project_root / "projects"` |
| `cors_origins = ["*"]` in production | Cross-origin requests to gateway from any site | CLAUDE.md already flags this as needing revisit — v2.3 polish phase should not worsen this |

---

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Builds list stale after completing a run | User thinks build failed or wasn't recorded | Refetch `/ui/builds` when SSE `complete` fires, or append optimistically |
| "View in Splunk" points to wrong app | Link opens 404 in Splunk_Ninja when dashboard was deployed elsewhere | Track `splunk_app_target` from run request, not file path |
| Animated preview rendered inside blurred form layer | Preview is blurred and dimmed during the run | Preview must be inside the running overlay `motion.div` (z-20), not inside the blurred form `div` |
| Deploy button visible after workflow that already deployed | User double-deploys; Splunk returns 409 | Replace Deploy button with "Re-deploy" after a successful run; make "View in Splunk" the primary CTA |

---

## "Looks Done But Isn't" Checklist

- [ ] **Directory rename:** `_FILE_PATH_RE` updated — verify by running a build and checking `output_files` in SSE complete event is non-empty
- [ ] **Directory rename:** `/ui/deploy` path validator updated — verify by POSTing `projects/Splunk_Ninja/dashboards/foo.json`, expect 200 not 400
- [ ] **Directory rename:** `/ui/context` returns projects list, not empty — verify by calling the endpoint after gateway restart
- [ ] **Directory rename:** All `.claude/commands/dash/studio/*.md` agent instructions updated — verify by running `/dash:studio:create` and checking agent saves to `projects/`, not `apps/`
- [ ] **Dashboard sync:** Does not auto-deploy on page load — verify no POST calls to Splunk in network tab on page load
- [ ] **View in Splunk:** URL uses actual deploy target app, not local file path app — verify by creating a dashboard for `search` app and checking link
- [ ] **Animated preview:** No Framer Motion `layout` prop on skeleton panels — verify in source and DevTools Performance (no "Layout Forced")
- [ ] **Pipeline steps:** All steps reach complete/error state at session end — verify no steps stuck in "running" after complete
- [ ] **Builds section:** Refreshes after a completed run without navigation away — verify by running a build and watching builds list update

---

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Regex not updated before rename | HIGH | Builds succeed but build records empty; update regex, restart gateway, re-run test build |
| Deploy 409 on sync | LOW | Remove any auto-deploy from sync; revert to explicit user action only |
| View in Splunk wrong app | LOW | Update `saveBuildRecord` call to use `selectedApp` from store; update existing KV records manually |
| Animated preview layout thrashing | MEDIUM | Replace `layout`-based animation with CSS-only shimmer; retest pipeline performance |
| Pipeline steps stuck in running | LOW | Add step cleanup in `completeSession` action — mark non-idle, non-complete steps as complete |

---

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| `_FILE_PATH_RE` not updated | Rename phase (atomic with filesystem rename) | Build a dashboard; SSE complete event has non-empty `output_files` |
| `/ui/deploy` path validator not updated | Rename phase (same commit) | POST `projects/` prefix to `/ui/deploy`; expect 200 not 400 |
| Agent `.md` instructions not updated | Rename phase (same commit) | Run `/dash:studio:create`; agent saves to `projects/` directory |
| Sync triggers deploy on load | Sync phase — define as read-only | Open Dashboards page; network tab shows no POST calls to Splunk |
| View in Splunk wrong app | Polish/fix phase | Create for non-Ninja app; link URL matches target |
| Animated preview layout thrashing | Preview implementation phase | DevTools Performance shows no "Layout Forced" during active build |
| Steps stuck running at session end | Agent communication upgrade phase | All 6 nodes show terminal state after workflow finishes |

---

## Sources

- `agent-gateway/src/ui/session.py` — `_FILE_PATH_RE` regex line 93; `SUBAGENT_TO_STEP` dict; step auto-complete logic
- `agent-gateway/src/ui/router.py` — path validator line 402; deploy endpoint upsert gap lines 446-449; context endpoint lines 199-232
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx` — `splunkUrl` construction from `parseDashboardPath`
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — `saveBuildRecord` call site; `output_files` dependency chain
- `apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineNode.tsx` — variant-based animation approach (no `layout`)
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — `completeSession` action; log/agentLog caps
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — `parseDashboardPath`; `saveBuildRecord`
- `.claude/commands/dash/studio/create.md` — 20+ `apps/<APP_NAME>/` path references
- `CLAUDE.md` — CORS wildcard warning; path conventions

---
*Pitfalls research for: Splunk Ninja UI v2.3 — Projects, Sync, Live Preview & Polish*
*Researched: 2026-04-13*

---

---

# Pitfalls Research (Prior Milestone)

**Domain:** Agent SDK Migration — Claude CLI subprocess to `claude-agent-sdk` Python library in a production FastAPI gateway
**Researched:** 2026-04-14
**Confidence:** HIGH for SDK behavior (verified against official docs at code.claude.com/docs/en/agent-sdk); HIGH for current gateway code (verified against session.py, router.py, agents/base.py); MEDIUM for multi-stage orchestration patterns (SDK supports session resume but multi-turn pipeline design is not explicitly documented end-to-end)

---

## Critical Pitfalls

---

### Pitfall 1: `canUseTool` Q&A Requires Streaming Input Mode — Single `prompt=str` Mode Silently Drops It

**What goes wrong:**
The gateway's current Q&A mechanism (`AskUserQuestion` → SSE → user answer → `inject_answer` via stdin) works because the CLI subprocess keeps a stdin pipe open. In the SDK, the equivalent is `canUseTool` callback on `ClaudeAgentOptions`. However, `canUseTool` only fires when the SDK is in **streaming input mode** — i.e., when `prompt` is an `AsyncIterable[dict]`, not a plain `str`. When `prompt` is a string (the simpler "single message" mode), the SDK's stream closes before the `canUseTool` callback can be invoked.

The official docs state explicitly: "In Python, `can_use_tool` requires streaming mode and a `PreToolUse` hook that returns `{"continue_": True}` to keep the stream open. Without this hook, the stream closes before the permission callback can be invoked."

If `prompt` is passed as a string and `canUseTool` is set, the agent will either block silently on the `AskUserQuestion` tool call or skip it without surfacing it to the Python layer, and the Q&A flow is lost entirely. The SSE stream gets no `question` event; the user sees no prompt.

**Why it happens:**
The SDK uses two internal transport modes. String prompts use a one-shot "fire and forget" path. The interactive path (with permission callbacks and hooks) requires a persistent generator that stays open until the SDK finishes. The dummy `PreToolUse` hook keeps the generator alive between tool calls.

**Consequences:**
- All `AskUserQuestion` tool calls silently fail or are swallowed
- Dashboard Builder's planning phase never pauses for user Q&A
- Users see build runs complete without asking them anything
- No error is raised — the behavior is just wrong

**Prevention:**
Use `ClaudeSDKClient` as an async context manager (which provides the correct streaming mode). The prompt is submitted via `await client.query(message_generator())` where `message_generator()` is an async generator. Pass `canUseTool` in `ClaudeAgentOptions`. Also register a dummy `PreToolUse` hook:

```python
from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions, HookMatcher

async def dummy_hook(input_data, tool_use_id, context):
    return {"continue_": True}

options = ClaudeAgentOptions(
    can_use_tool=can_use_tool_callback,
    hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[dummy_hook])]},
)
async with ClaudeSDKClient(options=options) as client:
    await client.query(message_generator())
    async for message in client.receive_response():
        ...
```

**Detection:**
- No `question` SSE events ever emitted during a build run that should ask clarifying questions
- `AskUserQuestion` tool call appears in `AssistantMessage` content blocks but `canUseTool` is never called
- Builder agent completes in abnormally short time (skipped the Q&A turns)

**Phase to address:**
Phase 1 (SDK architecture design) — get the streaming mode right before any other feature.

---

### Pitfall 2: `canUseTool` Answer Injection Requires `updated_input` Format, Not stdin JSON

**What goes wrong:**
The current gateway injects Q&A answers by writing a `tool_result` JSON message to the CLI's stdin (`inject_answer` in `session.py`, line 597). The SDK does not expose stdin. The entire injection mechanism must be replaced. In the SDK, the answer is returned by the `canUseTool` callback itself as a `PermissionResultAllow(updated_input={...})` object. This means the `canUseTool` callback **must block** (by awaiting an `asyncio.Event`) until the user has answered via the REST endpoint.

The answer format is also different. The current stdin format is:
```json
{"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "...", "content": "answer"}]}}
```

The SDK format for `AskUserQuestion` answers is:
```python
PermissionResultAllow(updated_input={
    "questions": input_data["questions"],   # pass-through required
    "answers": {"Question text?": "Selected label"}  # key = question text, value = option label
})
```

The key is the **question text string**, not the `tool_use_id`. The `tool_use_id` is no longer used as the answer routing key — the `canUseTool` callback's return value is the answer.

**Consequences:**
- `inject_answer` endpoint writes to stdin that no longer exists → unhandled error
- Even if stdin were available, the answer format does not match → agent never unblocks
- The whole Q&A mechanism is dead until rewritten

**Prevention:**
Replace `inject_answer` with an asyncio event gate pattern:
1. `canUseTool` callback receives `AskUserQuestion` call
2. Callback stores `input_data["questions"]` in the `SessionInfo` as `pending_question`
3. Callback clears `qa_event` (an `asyncio.Event`)
4. Callback emits a `question` SSE event
5. Callback `await session.qa_event.wait()` — blocks until answered
6. The REST `POST /ui/answer/{session_id}` endpoint sets `session.pending_answer` and fires `session.qa_event.set()`
7. Callback returns `PermissionResultAllow(updated_input={...})` using `session.pending_answer`

This replaces the stdin write with an in-memory asyncio event. The `tool_use_id` in the SSE `question` event is no longer needed for routing but can be kept for client-side correlation.

**Detection:**
- `inject_answer` receives a 200 OK but the build never resumes (stdin no longer connected)
- `canUseTool` callback is never unblocked (missed event pattern)
- `session.qa_event.set()` called but `updated_input` format wrong → agent misinterprets answers

**Phase to address:**
Phase 1 (Q&A mechanism redesign) — design the event gate before any wiring.

---

### Pitfall 3: MCP Servers Are Not Auto-Discovered From `.mcp.json` — Must Be Explicit

**What goes wrong:**
The Claude CLI auto-discovers the `.mcp.json` file at the project root and connects all configured MCP servers at startup. The Agent SDK does **not** do this by default. `setting_sources` defaults to empty in SDK v0.1.0+. The Splunk MCP server (`splunk-mcp` and `splunk-remote`) will not be available unless they are explicitly passed in `ClaudeAgentOptions.mcp_servers`.

If MCP servers are omitted, every SPL query tool call (`mcp__splunk__get_indexes_and_sourcetypes`, `mcp__splunk-remote__splunk_run_query`, etc.) that the Dashboard Builder agent uses will fail with "tool not found" — silently in the worst case, or with an error message that Claude reports as tool unavailable.

**Consequences:**
- Dashboard Builder cannot discover indexes or test SPL queries
- Agent either fails immediately or proceeds without data discovery (produces empty/placeholder dashboards)
- Optimizer cannot test search queries during consolidation
- No error until Claude attempts the first MCP tool call

**Prevention:**
Read `.mcp.json` from the project root at gateway startup and pass the `mcpServers` dict to every agent `ClaudeAgentOptions`. Alternatively, set `setting_sources=["project"]` in options — but this is more coarse-grained (it also loads CLAUDE.md, slash commands, etc. which may conflict with explicit system prompts):

```python
import json, pathlib

def load_mcp_servers(project_root: str) -> dict:
    mcp_path = pathlib.Path(project_root) / ".mcp.json"
    if mcp_path.exists():
        data = json.loads(mcp_path.read_text())
        return data.get("mcpServers", {})
    return {}

# Per query:
options = ClaudeAgentOptions(
    mcp_servers=load_mcp_servers(project_root),
    allowed_tools=["mcp__splunk__*", "mcp__splunk-remote__*", "Read", "Write", "Bash", ...],
)
```

Also: MCP tool names require explicit `allowed_tools` entries. Wildcards work: `"mcp__splunk__*"`. Without them, Claude can see the tools are available but cannot call them.

**Detection:**
- Build run reports "tool not found: mcp__splunk-mcp__get_indexes_and_sourcetypes"
- `SystemMessage` with `subtype="init"` shows `mcp_servers` array empty or with `status: "failed"`
- Dashboard Builder produces a dashboard with hardcoded placeholder queries instead of discovered ones

**Phase to address:**
Phase 1 (SDK agent factory) — MCP wiring must be part of the initial agent construction.

---

### Pitfall 4: System Prompt and Agent `.md` Files Are Not Loaded Automatically — `setting_sources` Must Be Explicit

**What goes wrong:**
The CLI subprocess reads the project's `CLAUDE.md`, `.claude/agents/*.md` files, and slash command definitions automatically. The SDK v0.1.0 broke this: settings sources are empty by default. This affects two things:

1. **Agent system prompts:** The `.claude/agents/dashboard-builder.md` file (700+ lines of schema, anti-patterns, conventions) is not loaded as a system prompt. The agent operates with only a minimal generic prompt.
2. **Self-learning:** When the agent calls `Write` to update its own `.md` file (the existing self-learning mechanism), the write succeeds at the filesystem level — but on the *next run*, the updated `.md` file is still not loaded unless `setting_sources` includes `"project"`.

If `system_prompt` is set explicitly in `ClaudeAgentOptions`, it overrides all filesystem-based system prompts — `setting_sources` has no additive effect on an explicit `system_prompt`. The correct SDK approach for agent `.md` files is to read them in Python and pass the content as `system_prompt`:

```python
agent_md = pathlib.Path(project_root) / ".claude/agents/dashboard-builder.md"
system_prompt = agent_md.read_text(encoding="utf-8")

options = ClaudeAgentOptions(system_prompt=system_prompt, ...)
```

This also solves the self-learning concern: the Python gateway reads the `.md` file fresh at session creation time, so any agent-written updates from a prior run are picked up on the next run.

**Consequences:**
- Dashboard Builder runs without schema knowledge, anti-patterns, or conventions → produces incorrect dashboards
- Self-learning writes succeed but are never re-loaded → agents cannot learn from mistakes
- The `CLAUDE.md` project context is also not loaded → agent doesn't know project structure

**Prevention:**
Read agent `.md` files in Python before constructing `ClaudeAgentOptions`. One factory function per agent stage:

```python
def build_builder_options(project_root: str, ...) -> ClaudeAgentOptions:
    md_path = pathlib.Path(project_root) / ".claude/agents/dashboard-builder.md"
    system_prompt = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
    return ClaudeAgentOptions(
        system_prompt=system_prompt,
        mcp_servers=load_mcp_servers(project_root),
        allowed_tools=[...],
    )
```

Self-learning is preserved because the file write still works (Write tool hits the filesystem) and the next `md_path.read_text()` picks it up.

**Detection:**
- Dashboard Builder produces dashboards with obvious schema errors (wrong viz types, missing `dataSources`)
- Agent does not follow known anti-patterns list (e.g., uses `encoding` blocks)
- Dashboard output format does not follow naming conventions (`ds_`, `viz_`, `input_` prefixes)

**Phase to address:**
Phase 1 (agent factory design) — establish the system prompt loading pattern before any agent execution code.

---

### Pitfall 5: Multi-Stage Pipeline Orchestration Has No SDK-Native Sequential Chaining — Must Be Implemented in Python

**What goes wrong:**
The CLI subprocess runs a single top-level slash command (e.g., `/dash:studio:create`) that orchestrates all pipeline stages (Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy) through sub-agent dispatching. With the SDK, this top-level orchestrator is gone. The six stages must be run as six sequential Python `query()` or `ClaudeSDKClient.query()` calls in the gateway.

The SDK supports session resumption (`resume=session_id`) to carry context forward between stages. But: session files are stored on disk at `~/.claude/projects/<encoded-cwd>/<session-id>.jsonl`. In a Dockerized gateway, the working directory encoding must be consistent across all stage queries. If `cwd` differs between stage calls (even by trailing slash), the resume will silently start a fresh session instead of continuing.

Additionally, the SDK's `session_id` is only available from the `ResultMessage` at the end of each stage. The pipeline must capture it and pass it to the next stage's `resume` option.

**Consequences:**
- Stage 2 (Optimizer) starts with no knowledge of what Stage 1 (Builder) produced → operates on wrong/empty context
- Context loss between stages → Viz Tuner doesn't know what panels exist → produces mismatched options
- Theme Builder doesn't know panel semantics → assigns wrong colors
- If `cwd` differs between stages, each stage is completely independent (no shared session history)

**Prevention:**
Use `ClaudeSDKClient` for the full pipeline run (one `async with` block, sequential `client.query()` calls). This provides automatic session tracking without manual session ID management:

```python
async with ClaudeSDKClient(options=base_options) as client:
    await client.query(builder_prompt)
    async for msg in client.receive_response():
        ...  # stream Builder events to SSE

    await client.query(optimizer_prompt)
    async for msg in client.receive_response():
        ...  # stream Optimizer events to SSE

    # etc. through all stages
```

The same `client` instance carries context automatically. No need to track session IDs between stages.

Alternatively, if stages must run in separate calls (e.g., for long-running tasks that need independent cancellation), capture `ResultMessage.session_id` from each stage and pass `resume=session_id` to the next. Ensure `cwd` (the working directory passed to the SDK) is identical across all stages.

**Detection:**
- Optimizer runs but produces output unrelated to Builder's dashboard JSON (no shared context)
- Each pipeline stage's `SystemMessage.subtype == "init"` shows a different `session_id` when they should share one
- Theme Builder assigns colors to panels that don't exist in the Builder's output

**Phase to address:**
Phase 2 (pipeline orchestration design) — choose `ClaudeSDKClient` continuous-client or explicit `resume=` before writing any stage execution code.

---

### Pitfall 6: Long-Running Agents (5-10 min) Are Not Handled by the SDK's Default Watchdog — Timeouts Must Be Managed by the Gateway

**What goes wrong:**
The current gateway has a 60-second "hung process" watchdog in `_stream_with_watchdog()` that kills the CLI subprocess if no stdout line is received in 60 seconds. Dashboard Builder runs can take 5-10 minutes. The watchdog was configured for this with `timeout=60` and the intent was to detect stuck processes, not slow ones. However, the 60-second window is dangerously tight for agents doing large MCP queries.

In the SDK, there is no equivalent watchdog built in. The SDK's async generator simply waits for the next message indefinitely. If the CLI subprocess (which the SDK still spawns internally) hangs, the Python `async for` loop over `client.receive_response()` will hang too — forever, unless the gateway implements its own timeout.

The SDK's `ClaudeAgentOptions` has a `timeout` field for individual tool calls, but not for the overall session.

**Consequences:**
- A stuck agent (e.g., MCP server unresponsive) hangs the gateway's asyncio event loop indefinitely
- The SSE stream stops emitting events; the browser shows "connection lost" / reconnect loop
- The session never transitions to ERROR or COMPLETE → `WorkflowSessionManager` never releases the session lock → all subsequent runs return 409

**Prevention:**
Wrap the `client.receive_response()` async for loop with `asyncio.wait_for()` with a generous timeout (e.g., 600 seconds for a full pipeline run, 120 seconds per stage). If timeout fires, call `client.interrupt()` to signal the SDK's internal subprocess, then drain with `receive_response()` to get the `ResultMessage(subtype="error_during_execution")`:

```python
async def run_stage_with_timeout(client, stage_timeout_s=120):
    try:
        async for msg in asyncio.wait_for(
            collect_messages(client.receive_response()),
            timeout=stage_timeout_s
        ):
            yield msg
    except asyncio.TimeoutError:
        await client.interrupt()
        async for msg in client.receive_response():
            if isinstance(msg, ResultMessage):
                # subtype == "error_during_execution" for interrupted tasks
                yield error_event(msg)
```

Also implement session lock release in the finally block — identical to the current `_cleanup()` pattern.

**Detection:**
- SSE stream emits heartbeats indefinitely with no `complete` or `error` events
- `WorkflowSessionManager.get_active_session()` returns a session that started >10 minutes ago
- Gateway process memory grows (asyncio task accumulates without cleanup)
- Browser UI shows "reconnecting..." in loop

**Phase to address:**
Phase 2 (SDK session manager) — wrap every stage execution in a timeout before any integration testing.

---

### Pitfall 7: Cancellation Model Changes — `process.terminate()` → `client.interrupt()` → `receive_response()` Drain

**What goes wrong:**
The current `cancel_session()` calls `session.process.terminate()` (SIGTERM on the CLI subprocess) followed by `process.wait()`. In the SDK, the caller does not have direct access to the subprocess — the SDK manages it internally. Calling SIGTERM on the SDK process is possible but the SDK's internal subprocess manager may not clean up its own child processes cleanly, leaving zombie `node` (for MCP) or `claude` processes.

The correct SDK cancellation pattern requires:
1. `await client.interrupt()` — sends a cancel signal to the running task
2. Drain `client.receive_response()` until a `ResultMessage` with `subtype="error_during_execution"` arrives
3. Only then is the session considered terminated

If the drain step is skipped, the next `client.query()` call will block or behave unpredictably. The SDK docs state: "After `interrupt()`, you must drain messages with `receive_response()` before sending a new query."

**Consequences:**
- `cancel_session()` calls `process.terminate()` on a handle that no longer refers to a clean subprocess
- MCP server subprocesses (the `npx mcp-remote` node process) are left running after cancel
- `WorkflowSessionManager` marks the session CANCELLED but the SDK's internal state is inconsistent
- If the user starts a new session, the SDK's internal client is in an interrupted-but-not-drained state → new queries fail

**Prevention:**
Replace `session.process.terminate()` with the SDK's `client.interrupt()` + drain pattern. Store the `ClaudeSDKClient` instance on `SessionInfo` instead of `asyncio.subprocess.Process`:

```python
@dataclass
class SessionInfo:
    ...
    client: ClaudeSDKClient | None = None  # replaces: process: asyncio.subprocess.Process
```

Cancel implementation:
```python
async def cancel_session(self, session_id: str) -> None:
    session = self.get_session(session_id)
    if session and session.client:
        try:
            await session.client.interrupt()
            async for msg in session.client.receive_response():
                if isinstance(msg, ResultMessage):
                    break
        except Exception:
            pass
    session.status = WorkflowStatus.CANCELLED
    await _enqueue_event(session, "error", {"message": "cancelled"})
```

**Detection:**
- `ps aux` after cancel shows lingering `node` processes (MCP servers not cleaned up)
- New build run after cancel returns SDK error "cannot query while interrupted"
- Gateway memory grows after repeated cancel operations

**Phase to address:**
Phase 1 (SDK session manager design) — redefine `SessionInfo.process` → `SessionInfo.client` before writing cancel logic.

---

### Pitfall 8: `ResultMessage.subtype` Values Differ From CLI `stream-json` `is_error` Field

**What goes wrong:**
The current `_route_stream_json_line` detects errors via:
```python
is_error = data.get("is_error", False)
subtype = data.get("subtype", "")
if is_error or subtype == "error":
    ...
```

The SDK's `ResultMessage` uses `subtype` with richer values:
- `"success"` — completed normally
- `"error_during_execution"` — tool or agent error
- `"error_max_turns"` — hit max_turns limit
- `"error_max_budget_usd"` — hit cost limit
- `"error_during_execution"` — also used for interrupted tasks

The field `is_error` does not exist on the SDK's `ResultMessage`. Checking only `is_error` will never detect errors; checking only `subtype == "error"` misses `"error_during_execution"`, `"error_max_turns"`, etc.

**Consequences:**
- Error results are silently treated as successes → SSE sends `complete` event instead of `error`
- UI pipeline DAG shows all stages green even when an agent failed
- Output files listed from a failed run (empty or partial JSON)

**Prevention:**
Replace the error check with SDK-correct logic:
```python
if isinstance(msg, ResultMessage):
    if msg.subtype == "success":
        # success path
    else:
        # all other subtypes are errors
        error_msg = msg.result or f"Agent error: {msg.subtype}"
        session.status = WorkflowStatus.ERROR
```

**Detection:**
- Build run where Builder fails (e.g., invalid SPL) but UI shows "Complete" with green checkmarks
- SSE `complete` event received with empty `output_files`
- Activity dashboard shows 100% success rate even during development with known failures

**Phase to address:**
Phase 1 (SSE event routing) — update error detection before any end-to-end testing.

---

### Pitfall 9: `AskUserQuestion` Not Available in Subagents — Cannot Use Q&A Inside Sub-Agent Dispatched Stages

**What goes wrong:**
The official SDK docs state: "Subagents: `AskUserQuestion` is not currently available in subagents spawned via the Agent tool."

If the pipeline uses the `Agent` tool (having the main orchestrator spawn Dashboard Builder as a subagent), the Builder cannot ask the user clarifying questions — it will receive "tool not found" or the question will be silently dropped.

This is not an issue if each stage is run as a top-level `client.query()` call directly from Python. But it becomes a pitfall if the migration attempts to replicate the CLI's approach of having a top-level orchestrator spawn sub-agents via the `Agent` tool.

**Consequences:**
- Dashboard Builder's Q&A turns fail silently inside subagents
- Builder proceeds with incomplete information → produces wrong dashboards
- No error message to the user — just incorrect output

**Prevention:**
Do not use the `Agent` tool to spawn pipeline stages from an orchestrator agent. Instead, run each stage directly from Python as sequential `client.query()` calls (or `ClaudeSDKClient.query()` calls). The system prompt for each stage is the `.md` file loaded by Python, not auto-discovered by a subagent dispatch. This is the architecturally cleaner approach anyway — Python is the orchestrator, Claude is the executor per stage.

**Detection:**
- No `question` SSE events during Builder stage even when the agent text says "Let me ask..."
- Builder completes without the expected Q&A clarification for ambiguous prompts

**Phase to address:**
Phase 1 (pipeline architecture) — confirm "Python as orchestrator" design before writing any agent code.

---

### Pitfall 10: Token Metrics Are in a Different Location — `ResultMessage.usage` Not `data.get("usage")`

**What goes wrong:**
The current gateway extracts LLM token metrics from the CLI's `result` stream-json event:
```python
usage = data.get("usage", {})
input_tokens = usage.get("input_tokens", 0)
output_tokens = usage.get("output_tokens", 0)
cost_usd = data.get("total_cost_usd", 0)
```

In the SDK, this data is on `ResultMessage`:
```python
isinstance(msg, ResultMessage) and msg.usage  # dict with input_tokens, output_tokens, cache_*
msg.total_cost_usd                             # float | None
msg.duration_ms                                # int
msg.num_turns                                  # int
```

The key difference: `total_cost_usd` may be `None` in SDK (not 0). The `usage` dict also includes `cache_creation_input_tokens` and `cache_read_input_tokens` fields that the current HEC event schema doesn't capture — but they're valuable for context caching optimization work.

**Consequences:**
- HEC `ninja:activity` events show 0 tokens for all SDK runs (broken activity dashboard)
- Cost tracking goes dark post-migration
- `None` cost treated as 0 without a guard → division-by-zero or `None` serialization errors in JSON

**Prevention:**
Update the HEC dual-write in the new session manager to use `ResultMessage` fields:
```python
if isinstance(msg, ResultMessage) and msg.usage and _hec_writer is not None:
    await _hec_writer._post(json.dumps({
        "event": {
            "session_id": session.session_id,
            "event_type": "llm_usage",
            "input_tokens": (msg.usage or {}).get("input_tokens", 0),
            "output_tokens": (msg.usage or {}).get("output_tokens", 0),
            "cache_read_tokens": (msg.usage or {}).get("cache_read_input_tokens", 0),
            "cost_usd": msg.total_cost_usd or 0.0,
            "duration_ms": msg.duration_ms,
            "num_turns": msg.num_turns,
        },
        ...
    }))
```

**Detection:**
- Activity dashboard shows 0 tokens and 0 cost for all v2 runs
- HEC `ninja:activity` events have `input_tokens: 0` after migration
- TypeError in HEC logging if `total_cost_usd` is None and treated as numeric

**Phase to address:**
Phase 3 (HEC telemetry) — update metric extraction as part of the SSE routing rewrite.

---

## Moderate Pitfalls

---

### Pitfall 11: `PermissionResultAllow` / `PermissionResultDeny` Must Be Imported From `claude_agent_sdk.types` — Wrong Module Causes AttributeError

**What goes wrong:**
`PermissionResultAllow` and `PermissionResultDeny` are in `claude_agent_sdk.types`, not `claude_agent_sdk` directly. The `canUseTool` callback type signature is:
```python
Callable[[str, dict, ToolPermissionContext], Awaitable[PermissionResultAllow | PermissionResultDeny]]
```
Returning a plain `dict` (e.g., `{"behavior": "allow", "updated_input": {...}}`) instead of a `PermissionResultAllow` instance causes a silent type error — the SDK may accept it or raise a validation error depending on version.

**Prevention:**
Always import from `claude_agent_sdk.types`:
```python
from claude_agent_sdk.types import PermissionResultAllow, PermissionResultDeny, ToolPermissionContext
```
Add a type check in the callback to ensure return values are always typed correctly.

---

### Pitfall 12: `CLINotFoundError` Is Thrown If `claude` Binary Is Not in PATH — Obscure Failure Mode in Docker

**What goes wrong:**
The SDK internally spawns the `claude` CLI binary. If the binary is not installed or not in PATH inside the Docker container, the SDK raises `CLINotFoundError` (subclass of `CLIConnectionError`). This is the same binary the current gateway already spawns directly — so this is not a new problem — but the error is raised at `client.query()` time, not at `ClaudeSDKClient` construction time. If not caught, it propagates as an unhandled exception in the asyncio task, and the session manager never transitions to ERROR state — the session is stuck as RUNNING forever.

**Prevention:**
At gateway startup, verify `claude` is in PATH and log a clear error if not. Catch `CLINotFoundError` and `CLIConnectionError` in the session task's outer try/except and transition the session to ERROR:

```python
from claude_agent_sdk import CLINotFoundError, CLIConnectionError

try:
    async with ClaudeSDKClient(options=options) as client:
        ...
except (CLINotFoundError, CLIConnectionError) as exc:
    session.status = WorkflowStatus.ERROR
    session.error_message = f"Claude CLI not available: {exc}"
    await _enqueue_event(session, "error", {"message": str(exc)})
```

---

### Pitfall 13: SDK Session Files Accumulate in `~/.claude/projects/` — Gateway Must Manage Disk Usage

**What goes wrong:**
Every `query()` call writes a session `.jsonl` file to `~/.claude/projects/<encoded-cwd>/`. In a production gateway running 10-50 builds per day, this directory grows without bound. A full pipeline run (6 stages) may produce 6 session files. Session files are not automatically deleted.

**Prevention:**
Implement periodic cleanup of old session files (>7 days) using `list_sessions()` from the SDK. Or disable session persistence for non-interactive runs by using `query()` (standalone, not `ClaudeSDKClient`) with `continue_conversation=False` — but this forfeits the context-chaining benefit between stages.

The better tradeoff: keep session files for 24 hours (useful for debugging failed builds), then delete. Add a background cleanup task to the gateway lifespan.

---

### Pitfall 14: `allowed_tools` Must Include Every Tool the Agent Needs — Missing Tools Are Silent

**What goes wrong:**
The current CLI subprocess uses `--dangerously-skip-permissions` which allows all tools without approval. In the SDK, `allowed_tools` must be explicit. If a tool is omitted from `allowed_tools`, Claude will see it in the tool registry but the SDK will block it — without raising a Python exception. Claude may attempt to use the tool, get a "permission denied" response, and either retry or skip the operation silently.

For the Dashboard Builder, the required tools are: `Read`, `Write`, `Bash`, `Glob`, `Grep`, `WebSearch`, `WebFetch`, `AskUserQuestion`, plus all MCP tools (`mcp__splunk__*`, `mcp__splunk-remote__*`).

**Prevention:**
Define an explicit `ALLOWED_TOOLS` constant per agent stage. Set `permission_mode="acceptEdits"` as a fallback for built-in tools, and use `allowed_tools` for explicit MCP tool allowlisting:

```python
BUILDER_TOOLS = [
    "Read", "Write", "Edit", "Bash", "Glob", "Grep",
    "WebSearch", "WebFetch", "AskUserQuestion",
    "mcp__splunk__*", "mcp__splunk-remote__*",
]
```

---

## Minor Pitfalls

---

### Pitfall 15: `include_partial_messages=True` Required for Real-Time Streaming — Default Is Final Messages Only

**What goes wrong:**
By default, `query()` only emits full `AssistantMessage` objects when complete. For real-time pipeline DAG animations (the "chat bubbles" showing what Claude is doing), the UI needs partial text as it streams. This requires `ClaudeAgentOptions(include_partial_messages=True)` which emits `StreamEvent` messages. Without it, the SSE stream has long silences and then a burst of events when a full message completes.

**Prevention:**
Set `include_partial_messages=True` in options for all pipeline stage agents. Route `StreamEvent` messages to the SSE `progress` event type.

---

### Pitfall 16: Session Resume Silently Falls Back to Fresh Session if `cwd` Doesn't Match

**What goes wrong:**
When using `resume=session_id` to chain pipeline stages, the session file lookup is keyed by `<encoded-cwd>`. If Python's `os.getcwd()` or the explicitly set working directory differs by even a trailing slash between stage calls, the SDK cannot find the session file and silently starts a fresh session. This is a common Docker pitfall where entrypoint scripts normalize paths differently.

**Prevention:**
Pin the `cwd` to an explicit absolute path derived from `__file__` at startup and use it consistently for all SDK calls:
```python
PROJECT_ROOT = str(pathlib.Path(__file__).resolve().parent.parent.parent)
```
Pass this as the working directory to all agent calls. Do not use `os.getcwd()` — it can vary based on how the container was started.

---

### Pitfall 17: `canUseTool` Blocks the Asyncio Event Loop If Not Awaited Correctly — Must Use asyncio.Event Not threading.Event

**What goes wrong:**
The Q&A gate pattern requires blocking inside the `canUseTool` callback until the REST endpoint fires the answer. If `threading.Event.wait()` is used (as might be tempting from the synchronous tool runner pattern in `base.py`), it will block the entire asyncio event loop thread, preventing the REST `/ui/answer` endpoint from ever receiving the answer — deadlock.

**Prevention:**
Use `asyncio.Event` throughout. The `canUseTool` callback is `async def`, so `await session.qa_event.wait()` is correct. The `inject_answer` REST handler calls `session.qa_event.set()` from the same event loop. This is identical to the existing `session.qa_event` pattern in `session.py` — the mechanism transfers cleanly.

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|----------------|------------|
| SDK architecture choice | Streaming mode required for canUseTool (Pitfall 1) | Use ClaudeSDKClient, not prompt=str mode, from the start |
| Q&A answer injection | stdin no longer available; answer format changed (Pitfall 2) | asyncio.Event gate + PermissionResultAllow return value |
| MCP tool wiring | .mcp.json not auto-loaded (Pitfall 3) | Explicit mcp_servers in options from project root |
| Agent system prompts | .md files not loaded automatically (Pitfall 4) | Python reads .md files; passes as system_prompt string |
| Pipeline stage chaining | No native sequential orchestration (Pitfall 5) | ClaudeSDKClient one-client or resume= pattern |
| Session cancellation | process.terminate() → client.interrupt() + drain (Pitfall 7) | Store client on SessionInfo; drain in cancel handler |
| Error detection | is_error field gone; subtype values different (Pitfall 8) | Check ResultMessage.subtype != "success" |
| HEC telemetry | Token metrics on ResultMessage not stream-json dict (Pitfall 10) | Update HEC write to use ResultMessage.usage |
| Long-running agents | No SDK watchdog; asyncio loop can hang (Pitfall 6) | asyncio.wait_for() wrapping receive_response() per stage |
| Subagent Q&A | AskUserQuestion not available in subagents (Pitfall 9) | Python orchestrates stages; no Agent-tool dispatch |

---

## Sources

- Official Agent SDK Python Reference: https://code.claude.com/docs/en/agent-sdk/python (verified 2026-04-14)
- Agent SDK Overview: https://code.claude.com/docs/en/agent-sdk/overview (verified 2026-04-14)
- Handle Approvals and User Input: https://code.claude.com/docs/en/agent-sdk/user-input (verified 2026-04-14)
- Sessions guide: https://code.claude.com/docs/en/agent-sdk/sessions (verified 2026-04-14)
- MCP Integration: https://code.claude.com/docs/en/agent-sdk/mcp (verified 2026-04-14)
- Streaming vs Single Mode: https://code.claude.com/docs/en/agent-sdk/streaming-vs-single-mode (verified 2026-04-14)
- Migration Guide (claude-code-sdk → claude-agent-sdk): https://code.claude.com/docs/en/agent-sdk/migration-guide (verified 2026-04-14)
- Live codebase: `agent-gateway/src/ui/session.py` — WorkflowSessionManager, inject_answer, qa_event, _run_agent_task, watchdog, process.terminate()
- Live codebase: `agent-gateway/src/ui/router.py` — cancel_session, SSE streaming, answer endpoint
- Live codebase: `agent-gateway/src/agents/base.py` — existing tool_runner pattern, asyncio.to_thread usage
- Live codebase: `.mcp.json` — Splunk MCP server config (mcp-remote, SSE transport, bearer token)
- Live codebase: `.claude/agents/dashboard-builder.md` — YAML frontmatter with tool list (Bash, Write, Read, Glob, Grep)

---
*Pitfalls research for: v2.0 Agent SDK Migration — CLI subprocess to claude-agent-sdk Python library*
*Researched: 2026-04-14*
