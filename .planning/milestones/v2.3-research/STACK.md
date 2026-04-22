# Stack Research

**Domain:** v2.3 — Animated construction preview, dashboard sync to Splunk SH, Agent SDK progress hooks, apps→projects rename
**Researched:** 2026-04-14
**Confidence:** HIGH — verified against installed claude-agent-sdk 0.1.59, live codebase, and Splunk 9.4 REST docs

---

## Summary

No new npm packages are required. Every capability needed for v2.3 is already available in the installed versions of Framer Motion 12, Tailwind CSS v4 + tw-animate-css, and the claude-agent-sdk 0.1.59. The only new Python surface is hooking into `HookEvent` callbacks already supported by the SDK.

---

## Recommended Stack

### Core Technologies

All already installed — no new dependencies.

| Technology | Version | Purpose | Why This Version |
|------------|---------|---------|-----------------|
| `framer-motion` | 12.38.0 (installed) | Staggered panel reveal, skeleton shimmer, blur-in animation | `stagger()` function + `staggerChildren` in variants covers all animation needs; `AnimatePresence` handles mount/unmount sequences |
| `tailwindcss` + `tw-animate-css` | 4.2.2 / 1.4.0 (installed) | `animate-pulse` for skeleton shimmer base, custom `@keyframes` for sweep shimmer | Tailwind's `animate-pulse` + a custom `@keyframes shimmer` sweep (already pattern-proven in `index.css`) |
| `claude-agent-sdk` | 0.1.59 (installed, Python 3.11) | `HookEvent` callbacks — `PreToolUse`, `PostToolUse`, `SubagentStart`, `SubagentStop` for structured progress events | All hook types confirmed present in `types.py`; `HookCallback` signature is `(HookInput, str | None, HookContext) -> Awaitable[HookJSONOutput]` |
| `httpx` | 0.25+ (installed in gateway) | PUT/POST to Splunk REST `data/ui/views` for dashboard sync | Async client already used for all other Splunk REST calls in `router.py` |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `tw-animate-css` | 1.4.0 (installed) | Ready-made `animate-pulse` and `animate-spin` utility classes | Use `animate-pulse` as the base for skeleton shimmer blocks |
| Tailwind CSS `@keyframes` (custom) | n/a | Linear gradient sweep shimmer overlay (the "moving shine" effect) | Add to `index.css` alongside existing `@keyframes node-pulse` and `health-pulse` |

### Development Tools

No changes to dev tooling.

---

## Pattern Specifications

### 1. Animated Dashboard Construction Preview

**Goal:** During a build run, show a blurred mock-dashboard skeleton in the PipelineDAG section. Panels "appear one by one" as agents complete, progressively filling in from a blurred placeholder state.

**Pattern: Framer Motion `staggerChildren` + `variants`**

The parent container uses `staggerChildren` in its transition; each child panel uses `initial/animate/exit` variants. The entire structure is built out of the existing `MiniDashPreview` component or a dedicated `SkeletonPanel` component.

```tsx
// Parent: orchestrates stagger
const containerVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.12,
      delayChildren: 0.05,
    },
  },
}

// Each panel: slides up + fades in
const panelVariants = {
  hidden: { opacity: 0, y: 16, filter: 'blur(8px)' },
  visible: {
    opacity: 1,
    y: 0,
    filter: 'blur(0px)',
    transition: { duration: 0.35, ease: 'easeOut' },
  },
}

// Usage
<motion.div variants={containerVariants} initial="hidden" animate="visible">
  {panels.map((panel) => (
    <motion.div key={panel.id} variants={panelVariants}>
      {panel.isReady ? <PanelContent /> : <SkeletonPanel />}
    </motion.div>
  ))}
</motion.div>
```

**Note on `filter: blur()` in Framer Motion:** Framer Motion animates `filter` as a CSS string. In React inline styles, pass it as `{ filter: 'blur(8px)' }`. Framer handles the interpolation. This is confirmed working in Framer Motion 12.x (the `filter` property animates via direct CSS string interpolation, not via a special API).

**Pattern: Skeleton shimmer (no new library)**

