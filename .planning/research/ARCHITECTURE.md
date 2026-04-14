# Architecture Research

**Domain:** React UI embedded in Splunk — Smart Forms & Live Pipeline integration
**Researched:** 2026-04-13
**Confidence:** HIGH (all from direct code inspection, no external sources needed)

## Standard Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                           Browser (Splunk Web)                       │
├───────────────────────┬─────────────────────────────────────────────┤
│   DashboardsView      │          ThemesView                          │
│   3-state machine     │          3-state machine                     │
│   grid/form/running   │          browse/form/running                 │
│                       │                                              │
│  ┌────────────────┐   │   ┌──────────────┐  ┌──────────────────┐   │
│  │ CommandGrid    │   │   │ThemeScroll   │  │ ThemeMetaPanel   │   │
│  │ CommandCard    │   │   │Strip         │  │ (metadata +      │   │
│  │ CommandForm    │   │   │(carousel)    │  │  generation)     │   │
│  └────────────────┘   │   └──────────────┘  └──────────────────┘   │
│                       │                                              │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │           Running State (shared by both views)               │   │
│  │  PipelineDAG → PipelineNode[6] → ChatBubble                  │   │
│  │  QuestionForm (Q&A overlay)                                  │   │
│  │  LogPanel → LogTerminal                                      │   │
│  │  AbortButton / OutputCard                                    │   │
│  └──────────────────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────────────────┤
│              workflowStore (Zustand)                                  │
│  commands / steps[6] / phase / sessionId / logLines /                │
│  currentQuestion / themeList / appList / indexList                   │
├─────────────────────────────────────────────────────────────────────┤
│              gatewayStore (Zustand)                                   │
│  gatewayUrl / authToken / status                                      │
└─────────────────────────────────────────────────────────────────────┘
                              │  SSE / REST
┌─────────────────────────────────────────────────────────────────────┐
│                     FastAPI Gateway (port 8443)                       │
│   /ui/commands  /ui/agents  /ui/themes  /ui/context                  │
│   /ui/run  /ui/stream/{id}  /ui/answer/{id}  /ui/cancel/{id}         │
│                                                                       │
│   WorkflowSessionManager ── SessionInfo ── asyncio.Queue            │
│   _run_agent_task → claude CLI subprocess → stream-json             │
│   _route_stream_json_line → SSE events (progress/tool_use/          │
│                              question/complete/error)                │
└─────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Responsibility | Communicates With |
|-----------|----------------|-------------------|
| `DashboardsView` | 3-state machine (grid/form/running), SSE handler, run/abort/answer orchestration | workflowStore, gatewayStore, useSSEStream |
| `ThemesView` | Same state machine as DashboardsView but browse starts with carousel; synthetic THEME_COMMANDS | workflowStore, gatewayStore, useSSEStream |
| `CommandGrid` | Renders array of CommandCard tiles; calls onSelect | DashboardsView / ThemesView |
| `CommandForm` | Generic free-text args + conditional dropdowns (app/theme/index); calls onRun | DashboardsView / ThemesView |
| `PipelineDAG` | Renders 6 steps from workflowStore.steps; maps step.name to Lucide icon | workflowStore (steps), PipelineNode, ChatBubble |
| `PipelineNode` | SVG ring + icon + animated status per StepState | PipelineDAG |
| `ChatBubble` | Message bubble below running node | PipelineNode (children slot) |
| `LogPanel/LogTerminal` | Collapsible log of timestamped lines | workflowStore (logLines) |
| `ThemeScrollStrip` | Horizontal snap carousel; prev/next/dots | ThemesView |
| `ThemeMetaPanel` | Animated panel showing theme metadata + swatches | ThemesView |
| `workflowStore` | Single Zustand store: commands, steps, session, logs, themeList, appList, indexList | All components |
| `useSSEStream` | Native EventSource hook; reconnect with Last-Event-ID | DashboardsView / ThemesView |
| `WorkflowSessionManager` | One-session-at-a-time lifecycle, spawns claude CLI subprocess | Gateway main.py |
| `_route_stream_json_line` | Routes stream-json lines from claude CLI to SSE event types | session.py |
| `PIPELINE_STEPS` | Canonical step names list on gateway: `["Builder","Optimizer","Viz Tuner","Theme Builder","Validator","Deploy"]` | _route_stream_json_line (step detection) |

