# Stack Research

**Domain:** React SPA embedded in Splunk — v1.2 Smart Forms, Live Pipeline Fix, Themes Restructure
**Researched:** 2026-04-13
**Confidence:** HIGH (based on direct codebase inspection of all relevant source files)

---

## What This Milestone Adds to the Stack

**Zero new runtime packages.** Every v1.2 capability is achievable with the installed packages. The additions are:

1. A gateway-side `args_schema` field parsed from command `.md` files (pure Python, no new pip packages)
2. A `SmartCommandForm` component and `ThemeCreateForm` component built from existing shadcn/ui primitives
3. Two new SSE event types (`step_start`, `step_complete`) to fix pipeline animation — gateway-only change
4. An `AuditLog` component built from existing Zustand store data and Badge/Separator components

---

## Existing Stack (Confirmed Installed)

### Frontend — `apps_source/Splunk_Ninja/ui-src/package.json`

| Package | Installed Version | Role in v1.2 |
|---------|------------------|--------------|
| react | ^19.2.5 | UI framework — unchanged |
| react-dom | ^19.2.5 | DOM rendering — unchanged |
| react-router-dom | ^6.30.3 | DashboardsView / ThemesView routing — unchanged |
| framer-motion | ^12.38.0 | Pipeline node enter/exit animations — unchanged; import from `'framer-motion'` not `'/react'` |
| zustand | ^5.0.12 | workflowStore (steps, logLines, phase) — extend with `auditEvents` slice |
| shadcn (component source) | ^4.2.0 | Command palette primitives — add `Tabs` if needed |
| @base-ui/react | ^1.3.0 | Accessible primitives backing shadcn — unchanged |
| tailwindcss | ^4.2.2 | Utility classes — unchanged; no `tailwind.config.js`, uses `@theme` block |
| lucide-react | ^1.8.0 | Icons in pipeline nodes and command cards — unchanged |
| class-variance-authority | ^0.7.1 | Variant composition — unchanged |
| tw-animate-css | ^1.4.0 | Keyframe animation utilities — unchanged |
| @fontsource-variable/geist | ^5.2.8 | Typography — unchanged |

### Shadcn/ui Components Already Copied Into `src/components/ui/`

Verified present (no `npx shadcn add` needed for these):

- `input.tsx`, `textarea.tsx`, `select.tsx`, `label.tsx`, `button.tsx`
- `checkbox.tsx`, `badge.tsx`, `separator.tsx`, `dialog.tsx`
- `scroll-area.tsx`, `tooltip.tsx`, `progress.tsx`, `card.tsx`, `alert.tsx`

### Gateway — `agent-gateway/`

| Package | Version | Role in v1.2 |
|---------|---------|--------------|
| fastapi | 0.100+ | `/ui/` router — extend `introspect.py::load_commands` to parse `args_schema` |
| pydantic | 2.0+ | Already validates `RunRequest` and gateway models — unchanged |
| httpx | 0.25+ | Already used for Splunk REST calls — unchanged |
| uvicorn | 0.23+ | ASGI server — unchanged |

---

## Feature 1: SSE-to-Pipeline Step Mapping Fix

### Root Cause (confirmed from `session.py`)

`_route_stream_json_line` detects the active pipeline step by scanning every assistant text chunk for PIPELINE_STEPS keywords. The `step` field in every `progress` SSE event is set to whatever substring last matched. The frontend's `updateStep(event.step, 'running', ...)` fires on every `progress` event, causing nodes to flicker or never advance because:

- The text "Builder" appears in many agent messages that are NOT the Builder stage starting
- `event.step` is `null` for `heartbeat` and `question` events, which the handler silently ignores — nodes stay lit from previous progress events even after the stage completes
- There is no `complete` signal per step — only a global session `complete` event

### Stack Changes Required

**Gateway (no new pip packages):**
Add `step_start` and `step_complete` SSE event types to `session.py`:

```python
# Track transition to new step (emit step_start only on change)
if new_step != session.current_step:
    if session.current_step:
        await _enqueue_event(session, "step_complete", {"step": session.current_step})
    session.current_step = new_step
    await _enqueue_event(session, "step_start", {"step": new_step})
```

Add `"step_start"` and `"step_complete"` to the SSE_EVENT_TYPES constant in `session.py` (it is a comment/doc constant, not a runtime list — the frontend list matters more).

**Frontend (no new packages):**
- Add `'step_start'` and `'step_complete'` to `SSE_EVENT_TYPES` in `useSSEStream.ts`
- In `DashboardsView.handleSSEEvent` and `ThemesView.handleSSEEvent` (both have identical handlers — extract to a shared hook):
  - `step_start` → `updateStep(event.step, 'running')`
  - `step_complete` → `updateStep(event.step, 'complete')`
- Remove `if (event.step) updateStep(event.step, 'running', ...)` from `progress` handler — nodes should only transition on explicit step events

`PipelineDAG`, `PipelineNode`, `NodeConnector` — no changes needed. They already read from `workflowStore.steps` correctly.

**Shared SSE handler hook (opportunistic refactor):** Both `DashboardsView` and `ThemesView` contain identical 50-line `handleSSEEvent` callbacks. Extract to `useWorkflowSSE(gatewayUrl, sessionId, authToken)` hook. This is a refactor, not a new dependency.

---

## Feature 2: Command-Specific Smart Forms

### What Currently Exists (confirmed from `CommandForm.tsx`)

`CommandForm` renders the same three dropdowns (App, Theme, Index) plus a free-text Arguments input for every command. It builds a CLI flags string via `buildFinalArgs()`. The `args_schema` concept does not exist in the gateway response.

### Stack Changes Required

**Gateway (no new pip packages):**
Extend `load_commands()` in `introspect.py` to parse argument schemas from each command `.md` file:

```python
_ARG_RE = re.compile(
    r"--([\w-]+)\s*\((optional|required)\)[:\s]+(.+?)(?=\n|$)",
    re.IGNORECASE,
)

def _parse_args_schema(content: str) -> list[dict]:
    args = []
    for match in _ARG_RE.finditer(content):
        flag, required, description = match.groups()
        args.append({
            "flag": f"--{flag}",
            "required": required.lower() == "required",
            "description": description.strip(),
            "type": _infer_field_type(flag),
        })
    return args

def _infer_field_type(flag: str) -> str:
    if flag in ("theme",): return "select_theme"
    if flag in ("layout",): return "select_layout"
    if flag in ("app",): return "select_app"
    if flag in ("index",): return "select_index"
    if flag in ("skip-planning", "live"): return "toggle"
    return "text"
```

Add `"args_schema": _parse_args_schema(content)` to each command dict returned by `load_commands`. Already served by `/ui/commands` endpoint — no new endpoint needed.

**Frontend (no new packages):**
Create `SmartCommandForm.tsx` alongside existing `CommandForm.tsx`. Reads `args_schema` from the command object (extend `CommandMeta` type in `workflowStore.ts` to include `args_schema?: ArgField[]`):

```typescript
interface ArgField {
  flag: string           // "--theme"
  required: boolean
  description: string
  type: 'text' | 'textarea' | 'select_theme' | 'select_app' | 'select_index' | 'select_layout' | 'toggle'
}
```

Render field types using only existing shadcn components:

| `type` | Component | Data Source |
|--------|-----------|-------------|
| `text` | `<Input className="font-mono">` | User input |
| `textarea` | `<Textarea>` | User input |
| `select_theme` | `<Select>` | `workflowStore.themeList` |
| `select_app` | `<Select>` | `workflowStore.appList` |
| `select_index` | `<Select>` | `workflowStore.indexList` |
| `select_layout` | `<Select>` | Hardcoded `["grid", "absolute"]` |
| `toggle` | `<Checkbox>` | Boolean state |

**Fallback:** When `args_schema` is empty or absent, render the existing freetext Arguments input. Backward compatible.