Use Tailwind `animate-pulse` as the structural pulse, plus a custom `@keyframes shimmer` sweep for the "moving shine" visual. Both go in `index.css` alongside existing keyframes:

```css
/* In index.css — add alongside existing @keyframes */
@keyframes shimmer-sweep {
  0%   { transform: translateX(-100%); }
  100% { transform: translateX(100%); }
}

.skeleton-shimmer {
  position: relative;
  overflow: hidden;
  background: oklch(0.20 0.015 220);  /* --muted */
}

.skeleton-shimmer::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(
    90deg,
    transparent 0%,
    oklch(1 0 0 / 6%) 50%,
    transparent 100%
  );
  animation: shimmer-sweep 1.6s ease-in-out infinite;
}
```

Apply as `className="skeleton-shimmer rounded"` on placeholder divs inside the construction preview. No new npm package needed — `react-loading-skeleton` would add ~10KB for functionality already achievable with 15 lines of CSS.

**SkeletonPanel component structure:**

```tsx
// SkeletonPanel.tsx — mirrors MiniDashPreview structure but with shimmer blocks
function SkeletonPanel() {
  return (
    <div className="rounded-lg p-3" style={{ background: 'var(--color-card)' }}>
      {/* KPI row */}
      <div className="flex gap-2 mb-2">
        <div className="skeleton-shimmer rounded h-10 flex-1" />
        <div className="skeleton-shimmer rounded h-10 flex-1" />
      </div>
      {/* Chart placeholder */}
      <div className="skeleton-shimmer rounded h-16 mb-2" />
      {/* Table placeholder */}
      <div className="skeleton-shimmer rounded h-8" />
    </div>
  )
}
```

The blurred dashboard mockup that "fills in" is implemented by conditionally rendering `<SkeletonPanel>` vs `<MiniDashPreview theme={...}>` per-panel, then using `AnimatePresence` with a cross-fade:

```tsx
<AnimatePresence mode="wait">
  {agentComplete ? (
    <motion.div
      key="real"
      initial={{ opacity: 0, filter: 'blur(4px)' }}
      animate={{ opacity: 1, filter: 'blur(0px)' }}
      transition={{ duration: 0.4 }}
    >
      <MiniDashPreview theme={theme} />
    </motion.div>
  ) : (
    <motion.div key="skeleton" exit={{ opacity: 0 }}>
      <SkeletonPanel />
    </motion.div>
  )}
</AnimatePresence>
```

---

### 2. Dashboard Sync from Gateway to Splunk Search Head

**Splunk REST API — confirmed against official docs (Splunk Enterprise 9.4, updated 2025-07-03)**

| Operation | Method | URL | Body |
|-----------|--------|-----|------|
| Create new view | POST | `https://{host}:{port}/servicesNS/nobody/{app}/data/ui/views` | `name={viewName}&eai:data={xmlString}` |
| Update existing view | POST | `https://{host}:{port}/servicesNS/nobody/{app}/data/ui/views/{viewName}` | `eai:data={xmlString}` (no name param) |
| Read existing view | GET | `https://{host}:{port}/servicesNS/nobody/{app}/data/ui/views/{viewName}` | — |
| Check view exists | GET | same as Read, check status 200 vs 404 | — |

**Idempotent upsert pattern (already used in `/ui/deploy`):**

The gateway's existing `deploy_dashboard` endpoint does a POST to the `/data/ui/views` collection endpoint with `name` + `eai:data`. This creates if not exists, but **returns 409 if the view already exists under that name**. For sync-on-load (not explicit deploy), the correct pattern is:

```python
# Upsert: try update first, create on 404
async def sync_dashboard_to_splunk(
    app: str,
    view_name: str,
    xml_content: str,
    settings: Settings,
) -> str:
    """Upsert a dashboard view. PUT to existing, POST to create."""
    base = f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
    auth = (settings.splunk.username, settings.splunk.password)

    async with httpx.AsyncClient(verify=False) as client:
        # Attempt update first (POST to named resource)
        update_url = f"{base}/servicesNS/nobody/{app}/data/ui/views/{view_name}"
        resp = await client.post(
            update_url,
            auth=auth,
            data={"eai:data": xml_content},
            timeout=30.0,
        )
        if resp.status_code in (200, 201):
            return "updated"

        # 404 means it doesn't exist yet — create it
        if resp.status_code == 404:
            create_url = f"{base}/servicesNS/nobody/{app}/data/ui/views"
            resp = await client.post(
                create_url,
                auth=auth,
                data={"name": view_name, "eai:data": xml_content},
                timeout=30.0,
            )
            if resp.status_code in (200, 201):
                return "created"

        raise HTTPException(
            status_code=500,
            detail=f"Splunk sync failed: {resp.status_code} {resp.text[:300]}",
        )
```

**Dashboard list fetch (for sync-on-load):**

To sync dashboard files from the gateway filesystem to Splunk on UI page load, the gateway needs a new `GET /ui/dashboards/sync` endpoint (or extend the existing `/ui/context`). The flow:
1. Scan `apps/*/dashboards/*.xml` on gateway filesystem
2. For each XML, call upsert above
3. Return list of synced view names

This is entirely server-side and uses no new libraries.

**Auth note:** The existing `httpx.AsyncClient(verify=False)` pattern for `localhost` is already established. For remote SH targets, `verify=True` with a certificate path is needed — add `SPLUNK_VERIFY_SSL` env var (defaults False for backwards compat).

---

### 3. Agent SDK Progress Hooks

**Available hooks in claude-agent-sdk 0.1.59 (confirmed from `types.py`):**

| Hook Event | When It Fires | Key Input Fields | Use For |
|------------|--------------|------------------|---------|
| `PreToolUse` | Before any tool call | `tool_name`, `tool_input`, `tool_use_id`, `agent_id` | Emit `tool_start` SSE event with human-readable message |
| `PostToolUse` | After tool completes | `tool_name`, `tool_input`, `tool_response`, `tool_use_id` | Emit `tool_end` SSE event with duration |
| `SubagentStart` | Sub-agent spawned | `agent_id`, `agent_type` | Advance pipeline DAG to the agent's step |
| `SubagentStop` | Sub-agent finished | `agent_id`, `agent_type`, `agent_transcript_path` | Mark pipeline step complete |
| `Notification` | Claude sends a user-facing notification | `message`, `title`, `notification_type` | Show in chat bubble (high-signal human message) |

**Hook registration in `ClaudeAgentOptions`:**

```python
from claude_agent_sdk import (
    ClaudeAgentOptions, HookMatcher,
    PreToolUseHookInput, PostToolUseHookInput,
    SubagentStartHookInput, SubagentStopHookInput,
    NotificationHookInput, HookJSONOutput,
)

def _make_hooks(session: SessionInfo) -> dict:
    async def on_pre_tool(
        input: PreToolUseHookInput, tool_use_id: str | None, ctx
    ) -> HookJSONOutput:
        msg = _format_tool_message(input["tool_name"], input["tool_input"])
        await _enqueue_event(session, "tool_start", {
            "tool": input["tool_name"],
            "tool_use_id": input.get("tool_use_id"),
            "message": msg,
            "step": session.current_step,
            "agent_id": input.get("agent_id"),
        })
        return {}   # empty = allow, continue

    async def on_post_tool(
        input: PostToolUseHookInput, tool_use_id: str | None, ctx
    ) -> HookJSONOutput:
        await _enqueue_event(session, "tool_end", {
            "tool": input["tool_name"],
            "tool_use_id": input.get("tool_use_id"),
            "step": session.current_step,
            "agent_id": input.get("agent_id"),
        })
        return {}

    async def on_subagent_start(
        input: SubagentStartHookInput, tool_use_id: str | None, ctx
    ) -> HookJSONOutput:
        agent_type = input.get("agent_type", "")
        step = SUBAGENT_TO_STEP.get(agent_type)
        if step:
            session.current_step = step
        await _enqueue_event(session, "agent_start", {
            "agent_type": agent_type,
            "agent_id": input.get("agent_id"),
            "step": session.current_step,
        })
        return {}

    async def on_subagent_stop(
        input: SubagentStopHookInput, tool_use_id: str | None, ctx
    ) -> HookJSONOutput:
        agent_type = input.get("agent_type", "")
        step = SUBAGENT_TO_STEP.get(agent_type)
        await _enqueue_event(session, "agent_complete", {
            "agent_type": agent_type,
            "agent_id": input.get("agent_id"),
            "step": step,
        })
        return {}

    return {
        "PreToolUse":    [HookMatcher(matcher=None, hooks=[on_pre_tool])],
        "PostToolUse":   [HookMatcher(matcher=None, hooks=[on_post_tool])],
        "SubagentStart": [HookMatcher(matcher=None, hooks=[on_subagent_start])],
        "SubagentStop":  [HookMatcher(matcher=None, hooks=[on_subagent_stop])],
    }
```