---

## Question 1: How do command-specific smart forms integrate with CommandForm?

### Current State

`CommandForm` is a single generic component with three conditional dropdowns (app, theme, index) plus a free-text arguments input. All commands share the same form. The generic argument input placeholder says "Describe what you want to build..." and every command uses it identically.

The component receives `command: CommandMeta` (name, namespace, slug, description) and calls `onRun(commandName, args)` with a single assembled args string. `buildFinalArgs()` concatenates free-text + `--app X --theme Y --index Z` flags.

### Integration Pattern: Command-Specific Form Composition

The cleanest integration avoids modifying `CommandForm` directly. Instead, `DashboardsView` renders a command-specific form component when a command is selected, with `CommandForm` as the fallback for unknown commands.

**Dispatch table pattern (recommended):**

```typescript
// components/dashboard/forms/index.ts
import { CreateForm } from './CreateForm'
import { UpdateForm } from './UpdateForm'
import { DeployForm } from './DeployForm'
import { OptimizeForm } from './OptimizeForm'
import { ValidateForm } from './ValidateForm'
import { FixForm } from './FixForm'
import { ReviewForm } from './ReviewForm'
import { PullForm } from './PullForm'
import { CommandForm } from '../CommandForm'
import type { CommandMeta } from '@/stores/workflowStore'

type FormComponent = React.ComponentType<{
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}>

export const COMMAND_FORMS: Record<string, FormComponent> = {
  'dash:studio:create':   CreateForm,
  'dash:studio:update':   UpdateForm,
  'dash:studio:deploy':   DeployForm,
  'dash:studio:optimize': OptimizeForm,
  'dash:studio:validate': ValidateForm,
  'dash:studio:fix':      FixForm,
  'dash:studio:review':   ReviewForm,
  'dash:studio:pull':     PullForm,
}

export function getCommandForm(commandName: string): FormComponent {
  return COMMAND_FORMS[commandName] ?? CommandForm
}
```

**DashboardsView change (minimal):**

```typescript
// In DashboardsView.tsx — replace the CommandForm import with dispatch
{pageState === 'form' && selectedCommand && (() => {
  const Form = getCommandForm(selectedCommand.name)
  return (
    <motion.div key="form" variants={formVariants} ...>
      <Form command={selectedCommand} onBack={...} onRun={handleRun} />
    </motion.div>
  )
})()}
```

This is the only change to `DashboardsView`. The `onRun(commandName, args)` interface is preserved — each smart form assembles its own args string and calls `onRun`. The running state is unchanged.

### Contract Each Smart Form Must Follow

Every command-specific form component implements:

```typescript
interface SmartFormProps {
  command: CommandMeta     // slug, description from /ui/commands
  onBack: () => void       // back to grid
  onRun: (commandName: string, args: string) => void  // must produce valid CLI args string
}
```

The form assembles a CLI-compatible args string. Example for `CreateForm`:
- Free-text description field (required, drives disabled state)
- App dropdown (from `workflowStore.appList`)
- Theme dropdown (from `workflowStore.themeList`)
- Layout radio (grid / absolute)
- Name input (optional override)

Assembled: `"KPI dashboard for _internal --app Splunk_Ninja --theme ocean-breeze --layout grid"`

### Per-Command Form Design

Each command's form is derived from reading its `.md` file arguments spec:

| Command | Primary Input | Smart Controls |
|---------|--------------|----------------|
| `create` | Description (textarea, required) | App dropdown, Theme dropdown, Layout radio (grid/absolute), Name text field |
| `update` | File path selector from DashboardFilePicker | Theme dropdown (optional) |
| `deploy` | File path selector (required) | Name override, Theme override |
| `optimize` | File path selector (required) | In-place toggle (checkbox), Name override |
| `validate` | File path selector (required) | Live toggle (checkbox — runs against REST API) |
| `fix` | Problem description (textarea, required) | DashboardFilePicker (optional, auto-discovers recent) |
| `review` | File path selector (required) | Depth radio (quick/standard/deep), Deploy-first toggle |
| `pull` | Dashboard name input OR deployed URL | App dropdown |

**`DashboardFilePicker` sub-component** is shared across update/deploy/optimize/validate/fix/review:

```typescript
// components/dashboard/forms/DashboardFilePicker.tsx
// Reads workflowStore.dashboardList (new field — see gateway extension below)
// Renders: App dropdown → Dashboard dropdown within that app → shows selected path
interface DashboardFilePickerProps {
  value: string | null
  onChange: (path: string | null) => void
  required?: boolean
}
```

### ThemesView: theme:browse Has No Form

When `theme:browse` is selected from the Commands section of ThemesView, it must not navigate to a form. The `onSelect` handler for `theme:browse` scrolls the carousel into view instead:

```typescript
onSelect={(cmd) => {
  if (cmd.slug === 'browse') {
    carouselRef.current?.scrollIntoView({ behavior: 'smooth' })
    return
  }
  setSelectedCommand(cmd)
  setPageState('form')
}}
```

---

## Question 2: How should SSE step events map to pipeline DAG nodes?

### Root Cause of the Bug

The SSE event carries `step?: string`. In `_route_stream_json_line` (session.py line 213), the step is detected by scanning the agent's text output for substrings:

```python
for step in PIPELINE_STEPS:
    if step in text_content:
        session.current_step = step
        break
```

`PIPELINE_STEPS = ["Builder", "Optimizer", "Viz Tuner", "Theme Builder", "Validator", "Deploy"]`

The step stays on `session.current_step` until a new one is detected. All events for that step carry the same `step` value. The issue: if the agent never mentions "Builder" in its text during the Builder phase, `step` stays `null` and `updateStep` in the frontend does nothing — DAG nodes never light up.

### Fix: Two-Part Solution

**Part 1 — Gateway: detect step from sub-agent tool invocations**

When the orchestrator command (e.g., `dash:studio:create`) calls a sub-agent with `subagent_type`, the claude CLI emits this as a `tool_use` stream-json event. Map sub-agent names to PIPELINE_STEPS:

```python
# session.py addition:
SUBAGENT_TO_STEP: dict[str, str] = {
    "Dashboard Builder":   "Builder",
    "Dashboard Optimizer": "Optimizer",
    "Dashboard Viz Tuner": "Viz Tuner",
    "Theme Builder":       "Theme Builder",
    "Dashboard Validator": "Validator",
    "Dashboard Deploy":    "Deploy",
}

# In _route_stream_json_line, tool_use branch — before the AskUserQuestion check:
if tool_name in ("Agent", "AgentTool"):  # tool name claude uses for subagent dispatch
    subagent = tool_input.get("subagent_type", "")
    if subagent in SUBAGENT_TO_STEP:
        session.current_step = SUBAGENT_TO_STEP[subagent]
        # current_step is then included in the subsequent tool_use event payload
```

This fires when the orchestrator command invokes a sub-agent, which is far more reliable than scanning text for keywords.

**Part 2 — Frontend: step transition implies previous step complete**

When `event.step` changes to a new value, the previous running step has finished:

```typescript
// In DashboardsView.handleSSEEvent — enhanced progress case:
case 'progress': {
  const logLine = formatLogLine(event)
  if (logLine) appendLogLine(logLine)
  if (event.step) {
    // Transition: mark the previously running step complete when a new step appears
    const currentRunning = steps.find(s => s.status === 'running')
    if (currentRunning && currentRunning.name !== event.step) {
      updateStep(currentRunning.name, 'complete')
    }
    updateStep(event.step, 'running', undefined, parseBubbleMessage(event) ?? event.message)
  }
  break
}
```

This requires `steps` in the closure — add it to the destructured workflowStore values in both DashboardsView and ThemesView.

### SSE Event to DAG Node Mapping Table

| SSE event type | `event.step` value | DAG action |
|---------------|-------------------|------------|
| `progress` | `"Builder"` | Builder node → running; bubble shows message |
| `tool_use` | `"Builder"` | Builder node → running; bubble shows tool:input |
| `progress` | `"Optimizer"` | Builder → complete; Optimizer → running |
| `progress` | `"Theme Builder"` | Optimizer, Viz Tuner → complete; Theme Builder → running |
| `complete` | (last step name or null) | completeSession; final step → complete |
| `error` | (step name if known) | That step → error |
| `heartbeat` | (none) | No DAG change |
| `question` | (none) | No DAG change; QuestionForm overlaid |