**Per-command form shapes (using above field types):**

| Command | Primary field | Supporting fields |
|---------|--------------|-------------------|
| `create` | `textarea` ("Describe your dashboard") | `select_app`, `select_theme`, `select_layout`, `text` (--name) |
| `update` | `textarea` ("What to change") | `text` (file path) |
| `theme` | Handled by dedicated `ThemeCreateForm` — see Feature 3 | — |
| `optimize` | `text` (file path) | — |
| `validate` | `text` (file path) | `toggle` (--live) |
| `deploy` | `text` (file path) | `select_app` |
| `pull` | `text` (dashboard name) | `select_app` |
| `fix` | `textarea` (issue description) | `text` (file path) |
| `review` | `text` (dashboard name) | `select_app` |

---

## Feature 3: Themes Page Restructure + Prompt-Driven Create Form

### What Currently Exists (confirmed from `ThemesView.tsx`)

- `THEME_COMMANDS` — two synthetic `CommandMeta` objects (`theme:create`, `theme:browse`) both routing to `dash:studio:theme`
- `CommandGrid` renders these at the bottom of the Browse page — `theme:browse` is redundant (scroll strip already IS browse)
- `CommandForm` is shown for both commands — same generic form, no theme-specific UX
- `agentDescription` from `/ui/agents` is fetched and shown as a paragraph below the form — weak TH-08 implementation

### Stack Changes Required

**Frontend (no new packages):**

Remove `theme:browse` from `THEME_COMMANDS`. Remove `CommandGrid` from the browse state. Replace with a direct "Create Theme" `<Button>` that transitions to the `form` state.

Create `ThemeCreateForm.tsx` (dedicated, replaces `CommandForm` on the Themes page):

```typescript
// Fields:
// 1. <Textarea> — "Describe the mood, colors, or inspiration"
// 2. <Input type="text"> — "Seed colors (hex, comma-separated)" — optional
// 3. Style toggle — two pill <Button> variants: "Dark" / "Light"
//    → sets "--style dark" or "--style light" in final args
// 4. Live <MiniDashPreview> — parses hex inputs, builds temporary ThemeData,
//    passes to existing MiniDashPreview component for instant visual feedback
// 5. Run button → handleRun('dash:studio:theme', `create ${builtArgs}`)
```

**Color preview pattern — zero new libraries.** `MiniDashPreview` already accepts a `ThemeData` object with `seriesColors` and `backgrounds`. Parse the comma-separated hex input client-side with a simple regex split and inject into a temporary `ThemeData`:

```typescript
const previewTheme: ThemeData = {
  name: 'preview',
  seriesColors: hexInputs.length > 0 ? hexInputs : themeList[0]?.seriesColors ?? [],
  status: { positive: hexInputs[0] ?? '#22c55e', negative: '#ef4444', ... },
  backgrounds: { primary: styleMode === 'dark' ? '#0a0a0a' : '#ffffff', ... },
  text: { primary: styleMode === 'dark' ? '#f4f4f5' : '#18181b', ... },
}
```

**If a Tabs component is needed** for Browse / Create split (two tabs in ThemesView):
```bash
cd apps_source/Splunk_Ninja/ui-src && npx shadcn@latest add tabs
```
This is the only possibly-missing shadcn component. A simpler alternative: two `<Button variant="ghost">` pills with a local `activeTab` state — no new dependency at all.

---

## Feature 4: Audit Log

### What Currently Exists (confirmed from `LogPanel.tsx`, `LogTerminal.tsx`, `workflowStore.ts`)

`logLines: string[]` in workflowStore stores raw `[HH:MM:SS] [AgentName] message text` strings. `LogTerminal` renders them in a scrollable terminal font div. There is no grouping by agent step, no visual distinction between tool calls and text output.

### Stack Changes Required

**Frontend (no new packages):**

Add to `workflowStore.ts`:

```typescript
export interface AuditEvent {
  stepName: string
  eventType: 'start' | 'action' | 'tool' | 'complete' | 'error'
  message: string
  ts: number
}

// In WorkflowState:
auditEvents: AuditEvent[]
appendAuditEvent: (e: AuditEvent) => void
```

Populate from the SSE handler:
- `step_start` → `appendAuditEvent({ stepName, eventType: 'start', ... })`
- `tool_use` → `appendAuditEvent({ stepName, eventType: 'tool', message: `${tool}: ${input}` })`
- `step_complete` → `appendAuditEvent({ stepName, eventType: 'complete', ... })`
- `error` → `appendAuditEvent({ stepName: 'system', eventType: 'error', ... })`

Create `AuditLog.tsx`:
- Groups `auditEvents` by `stepName`
- Renders each group with: `<Badge>` for step name + icon, `<Separator>`, then timestamped rows
- Uses `text-muted-foreground` for tool events, `text-foreground` for action messages, `text-destructive` for errors
- No new components — all from existing shadcn installs

`LogPanel` gets a toggle: "Audit" (default, shows `AuditLog`) | "Raw" (shows `LogTerminal`). Two `<Button variant="ghost" size="sm">` pills — no new component.

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `react-hook-form` | Overkill for 3–5 field forms; adds ~25KB | `useState` — already the pattern in `CommandForm`, `QuestionForm` |
| `zod` | Schema validation unneeded; all fields are optional or freetext | Disabled submit button until required fields filled |
| `@tanstack/react-query` | All REST calls are one-shot at mount, not cache-invalidated polling | `useEffect` + `fetch` — existing pattern in every view |
| `react-flow` | Pipeline DAG is static 6-node linear layout | Framer Motion on `PipelineNode` — already implemented |
| Three.js / WebGL | No 3D needed for v1.2 | CSS transforms already in `CarouselInline` |
| `immer` | Store mutations are simple spreads | Direct spread in zustand `set()` — existing pattern |
| `python-frontmatter` (pip) | YAML parsing in `introspect.py` already done with regex | Extend existing regex in `introspect.py` |
| New FastAPI router | args_schema is additive field on existing `/ui/commands` response | Extend `load_commands()` return dict |

---

## Version Compatibility Notes

| Concern | Detail |
|---------|--------|
| `framer-motion` import path | Import from `'framer-motion'`, NOT `'framer-motion/react'` — confirmed pitfall from v1.1 |
| Tailwind CSS v4 config | Uses `@theme inline { }` block in `index.css`, not `tailwind.config.js` — do not create a config file |
| shadcn v4 | Component source files are copied into `src/components/ui/` by `npx shadcn add` — they are NOT imported from a package at runtime |
| React 19 | Concurrent features available; `use()` hook available but not needed here |
| Zustand v5 | No `produce` from immer needed; all state mutations use object spread |
| TypeScript 5.9 | Strict mode implied by existing `tsconfig.json`; `args_schema?: ArgField[]` addition to `CommandMeta` must be optional |

---

## Sources

- Direct inspection: `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/package.json` — confirmed all installed versions (HIGH)
- Direct inspection: `src/components/ui/` directory listing — confirmed which shadcn components are present (HIGH)
- Direct inspection: `agent-gateway/src/ui/session.py` lines 46–220 — confirmed SSE step detection bug mechanism (HIGH)
- Direct inspection: `agent-gateway/src/ui/introspect.py` — confirmed `load_commands()` does not parse arg schemas (HIGH)
- Direct inspection: `src/components/dashboard/CommandForm.tsx` — confirmed generic form pattern (HIGH)
- Direct inspection: `src/views/ThemesView.tsx` — confirmed synthetic THEME_COMMANDS pattern and TH-08 gap (HIGH)
- Direct inspection: `.planning/PROJECT.md` — confirmed active milestone requirements (HIGH)

---
*Stack research for: Splunk Ninja UI v1.2 — Smart Forms & Live Pipeline*
*Researched: 2026-04-13*