Register via `ClaudeAgentOptions(hooks=_make_hooks(session), ...)`.

**Important implementation note:** The existing `_route_sdk_message` in `session.py` already uses `AssistantMessage` + `ToolUseBlock` for tool detection. The hook-based approach fires **before and after** tool execution, not from message parsing. This means `PreToolUse`/`PostToolUse` fire even for sub-agent tool calls (the `agent_id` field identifies which sub-agent). The two approaches (message parsing + hooks) can coexist — hooks add `tool_start`/`tool_end` events while message parsing continues to emit `progress` and `tool_use` events.

**HookJSONOutput:** Return `{}` (empty dict) to allow tool execution and continue. Return `{"continue_": False, "stopReason": "..."}` to block. The SDK automatically converts `continue_` to `continue` when sending to the CLI.

**Subagent attribution:** The `agent_id` field in hook inputs is the only reliable way to attribute tool calls to a specific sub-agent when multiple sub-agents run in parallel. Track `agent_id → step_name` in a `session.agent_id_map: dict[str, str]` to route tool events correctly.

---

### 4. Renaming `apps` to `projects` Across the Codebase

**Scope of the rename (from codebase analysis):**

| Surface | What changes | Approach |
|---------|-------------|----------|
| Zustand store (`workflowStore.ts`) | `appList` → `projectList`, `selectedApp` → `selectedProject`, `setAppList` → `setProjectList`, `setSelectedApp` → `setSelectedProject` | TypeScript rename refactor in editor or manual sed |
| Form components (10+ files) | `appList`, `selectedApp`, `--app` arg flag references | sed on `src/components/dashboard/forms/` |
| Gateway `router.py` | `"apps/"` path prefix in `/ui/context`, `BuildRecord.project` field, validation in `/ui/deploy` | Python sed pass |
| Gateway `/ui/context` response | `"apps"` key → `"projects"` key | One-line change |
| `BuildRecord` model | `project: str` field (already correct name in existing code) | No change |
| File path convention (`apps/*/dashboards/`) | Filesystem directory `apps/` → `projects/` | `git mv apps projects` |
| CLAUDE.md references | Documentation strings | Manual update |
| Splunk KV Store field names | `project` field in `ninja_dashboard_builds` already named correctly | No change |

**Safe rename strategy:**

Do NOT use `sed -i "s/apps/projects/g"` globally — this will corrupt `apps_source/`, `apps_pkg/`, Python package names (`src/ui/`, Splunk `apps` endpoints URLs), and the Splunk REST `data/ui/views` URL path. The word `apps` appears in Splunk endpoint URLs that must not change.

Correct approach — surgical ripgrep + targeted sed:

```bash
# Step 1: Rename filesystem directory (git-tracked)
git mv /opt/projects/splunk-ninja/apps /opt/projects/splunk-ninja/projects

# Step 2: Update Python gateway path references
# Only change string literals that reference the apps/ directory
sed -i "s|\"apps/\"|\"projects/\"|g" \
  /opt/projects/splunk-ninja/agent-gateway/src/ui/router.py
sed -i "s|json_path.startswith(\"apps/\")|json_path.startswith(\"projects/\")|g" \
  /opt/projects/splunk-ninja/agent-gateway/src/ui/router.py

# Step 3: Update Zustand store field names
# Only rename the state fields, not string literals that reference directory paths
sed -i "s/appList/projectList/g; s/setAppList/setProjectList/g; \
        s/selectedApp/selectedProject/g; s/setSelectedApp/setSelectedProject/g" \
  /opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts

# Step 4: Update gateway /ui/context response key
sed -i 's/{"apps": apps/{"projects": projects/g' \
  /opt/projects/splunk-ninja/agent-gateway/src/ui/router.py

# Step 5: Update UI form components (--app flag in arg strings → --project)
# Targeted: only change user-facing argument labels, not Splunk app names
```