---

## Question 3: How should Themes page restructure to move carousel into Browse?

### Current State

`ThemesView` browse state renders: header, ThemeScrollStrip, ThemeMetaPanel, then a Commands section with CommandGrid showing two synthetic commands: `theme:create` and `theme:browse`.

The Commands section at the bottom duplicates the carousel that is already visible above it. `theme:browse` clicking navigates to a CommandForm, which is wrong — browse should stay in the browse state.

### Target Structure

```
┌─── Browse / Create tabs ─────────────────────────────────────────────┐
│  [ Browse ]  [ Create ]                                               │
├──────────────────────────────────────────────────────────────────────┤
│  Browse tab (selected by default):                                    │
│  ┌─ ThemeScrollStrip (carousel) ───────────────────────────────────┐ │
│  │   ‹   [card] [CARD] [card] [card]   ›    • • ● • •             │ │
│  └─────────────────────────────────────────────────────────────────┘ │
│  ┌─ ThemeMetaPanel (selected theme metadata) ──────────────────────┐ │
│  │  Ocean Breeze          [Dark]                                    │ │
│  │  Coastal blues...      ████████ series colors                   │ │
│  └─────────────────────────────────────────────────────────────────┘ │
│  [ Apply Ocean Breeze to a Dashboard → ]  (runs dash:studio:theme)   │
│                                                                       │
│  Create tab:                                                          │
│  ┌─ ThemeCreateForm ────────────────────────────────────────────────┐ │
│  │  Palette or description:  [textarea]                             │ │
│  │  Style:  [neumorphic ▾]                                         │ │
│  │  Hex palette (optional):  [#264653, #2a9d8f ...]               │ │
│  │  [ Create Theme ]                                               │ │
│  └─────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────┘
```

### Implementation: browseTab Sub-State

The outer 3-state machine (`pageState: 'browse' | 'running'`) shrinks to 2 states for ThemesView — `form` state is removed entirely. The Create form lives inline within browse using a local `browseTab` variable:

```typescript
// ThemesView local state (revised)
const [pageState, setPageState] = useState<'browse' | 'running'>('browse')
const [browseTab, setBrowseTab] = useState<'browse' | 'create'>('browse')
const [selectedThemeIndex, setSelectedThemeIndex] = useState(0)
const [abortDialogOpen, setAbortDialogOpen] = useState(false)
// Removed: selectedCommand, agentDescription, THEME_COMMANDS
```

**THEME_COMMANDS and CommandGrid removed.** The synthetic `theme:create` / `theme:browse` commands are replaced by:
- A Browse/Create tab switcher (simple two-tab UI)
- An "Apply to Dashboard" button in the browse tab

**ThemeCreateForm component** — new component assembled from `theme/create.md` argument spec:

```typescript
// components/themes/ThemeCreateForm.tsx
interface ThemeCreateFormProps {
  onRun: (commandName: string, args: string) => void
}
// Fields:
// - description: textarea (required) — "Describe the mood, colors, or visual style"
// - style: Select — neumorphic / glassmorphism / flat / bold / minimal / aurora
// - hexPalette: Input (optional) — "e.g. #264653,#2a9d8f,#e9c46a"
// Assembled args: "create <description> --style <style> [--hex '<palette>']"
// Maps to handleRun('dash:studio:theme', assembledArgs)
```

**Apply button in browse tab:**

```typescript
// Calls handleRun('dash:studio:theme', `${selectedTheme.name}`)
// (no "create" prefix = Theme Builder agent applies selected theme to a dashboard)
// This triggers the agent to ask which dashboard to apply it to (AskUserQuestion)
```

**Removed items:**
- `selectedCommand` state variable
- `agentDescription` state variable + /ui/agents fetch
- `THEME_COMMANDS` constant
- `CommandGrid` in browse state
- `CommandForm` in form state
- `setPageState('form')` transition

---

## Recommended Project Structure (new files for v1.2)

```
ui-src/src/
├── components/
│   ├── dashboard/
│   │   ├── CommandCard.tsx          (unchanged)
│   │   ├── CommandForm.tsx          (unchanged — fallback for unknown commands)
│   │   ├── CommandGrid.tsx          (unchanged)
│   │   ├── LogPanel.tsx             (unchanged)
│   │   └── forms/                   (NEW directory)
│   │       ├── index.ts             (NEW — dispatch table + getCommandForm)
│   │       ├── DashboardFilePicker.tsx  (NEW — shared file selector)
│   │       ├── CreateForm.tsx       (NEW — dash:studio:create)
│   │       ├── UpdateForm.tsx       (NEW — dash:studio:update)
│   │       ├── DeployForm.tsx       (NEW — dash:studio:deploy)
│   │       ├── OptimizeForm.tsx     (NEW — dash:studio:optimize)
│   │       ├── ValidateForm.tsx     (NEW — dash:studio:validate)
│   │       ├── FixForm.tsx          (NEW — dash:studio:fix)
│   │       ├── ReviewForm.tsx       (NEW — dash:studio:review)
│   │       └── PullForm.tsx         (NEW — dash:studio:pull)
│   ├── themes/
│   │   ├── ThemeScrollStrip.tsx     (unchanged)
│   │   ├── ThemeMetaPanel.tsx       (unchanged)
│   │   ├── ThemeCreateForm.tsx      (NEW — prompt-driven theme creation)
│   │   ├── ThemeCard.tsx            (unchanged)
│   │   ├── CarouselInline.tsx       (stale comments cleaned)
│   │   ├── MiniDashPreview.tsx      (unchanged)
│   │   └── PaletteSwatch.tsx        (unchanged)
│   ├── pipeline/
│   │   ├── PipelineDAG.tsx          (unchanged — step-transition logic goes in view)
│   │   ├── PipelineNode.tsx         (unchanged)
│   │   ├── ChatBubble.tsx           (unchanged)
│   │   └── NodeConnector.tsx        (unchanged)
│   └── workflow/
│       ├── WorkflowRunner.tsx       (REMOVE — dead code since v1.1)
│       ├── InfoBubble.tsx           (REMOVE — dead code since v1.1)
│       └── AuditLog.tsx             (NEW — clean agent activity log)
├── hooks/
│   └── useElapsedTimer.ts           (REMOVE — only used by InfoBubble)
├── views/
│   ├── DashboardsView.tsx           (MODIFIED — dispatch to smart form via getCommandForm)
│   └── ThemesView.tsx               (MODIFIED — browseTab, ThemeCreateForm, remove THEME_COMMANDS)
└── stores/
    └── workflowStore.ts             (MODIFIED — add dashboardList: string[])

agent-gateway/src/ui/
├── session.py                       (MODIFIED — SUBAGENT_TO_STEP mapping)
└── router.py                        (MODIFIED — add dashboards to /ui/context)
```

---

## Architectural Patterns

### Pattern 1: Props-Compatible Smart Form Dispatch

**What:** A dispatch table (command name → component) replaces the generic form in the view. All form components share the same `SmartFormProps` interface.

**When to use:** When one slot renders structurally similar but content-distinct components. Avoids a giant `if/else` in the view.

**Trade-offs:** Requires all form components to implement the same interface. Adding a new command means registering in the dispatch table. The generic `CommandForm` handles unknown commands gracefully without changes to the view.

### Pattern 2: Assembled Args String (not structured payload)

**What:** Each smart form assembles a CLI-compatible string and passes it to `onRun(commandName, argsString)`. The gateway receives `arguments: str` and passes it directly to the claude CLI subprocess.

**When to use:** When the backend is a CLI subprocess that parses its own arguments from natural language. The UI does not need a machine-readable schema.

**Trade-offs:** Fragile if CLI argument names change (but command `.md` files are stable). No new endpoint needed. Never add a structured arguments schema endpoint to the gateway — the markdown files are the schema, and the smart form components encode it.

### Pattern 3: Sub-State Tab Inside Page State Machine

**What:** ThemesView's browse state has an internal `browseTab` variable controlling Browse vs Create view without a state machine transition.

**When to use:** When a page state has multiple visual configurations that don't change the fundamental lifecycle (no new async operations, same transitions).

**Trade-offs:** Slightly more local state. Avoids over-engineering the state machine. Clear separation: `browseTab` is purely cosmetic, `pageState` drives behavior.

### Pattern 4: Tool-Use Step Detection (not text scanning)

**What:** Gateway detects pipeline step transitions from `tool_use` events where the orchestrator invokes a sub-agent (observable as a structured tool call), rather than scanning freeform text.