**Safest approach for the UI rename is TypeScript-aware tooling (IDE rename refactor) for store field names, not sed.** The `--app` argument flag passed to CLI commands should also change to `--project` in the CLI command string, but this must be coordinated with the command markdown files in `.claude/commands/`.

**What NOT to change:**
- `Splunk_Ninja` app name — this is a Splunk app directory, not the "apps" concept
- `apps_source/` and `apps_pkg/` directories — these are source/build directories for Splunk apps, different concept
- Splunk REST URL paths containing `/apps/` — these are Splunk API paths that must not change
- `SPLUNK_APP` env var in `deploy-dashboard.sh` — refers to the Splunk app target, different concept
- `app` field in Splunk KV Store records used as the Splunk app name (e.g., `"Splunk_Ninja"`)

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `react-loading-skeleton` npm package | 10KB for functionality achievable with 15 lines of CSS + existing Tailwind utilities | Custom `skeleton-shimmer` CSS class in `index.css` |
| `react-content-loader` (SVG skeleton) | SVG approach breaks glassmorphism design; mismatches existing component structure | CSS-based skeleton matching `MiniDashPreview` layout |
| Three.js / WebGL for preview animation | Massive dependency (~500KB) for a panel stagger effect | Framer Motion variants with `filter: blur()` |
| Global `sed -i "s/apps/projects/g"` | Corrupts Splunk endpoint URLs, `apps_source/`, Python package paths | Surgical targeted sed + TypeScript IDE rename for store fields |
| Splunk REST `PUT` to create views | Splunk's `data/ui/views` does not accept PUT for creation | POST to collection for create, POST to named resource for update |

---

## Version Compatibility

| Package | Installed | Notes |
|---------|-----------|-------|
| `framer-motion` | 12.38.0 | `filter: blur()` animation confirmed; import from `'framer-motion'` not `'framer-motion/react'` (confirmed in project key decisions) |
| `claude-agent-sdk` | 0.1.59 (Python 3.11) | All hook types (`PreToolUse`, `PostToolUse`, `SubagentStart`, `SubagentStop`, `Notification`) confirmed present in `types.py`; `HookCallback` signature confirmed |
| `httpx` | 0.25+ | `AsyncClient` with `data={}` for form-encoded Splunk REST calls; `verify=False` for localhost |
| `tailwindcss` | 4.2.2 | Custom `@keyframes` in `index.css` pattern already established (`node-pulse`, `spin-ring`) |
| `tw-animate-css` | 1.4.0 | `animate-pulse` available as utility class; use as structural base under custom shimmer |

---

## Sources

- Splunk Enterprise 9.4 REST API docs (updated 2025-07-03): https://help.splunk.com/en/splunk-enterprise/create-dashboards-and-reports/dashboard-studio/9.4/manage-dashboards/create-a-dashboard-using-rest-api-endpoints
- Motion (Framer Motion) stagger docs: https://motion.dev/motion/stagger/
- claude-agent-sdk 0.1.59 `types.py` — direct inspection of installed package at `/home/ec2-user/.local/lib/python3.11/site-packages/claude_agent_sdk/types.py`
- claude-agent-sdk 0.1.59 `client.py` — direct inspection confirming `hooks` parameter and `HookEvent` union type
- Existing `session.py` — confirmed `_format_tool_message`, `SUBAGENT_TO_STEP`, `_route_sdk_message` patterns for integration reference
- Existing `router.py` — confirmed `httpx.AsyncClient` Splunk REST pattern + `BuildRecord` model fields

---
*Stack research for: Splunk Ninja UI v2.3 — animated preview, dashboard sync, Agent SDK hooks, apps→projects rename*
*Researched: 2026-04-14*