**When to use:** When the system has structured events that are more reliable than unstructured text parsing.

**Trade-offs:** Requires knowing the exact tool name the claude CLI emits for sub-agent dispatch. Text scanning remains a fallback for cases where the tool name cannot be observed. Both mechanisms can coexist — tool-use detection takes priority.

---

## Data Flow

### Smart Form to Run Workflow

```
User fills smart form
    ↓
SmartForm.buildFinalArgs() → argsString
    ↓
onRun(commandName, argsString)
    ↓ (DashboardsView.handleRun)
POST /ui/run { command, arguments, splunk_user }
    ↓
WorkflowSessionManager.create_session(command, arguments)
    ↓
asyncio.create_task(_run_agent_task)
    ↓
claude CLI subprocess: -p "/$command $arguments" --output-format stream-json
    ↓
SSE stream → useSSEStream → handleSSEEvent → workflowStore
    ↓
PipelineDAG reads workflowStore.steps (status per node)
```

### SSE Step Detection Flow (fixed)

```
claude CLI stdout: stream-json line
    ↓
_route_stream_json_line(data, session)
    ↓
If tool_use event + tool_name is sub-agent dispatch tool:
    Look up subagent_type in SUBAGENT_TO_STEP
    session.current_step = matched step name
    ↓
OR fallback: scan text content for PIPELINE_STEPS keyword
    ↓
All subsequent events carry step=current_step until next transition
    ↓
SSE event: { type: "progress", step: "Builder", message: "..." }
    ↓ (frontend handleSSEEvent — enhanced)
If event.step != currently running step:
    updateStep(previousRunningStep, 'complete')
updateStep(event.step, 'running', ..., bubbleMessage)
    ↓
PipelineDAG: Builder node turns amber/spinning
             Previous node turns green/complete
```

### Themes Page Tab Switch

```
User clicks "Create" tab
    ↓
setBrowseTab('create')  [no pageState change]
    ↓
ThemesView renders ThemeCreateForm inline
    ↓
User fills form → handleRun('dash:studio:theme', 'create midnight blues --style glassmorphism')
    ↓
setPageState('running')
    ↓
SSE stream → PipelineDAG shows Theme Builder step active
```

---

## Integration Points

### New vs Modified (explicit)

| File | New / Modified / Removed | Change |
|------|--------------------------|--------|
| `components/dashboard/forms/index.ts` | NEW | Dispatch table + getCommandForm |
| `components/dashboard/forms/DashboardFilePicker.tsx` | NEW | Shared file selector sub-component |
| `components/dashboard/forms/CreateForm.tsx` | NEW | Smart form: description textarea, app/theme dropdowns, layout radio |
| `components/dashboard/forms/DeployForm.tsx` | NEW | Smart form: DashboardFilePicker, name/theme overrides |
| `components/dashboard/forms/OptimizeForm.tsx` | NEW | Smart form: DashboardFilePicker, in-place toggle |
| `components/dashboard/forms/ValidateForm.tsx` | NEW | Smart form: DashboardFilePicker, live toggle |
| `components/dashboard/forms/UpdateForm.tsx` | NEW | Smart form: DashboardFilePicker + theme dropdown |
| `components/dashboard/forms/FixForm.tsx` | NEW | Smart form: problem textarea + optional DashboardFilePicker |
| `components/dashboard/forms/ReviewForm.tsx` | NEW | Smart form: DashboardFilePicker, depth radio, deploy toggle |
| `components/dashboard/forms/PullForm.tsx` | NEW | Smart form: name input + app dropdown |
| `components/themes/ThemeCreateForm.tsx` | NEW | Prompt-driven form: description, style select, hex palette |
| `views/DashboardsView.tsx` | MODIFIED | Replace CommandForm with getCommandForm dispatch; add `steps` to store destructure |
| `views/ThemesView.tsx` | MODIFIED | Remove THEME_COMMANDS/CommandGrid/agentDescription; add browseTab; render ThemeCreateForm |
| `agent-gateway/src/ui/session.py` | MODIFIED | Add SUBAGENT_TO_STEP; detect step from tool_use events |
| `agent-gateway/src/ui/router.py` | MODIFIED | Add `dashboards` list to /ui/context response |
| `stores/workflowStore.ts` | MODIFIED | Add `dashboardList: string[]` + `setDashboardList` action |
| `components/workflow/WorkflowRunner.tsx` | REMOVED | Dead code — absorbed into DashboardsView |
| `components/pipeline/InfoBubble.tsx` | REMOVED | Dead code — replaced by ChatBubble |
| `hooks/useElapsedTimer.ts` | REMOVED | Dead code — only used by InfoBubble |

### Gateway /ui/context Extension

`DashboardFilePicker` needs a list of discovered dashboard file paths. Extend the existing endpoint:

```python
# In get_context() in router.py:
dashboards: list[str] = []
for app_dir in sorted(apps_dir.iterdir()):
    dash_dir = app_dir / "dashboards"
    if dash_dir.is_dir():
        for json_file in sorted(dash_dir.glob("*.json")):
            dashboards.append(f"apps/{app_dir.name}/dashboards/{json_file.name}")

return {"apps": apps, "indexes": indexes, "dashboards": dashboards}
```

Frontend `DashboardsView` already fetches `/ui/context` on mount — add `dashboardList` handling alongside existing `appList`/`indexList` handling. No new fetch needed.

---

## Scaling Considerations

This is a single-user control plane embedded in a Splunk app. Scaling is not a concern. The single-session constraint (one active workflow at a time) is a deliberate design choice, not a limitation.

---

## Anti-Patterns

### Anti-Pattern 1: Adding structured arg schema to the gateway

**What people do:** Create a `/ui/commands/{name}/schema` endpoint that returns JSON Schema for each command's arguments, then build a generic form renderer that generates fields from the schema.

**Why it's wrong:** The commands are markdown files with natural language descriptions. The argument parsing happens inside the claude CLI subprocess. There is no machine-readable schema to generate from. Building a schema layer creates a third place (after `.md` files and smart form components) that must be kept in sync.

**Do this instead:** Build per-command form components that encode the argument structure as React components. The components are the schema. When a command's arguments change, the form component is updated.

### Anti-Pattern 2: Modifying workflowStore.steps to vary by command

**What people do:** Change `INITIAL_STEPS` to vary based on which command is selected (e.g., validate only shows Builder and Validator, not all 6).

**Why it's wrong:** `PIPELINE_STEPS` on the gateway must stay in sync with the frontend store. The steps array drives `_route_stream_json_line` step detection. Varying it per command adds complexity without much user value.

**Do this instead:** Keep all 6 steps always. Nodes that are not relevant to a given command remain in `'idle'` throughout — this is visually clear and requires no coordination.

### Anti-Pattern 3: Using pageState 'form' as a general route in ThemesView

**What people do:** Keep `pageState === 'form'` for ThemesView and render different content based on `selectedCommand.slug`.

**Why it's wrong:** ThemesView's Create form is qualitatively different from Dashboards forms — it does not need the back-to-grid animation, the generic CommandForm fallback, or a `selectedCommand` concept. Squeezing it through the same form state creates unnecessary indirection.

**Do this instead:** Use the `browseTab` pattern — Create is a tab within Browse, not a separate state. The state machine only transitions to `'running'` when a workflow starts.

### Anti-Pattern 4: Text scanning as the only step detection method

**What people do:** Rely solely on PIPELINE_STEPS text scanning to update step status.

**Why it's wrong:** The claude CLI's agent output is unstructured prose. The agent may mention "Theme Builder" before the actual invocation, causing premature step transitions. Or it may never mention "Builder" explicitly, leaving the node stuck in idle.

**Do this instead:** Detect step transitions primarily from structured `tool_use` events when the orchestrator invokes sub-agents. Text scanning is a fallback for agents that don't use structured tool calls. Both can coexist — tool-use detection has priority.

---

## Sources

All findings from direct code inspection — HIGH confidence, no external sources needed:

- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineNode.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts`
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py`
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/router.py`
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/introspect.py`
- `/opt/projects/splunk-ninja/.claude/commands/dash/studio/` (all 8 command markdown files)
- `/opt/projects/splunk-ninja/.planning/PROJECT.md`

---
*Architecture research for: Splunk Ninja UI v1.2 — Smart Forms & Live Pipeline*
*Researched: 2026-04-13*
