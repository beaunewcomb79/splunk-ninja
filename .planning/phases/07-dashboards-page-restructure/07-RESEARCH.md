# Phase 7: Dashboards Page Restructure - Research

**Researched:** 2026-04-13
**Domain:** React component refactor — state machine, Framer Motion AnimatePresence, CSS Grid, SSE message parsing, chat bubble positioning
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- CSS Grid with auto-fill, ~200px min per card — adapts to screen width naturally
- Buttons scale down & fade out simultaneously while form fades in + slides up from below — smooth Framer Motion AnimatePresence transition
- Parse command names at render time: split on `:` and take last segment to strip `dash:studio:` prefix
- Free-text argument input (per D-15 decision from PROJECT.md) with optional contextual dropdowns for app names, index names, and theme names when detectable from gateway context
- Chat bubbles float BELOW the active pipeline node icon, anchored with a CSS triangle pointer — Framer Motion entry animation (fade + slide down)
- Parse SSE JSON: extract `type`, `content`, `tool_name` fields; format as readable text with agent name header and monospace for code/paths
- 1 most recent bubble visible per node (stacks replace, not accumulate) — full message history goes to the log terminal below
- Agent questions rendered as glass-panel buttons with label + description — clicking sends the answer via the existing SSE answer mechanism (per DB-10)
- React state machine: `'grid' | 'form' | 'running'` — AnimatePresence wraps each state for exit/enter animations
- Formatted log terminal below the pipeline DAG in a collapsible panel — auto-scrolls, shows parsed messages with timestamps and agent names
- Remove Recent Runs pane entirely — no relocation; the Logs page and Activity Dashboard already cover run history
- Pipeline DAG centered on the page above the log, same position as v1.0 but with chat bubbles layered below node icons

### Claude's Discretion

- Exact grid card styling (icon size, label placement, description text)
- Log terminal message formatting details (timestamp format, color per message type)
- Form field sizing and layout within the command form view
- Animation timing curves and durations for fly-out transitions

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| DB-01 | Pipeline page renamed to "Dashboards" in sidebar nav and route | `Sidebar.tsx` NAV_ITEMS array + `App.tsx` route/redirect — 4 targeted edits |
| DB-02 | All dash:studio commands displayed as individual buttons without `dash:studio:` prefix | `CommandMeta.slug` is already the stripped name; `CommandGrid` renders cards using `cmd.slug` directly |
| DB-03 | Clicking a command button causes all buttons to fly out and get replaced with a form | Framer Motion `AnimatePresence` + `DashboardsView` state machine `'grid' → 'form'` |
| DB-04 | Back button at top-left returns from command form to the command grid | State machine transition `'form' → 'grid'` with Back button in `CommandForm` |
| DB-05 | Command forms have contextual inputs — dropdowns auto-filled based on available context | `/ui/themes` endpoint live; app names sourced from `apps/` dir scan via new `/ui/context` endpoint; indexes skipped if unavailable |
| DB-06 | Pipeline DAG icons light up and animate during workflow execution | Already implemented in `PipelineNode.tsx` — DAG just needs to be shown in `'running'` state only |
| DB-07 | Chat bubbles or tooltips pop up over agent icons as new messages arrive | `ChatBubble` replaces `InfoBubble` — positioned BELOW node (CSS `top: calc(100% + 8px)`) |
| DB-08 | UI parses SSE JSON and presents messages in clean readable format | SSE parser in `DashboardsView` / `WorkflowRunner` equivalent — strips `[tool]` prefix, formats `tool_use` as monospace |
| DB-09 | Agent icons show important messages while a detailed formatted log appears below | `ChatBubble` shows latest per node; `LogPanel` wraps `LogTerminal` with collapse toggle and `[HH:MM:SS] [AgentName]` prefix |
| DB-10 | Agent questions presented with clickable proposed answer buttons | `QuestionForm` upgraded: single-select options become glass-panel button cards with immediate submit on click |
| DB-11 | Recent Runs section removed from Dashboards page | Delete `RunHistory.tsx`, `RunHistoryItem.tsx`; remove from `WorkflowRunner.tsx` / new `DashboardsView` |
</phase_requirements>

---

## Summary

Phase 7 is a front-end refactor with zero new dependencies. All required libraries — Framer Motion 12.38, Lucide React 1.8, Zustand 5, shadcn/ui — are already installed and working. Phase 6 delivered the complete glass design system that Phase 7 builds on.

The work divides into three clean tracks: (1) navigation/routing rename, (2) new Dashboards page with state machine and new components, and (3) two surgical upgrades to existing components (`PipelineNode` bubble slot direction, `QuestionForm` button cards). The largest single task is building `DashboardsView` which orchestrates the state machine and replaces `WorkflowRunner` as the top-level coordinator.

One gap: the UI-SPEC specifies app names and indexes fetched from `/ui/context` or equivalent, but **this endpoint does not exist** on the gateway. Themes are available via `/ui/themes`. For app names, the gateway can scan the `apps/` directory at the project root — a single new endpoint is needed. For indexes, the instance metadata cache (`instance/indexes.md`) is gitignored and may not be present; index dropdown should be omitted when unavailable. The planner should include a minimal `/ui/context` endpoint addition, or treat app names as hardcoded/static with the single known app (`Splunk_Ninja`).

**Primary recommendation:** Build in 3 waves: Wave 0 adds the navigation rename + new file structure; Wave 1 builds all new Dashboards components and wires state machine; Wave 2 upgrades `PipelineNode`, `PipelineDAG`, and `QuestionForm`. The removal of `RunHistory`/`RunHistoryItem`/`CommandPalette`/`CommandItem` happens in Wave 1 as part of the `WorkflowRunner` replacement.

---

## Standard Stack

### Core (all installed — no new dependencies)
[VERIFIED: package.json + node_modules inspection]

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| framer-motion | 12.38.0 | `AnimatePresence`, `motion`, `useReducedMotion` | Already used in `PipelineNode.tsx`, `InfoBubble.tsx`, `NodeConnector.tsx` |
| lucide-react | 1.8.0 | All required icons confirmed present | `LayoutGrid`, `PlusCircle`, `ArrowLeft`, `RefreshCw`, `Rocket`, `ShieldCheck`, `Wrench`, `Palette`, `Download`, `Eye`, `Hammer`, `Terminal`, `ChevronUp`, `ChevronDown` all verified |
| zustand | 5.0.12 | State management via `workflowStore` and `gatewayStore` | Already the canonical state store |
| tailwindcss | 4.2.2 | Utility classes + CSS custom properties | Glass utility classes in `glass.css` |
| react | 19.2.5 | Component framework | — |

### No New Dependencies Required
[VERIFIED: all required icons and animation primitives already installed]

---

## Architecture Patterns

### Recommended New File Structure

```
src/
├── views/
│   ├── DashboardsView.tsx      # NEW — replaces PipelineView.tsx; owns state machine
│   └── PipelineView.tsx        # DELETE (or rename — see DB-01)
├── components/
│   ├── dashboard/              # NEW directory
│   │   ├── CommandGrid.tsx     # NEW — CSS Grid of CommandCard items
│   │   ├── CommandCard.tsx     # NEW — single command as glass card
│   │   ├── CommandForm.tsx     # NEW — argument input + contextual dropdowns + Run
│   │   └── LogPanel.tsx        # NEW — collapsible wrapper around LogTerminal
│   ├── pipeline/
│   │   ├── ChatBubble.tsx      # NEW — replaces InfoBubble below node
│   │   ├── PipelineDAG.tsx     # MODIFY — swap InfoBubble for ChatBubble
│   │   ├── PipelineNode.tsx    # MODIFY — move children slot to below the circle
│   │   └── InfoBubble.tsx      # KEEP (unchanged — may be referenced elsewhere)
│   ├── workflow/
│   │   ├── QuestionForm.tsx    # MODIFY — add glass-panel button cards for single-select
│   │   ├── WorkflowRunner.tsx  # MODIFY — strip CommandPalette, RunHistory, ArgumentInput
│   │   ├── RunHistory.tsx      # DELETE
│   │   ├── RunHistoryItem.tsx  # DELETE
│   │   ├── CommandPalette.tsx  # DELETE
│   │   └── CommandItem.tsx     # DELETE
│   └── layout/
│       └── Sidebar.tsx         # MODIFY — rename Pipeline → Dashboards, Workflow → LayoutGrid
└── App.tsx                     # MODIFY — /pipeline → /dashboards, redirect
```

### Pattern 1: Page State Machine (DashboardsView)

**What:** A single `useState<'grid' | 'form' | 'running'>` drives which section is visible. `AnimatePresence` wraps each section with exit/enter animations.

**When to use:** Always — this is the core architecture for the Dashboards page.

**Example:**
```typescript
// Source: CONTEXT.md + UI-SPEC pattern
const [pageState, setPageState] = useState<'grid' | 'form' | 'running'>('grid')
const [selectedCommand, setSelectedCommand] = useState<CommandMeta | null>(null)

return (
  <AnimatePresence mode="wait">
    {pageState === 'grid' && (
      <motion.div key="grid" {...gridVariants}>
        <CommandGrid onSelect={(cmd) => { setSelectedCommand(cmd); setPageState('form') }} />
      </motion.div>
    )}
    {pageState === 'form' && selectedCommand && (
      <motion.div key="form" {...formVariants}>
        <CommandForm
          command={selectedCommand}
          onBack={() => setPageState('grid')}
          onRun={() => setPageState('running')}
        />
      </motion.div>
    )}
    {pageState === 'running' && (
      <motion.div key="running" {...runningVariants}>
        <PipelineDAG />
        <LogPanel />
      </motion.div>
    )}
  </AnimatePresence>
)
```

**Important:** `AnimatePresence mode="wait"` ensures the exiting component fully exits before the entering component appears. This is required for the fly-out effect.

### Pattern 2: CommandGrid CSS Grid Layout

**What:** Native CSS Grid via Tailwind class — no explicit column count.

**When to use:** For the command cards grid.

**Example:**
```typescript
// Source: UI-SPEC CommandGrid Layout section
<div className="grid gap-[16px]" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))' }}>
  {commands.map(cmd => <CommandCard key={cmd.name} command={cmd} onSelect={onSelect} />)}
</div>
```

Note: Tailwind v4 does not have a built-in utility for `repeat(auto-fill, minmax(180px, 1fr))` — use inline `style` prop for this specific grid template. All other layout uses Tailwind utilities.

### Pattern 3: ChatBubble Below Node

**What:** `PipelineNode` already renders `children` via a slot. Currently children render ABOVE the node circle. The change is to move the `{children}` render to BELOW the circle + label. The bubble itself is `position: absolute` anchored at `top: calc(100% + 8px)` relative to the node container.

**When to use:** `PipelineDAG` passes `ChatBubble` as children to `PipelineNode` for the active/running node.

**Example:**
```typescript
// Source: PipelineNode.tsx current structure — slot is at top; move to bottom
export function PipelineNode({ step, icon: Icon, children }: PipelineNodeProps) {
  return (
    <div className="relative flex flex-col items-center gap-[8px]">
      {/* Node circle */}
      <motion.div ...>
        {/* SVG ring + icon */}
      </motion.div>
      {/* Agent name label */}
      <span ...>{step.name}</span>
      {/* ChatBubble slot — rendered BELOW label */}
      {children}
    </div>
  )
}
```

The `ChatBubble` positions itself absolutely relative to this container. Because the container is `position: relative`, `position: absolute; top: calc(100% + 8px)` anchors correctly below the label.

### Pattern 4: SSE Parsing for ChatBubble and LogPanel

**What:** The `handleSSEEvent` callback (currently in `WorkflowRunner`) parses events and dispatches: (a) latest message per node to a `Map<stepName, string>` for bubbles, (b) all messages appended with timestamp prefix to `logLines` for `LogTerminal`.

**When to use:** In `DashboardsView` or its equivalent running-state coordinator.

**Example:**
```typescript
// Source: UI-SPEC SSE Message Parsing table
function parseBubbleMessage(event: SSEEvent): string | null {
  if (event.type === 'progress' && event.message) {
    // Strip [tool] prefix if present
    return event.message.replace(/^\[tool\]\s*/, '')
  }
  if (event.type === 'tool_use' && event.tool) {
    const input = event.input ?? ''
    return `${event.tool}: ${input}`.slice(0, 60)
  }
  return null  // question/complete/error/heartbeat don't go to bubble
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
```

Note: `logLines` in `workflowStore` stores raw strings; the new format `[HH:MM:SS] [AgentName] message` is constructed before calling `appendLogLine`. Existing `LogTerminal` renders each line as-is — no changes needed to `LogTerminal` itself.

### Pattern 5: QuestionForm Single-Select as Button Cards

**What:** Replace the shadcn `Select` dropdown for single-select questions with individually clickable glass-panel button cards. Clicking immediately calls `onAnswer` — no Submit button needed for single-select.

**When to use:** When `!q.multiSelect && q.options.length > 0 && !isThemeQuestion(q, themeList)`.

**Example:**
```typescript
// Source: UI-SPEC Agent Q&A Specification
{q.options.map((option) => (
  <button
    key={option.label}
    type="button"
    onClick={() => void onAnswer(question.tool_use_id, option.label)}
    className={[
      'glass-panel rounded-md p-[8px] cursor-pointer border border-border w-full text-left',
      'hover:border-[var(--color-link-blue)] transition-colors duration-200',
      'focus-visible:ring-1 focus-visible:ring-ring',
    ].join(' ')}
  >
    <span className="text-[14px] font-semibold text-foreground block">{option.label}</span>
    {option.description && (
      <span className="text-[12px] text-muted-foreground">{option.description}</span>
    )}
  </button>
))}
```

### Anti-Patterns to Avoid

- **Don't use `AnimatePresence mode="sync"`** — this shows both entering and exiting at the same time. Use `mode="wait"` for the page state machine to avoid grid and form rendering simultaneously.
- **Don't change `LogTerminal` internals** — it already handles auto-scroll, jump-to-latest, and dimming. `LogPanel` is just a wrapper adding a collapse toggle and section heading.
- **Don't remove `runHistory`/`setRunHistory` from `workflowStore`** — `LogsView` still uses `getRunHistory()` from `lib/splunk.ts`. The `saveRunHistory` calls in the workflow logic should stay. The removal is UI-only: delete `RunHistory.tsx` and `RunHistoryItem.tsx`, remove their render from the view.
- **Don't use CSS `var()` in Framer Motion variant values** — `NodeConnector` already demonstrates this trap. Framer Motion cannot interpolate CSS variables as animation values (only concrete rgba/oklch values). This is only relevant if adding new animated CSS properties.
- **Don't call `selectCommand` in `workflowStore` for the grid→form transition** — the new page state machine manages `selectedCommand` locally in `DashboardsView`. The store's `selectCommand` action sets `phase: 'argument-input'` which conflicts with the new `'grid' | 'form' | 'running'` machine. Manage the selected command in local React state for Phase 7.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Fly-out animation with exit/enter sequencing | Custom CSS transition + JS timeout | `AnimatePresence mode="wait"` + `motion.div` variants | AnimatePresence handles DOM removal after exit animation; manual JS creates race conditions |
| Accessible button grid | Custom focus management | Native `<button>` elements with Tailwind focus-visible | Tab navigation and Enter/Space activation are free with native buttons |
| Collapsible panel | Custom accordion | `useState(true)` + conditional render with `AnimatePresence` | LogPanel is simple — no Radix Collapsible overhead needed for a single toggle |
| Log line timestamping | `new Date().toISOString()` | `new Date().toLocaleTimeString('en-US', { hour12: false })` | UI-SPEC specifies `HH:MM:SS` format, not ISO |

---

## Runtime State Inventory

Step 2.5: SKIPPED — Phase 7 is a UI refactor with no string rename, no database migration, and no runtime state to audit. All changes are React component files.

---

## Environment Availability

Step 2.6: SKIPPED — Phase 7 is a pure React front-end refactor. No external tools, services, CLIs, or runtimes beyond the existing project stack. TypeScript build confirmed clean (tsc --noEmit passes with no errors). [VERIFIED: bash tsc --noEmit in ui-src]

---

## Common Pitfalls

### Pitfall 1: AnimatePresence Key Collision

**What goes wrong:** Two states render the same `key` prop on their `motion.div`, causing AnimatePresence to not detect a component change and skip the exit animation entirely.

**Why it happens:** Default omission — developer forgets to give each state's wrapper a unique `key`.

**How to avoid:** Always pass unique `key` values: `key="grid"`, `key="form"`, `key="running"`. These keys must differ across all states simultaneously visible in the `AnimatePresence` tree.

**Warning signs:** State transitions happen instantly with no animation.

---

### Pitfall 2: PipelineNode Children Slot Position

**What goes wrong:** `ChatBubble` uses `position: absolute; top: calc(100% + 8px)` to appear below the node, but if `{children}` is rendered at the top of the flex column, the "100% height" reference is incorrect — the absolute element escapes the node circle.

**Why it happens:** The `position: relative` container is the outer `div`, not the circle. If `{children}` is rendered first in the DOM (above the circle), `top: 100%` of the container includes the node height correctly, but the bubble overlap ordering in the DOM z-stack is wrong.

**How to avoid:** Move `{children}` to the LAST element rendered inside the `relative` container (after the label `<span>`). The `z-index: 10` on `ChatBubble` handles stacking.

**Warning signs:** Bubble appears behind other nodes or at incorrect vertical position.

---

### Pitfall 3: workflowStore `selectCommand` Phase Conflict

**What goes wrong:** Calling `workflowStore.selectCommand(cmd)` in the new grid→form transition sets `phase: 'argument-input'` in the store, conflicting with the new `DashboardsView` local `'grid' | 'form' | 'running'` state machine.

**Why it happens:** The existing `selectCommand` action was designed for `WorkflowRunner`'s implicit state progression. The new architecture decouples command selection from the store's phase concept.

**How to avoid:** In `DashboardsView`, manage `selectedCommand` in local React state (`useState<CommandMeta | null>`). Only call store actions when actually starting a run (`startSession`) or responding to SSE events. The `workflowStore.phase` can remain for backward compatibility — `DashboardsView` drives the page view via its own local state, and `workflowStore.phase` tracks the underlying workflow execution state (`running`, `paused`, `complete`, `error`).

**Warning signs:** Form shows but immediately transitions away, or running state shows without a workflow starting.

---

### Pitfall 4: `runHistory` Store Removal Scope

**What goes wrong:** Deleting `runHistory` and `setRunHistory` from `workflowStore` breaks `LogsView` which calls `getRunHistory()` from `lib/splunk.ts` and stores results locally.

**Why it happens:** DB-11 says "remove Recent Runs section" — this is a UI change only. The run history saving logic in `WorkflowRunner`/`DashboardsView` should stay so the Logs page keeps working.

**How to avoid:** DB-11 scope is: delete `RunHistory.tsx`, `RunHistoryItem.tsx`, remove their render site. Keep `saveRunHistory()` calls in the workflow event handler. Keep `runHistory` in `workflowStore` if it's referenced elsewhere (it isn't after `RunHistory.tsx` is deleted, so it can be removed from store too — but `saveRunHistory` in `lib/splunk.ts` must stay).

**Warning signs:** `LogsView` shows empty history after Phase 7.

---

### Pitfall 5: `/ui/context` Endpoint Does Not Exist

**What goes wrong:** `CommandForm` tries to fetch app names or index names from a gateway endpoint that returns 404, causing a broken dropdown or unhandled fetch error.

**Why it happens:** UI-SPEC specifies `/ui/context or equivalent endpoint` for app names — this endpoint doesn't exist on the gateway yet.

**How to avoid:** Two options the planner can choose: (a) Add a minimal `/ui/context` GET endpoint to the gateway that scans the `apps/` directory and returns `{ apps: ["Splunk_Ninja"] }` — this is ~10 lines of Python; or (b) skip the app name dropdown and only populate themes (which already work via `/ui/themes`). Per UI-SPEC: "If endpoint unavailable or returns empty: dropdown is omitted — never render an empty dropdown." The dropdown is optional — graceful degradation is the correct behavior.

**Warning signs:** CommandForm renders an empty `<Select>` with no options — visible as an empty placeholder.

---

### Pitfall 6: framer-motion import path

**What goes wrong:** Importing from `'framer-motion/react'` instead of `'framer-motion'` causes a module-not-found error.

**Why it happens:** Framer Motion v11+ documentation sometimes shows the `/react` subpath, but the installed version (12.38.0) exports everything from the root path.

**How to avoid:** Use `import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'` — matching the existing pattern in `PipelineNode.tsx` and `InfoBubble.tsx`. [VERIFIED: existing imports in codebase]

**Warning signs:** TypeScript error `Module 'framer-motion/react' not found`.

---

## Code Examples

### CommandCard (glass card with icon + slug + description)
```typescript
// Source: UI-SPEC CommandCard Visual Specification
import { PlusCircle, RefreshCw, Rocket, ShieldCheck, Wrench, Palette, Download, Eye, Hammer, Terminal } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { CommandMeta } from '@/stores/workflowStore'

const COMMAND_ICONS: Record<string, LucideIcon> = {
  create: PlusCircle, update: RefreshCw, deploy: Rocket,
  validate: ShieldCheck, optimize: Wrench, theme: Palette,
  pull: Download, review: Eye, fix: Hammer,
}

interface CommandCardProps {
  command: CommandMeta
  onClick: () => void
  disabled?: boolean
}

export function CommandCard({ command, onClick, disabled = false }: CommandCardProps) {
  const Icon = COMMAND_ICONS[command.slug] ?? Terminal
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={[
        'glass-panel rounded-lg p-[16px] text-left w-full',
        'border border-border cursor-pointer',
        'hover:border-[var(--color-link-blue)] transition-colors duration-200',
        'focus-visible:ring-1 focus-visible:ring-ring',
        disabled ? 'opacity-50 cursor-not-allowed pointer-events-none' : '',
      ].join(' ')}
    >
      <div className="flex flex-col gap-[4px]">
        <div className="flex items-center gap-[8px]">
          <Icon size={20} className="text-muted-foreground" aria-hidden="true" />
          <span className="text-[14px] font-semibold text-foreground">{command.slug}</span>
        </div>
        <p className="text-[14px] text-muted-foreground line-clamp-2">{command.description}</p>
      </div>
    </button>
  )
}
```

### Framer Motion Variants for Grid → Form Transition
```typescript
// Source: UI-SPEC Fly-Out Animation Contract
import { AnimatePresence, motion } from 'framer-motion'

const gridVariants = {
  initial: { opacity: 0, scale: 0.92 },
  animate: { opacity: 1, scale: 1, transition: { type: 'spring', stiffness: 350, damping: 25, duration: 0.22 } },
  exit: { opacity: 0, scale: 0.85, y: -12, transition: { duration: 0.2, ease: 'easeIn' } },
}

const formVariants = {
  initial: { opacity: 0, y: 24 },
  animate: { opacity: 1, y: 0, transition: { type: 'spring', stiffness: 400, damping: 28, duration: 0.25 } },
  exit: { opacity: 0, y: 16, transition: { duration: 0.18, ease: 'easeIn' } },
}

// Usage in DashboardsView:
<AnimatePresence mode="wait">
  {pageState === 'grid' && (
    <motion.div key="grid" variants={gridVariants} initial="initial" animate="animate" exit="exit">
      <CommandGrid ... />
    </motion.div>
  )}
  {pageState === 'form' && (
    <motion.div key="form" variants={formVariants} initial="initial" animate="animate" exit="exit">
      <CommandForm ... />
    </motion.div>
  )}
</AnimatePresence>
```

### ChatBubble (below-node variant of InfoBubble)
```typescript
// Source: UI-SPEC Chat Bubble Specification
import { motion } from 'framer-motion'

interface ChatBubbleProps {
  agentName: string
  message: string
}

const bubbleVariants = {
  hidden:  { opacity: 0, y: -8, scale: 0.95 },
  visible: { opacity: 1, y: 0, scale: 1.0 },
  exit:    { opacity: 0, y: -4, scale: 0.97 },
}

export function ChatBubble({ agentName, message }: ChatBubbleProps) {
  return (
    <motion.div
      role="status"
      aria-live="polite"
      className="absolute left-1/2 z-10"
      style={{ top: 'calc(100% + 8px)', transform: 'translateX(-50%)', maxWidth: '240px', width: 'max-content' }}
      variants={bubbleVariants}
      initial="hidden"
      animate="visible"
      exit="exit"
      transition={{ type: 'spring', stiffness: 500, damping: 30 }}
    >
      <div className="glass-tooltip rounded px-[8px] py-[4px]" style={{ border: '1px solid var(--color-link-blue)' }}>
        {/* Upward triangle pointer at TOP pointing toward node above */}
        <div aria-hidden="true" className="absolute left-1/2" style={{
          transform: 'translateX(-50%)', bottom: '100%',
          width: 0, height: 0,
          borderLeft: '6px solid transparent', borderRight: '6px solid transparent',
          borderBottom: '8px solid var(--color-link-blue)',
        }} />
        <span className="text-[12px] font-semibold block" style={{ color: 'var(--color-link-blue)' }}>
          {agentName}
        </span>
        <span className="text-[14px] text-foreground truncate block" style={{ maxWidth: '180px' }}>
          {message}
        </span>
      </div>
    </motion.div>
  )
}
```

### LogPanel (collapsible wrapper around LogTerminal)
```typescript
// Source: UI-SPEC Log Panel Specification
import { useState } from 'react'
import { ChevronUp, ChevronDown } from 'lucide-react'
import { LogTerminal } from '@/components/workflow/LogTerminal'

export function LogPanel() {
  const [expanded, setExpanded] = useState(true)
  return (
    <div className="glass-panel rounded-lg p-[24px]">
      <div className="flex items-center justify-between mb-[16px]">
        <h2 className="text-[18px] font-semibold text-foreground">Agent Log</h2>
        <button
          type="button"
          onClick={() => setExpanded(e => !e)}
          className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200"
        >
          {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          {expanded ? 'Collapse' : 'Expand'}
        </button>
      </div>
      {expanded && <LogTerminal />}
    </div>
  )
}
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `WorkflowPhase` 7-value enum drives page layout | New `DashboardsView` local `'grid' | 'form' | 'running'` state drives page sections; `workflowStore.phase` still drives workflow execution sub-states | Phase 7 | Cleaner separation: view state vs execution state |
| `CommandPalette` + `RunHistory` sidebar layout | `CommandGrid` with fly-out to `CommandForm` | Phase 7 | More discoverable, full-width grid layout |
| `InfoBubble` positioned above node | `ChatBubble` positioned below node | Phase 7 | Per user request in CONTEXT.md |

---

## Detailed Component Change Map

This section maps each component to its precise changes — for planner task granularity.

### Files to CREATE

| File | Key Logic |
|------|-----------|
| `src/views/DashboardsView.tsx` | State machine `'grid' | 'form' | 'running'`, command loading effect, SSE event handler wiring, AnimatePresence wrapping each state, passes `selectedCommand` to `CommandForm` |
| `src/components/dashboard/CommandGrid.tsx` | Maps `commands` from store to `CommandCard` grid; AnimatePresence wraps all cards for simultaneous exit |
| `src/components/dashboard/CommandCard.tsx` | Glass card with Lucide icon, slug label, description, hover/focus states |
| `src/components/dashboard/CommandForm.tsx` | Back button, command heading/description, `ArgumentInput` reuse, optional theme/app dropdowns, Run Workflow button |
| `src/components/dashboard/LogPanel.tsx` | Collapsible wrapper with ChevronUp/Down toggle, wraps existing `LogTerminal` |
| `src/components/pipeline/ChatBubble.tsx` | Below-node variant of InfoBubble: upward pointer, agentName header, message body, no elapsed timer |

### Files to MODIFY

| File | Change | Scope |
|------|--------|-------|
| `src/components/layout/Sidebar.tsx` | `Workflow` → `LayoutGrid`, `'Pipeline'` → `'Dashboards'`, `'/pipeline'` → `'/dashboards'` | 3 edits in NAV_ITEMS const |
| `src/App.tsx` | Add `DashboardsView` import + `/dashboards` route; change default redirect from `/pipeline` → `/dashboards`; keep `/pipeline` route pointing to `PipelineView` for backward compatibility until confirmed obsolete, or remove | 3-4 edits |
| `src/components/pipeline/PipelineDAG.tsx` | Import `ChatBubble` instead of `InfoBubble`; pass `step.actionText` + `step.name` to `ChatBubble`; `ChatBubble` has no `startedAt` prop (no elapsed timer) | ~5 edits |
| `src/components/pipeline/PipelineNode.tsx` | Move `{children}` render below `<span>` label (currently at top before the circle) | 1 DOM reorder |
| `src/components/workflow/QuestionForm.tsx` | Replace single-select `<Select>` with glass-panel button cards; clicking single-select immediately calls `onAnswer` | ~20 lines change in the single-select branch |
| `src/components/workflow/WorkflowRunner.tsx` | Remove `CommandPalette`, `RunHistory`, `ArgumentInput` imports and render; remove `runHistory` load effect; keep all SSE event handling, `handleRun`, `handleAnswer`, `handleAbort` | Significant simplification — OR this file is replaced by `DashboardsView` and can be deleted |

### Files to DELETE

| File | Reason |
|------|--------|
| `src/components/workflow/RunHistory.tsx` | DB-11: removed entirely |
| `src/components/workflow/RunHistoryItem.tsx` | DB-11: removed entirely |
| `src/components/workflow/CommandPalette.tsx` | Replaced by `CommandGrid` |
| `src/components/workflow/CommandItem.tsx` | Replaced by `CommandCard` |
| `src/views/PipelineView.tsx` | Replaced by `DashboardsView` |

Note on `WorkflowRunner.tsx`: This file contains SSE event handling, run start/abort logic, and Q&A answer submission. `DashboardsView` can either import `WorkflowRunner` as a child (keeping its logic) or absorb its logic directly. Absorbing is cleaner given all the UI structure is changing. The planner should decide; this is the largest refactor decision in the phase.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `/ui/context` endpoint does not exist and needs to be created or the app name dropdown omitted | Common Pitfalls #5 | Low — UI-SPEC explicitly says "if endpoint unavailable, dropdown omitted"; graceful degradation is the correct behavior |
| A2 | `DashboardsView` manages `selectedCommand` in local state rather than through `workflowStore.selectCommand` | Architecture Patterns #1 | Low — if `workflowStore.selectCommand` is used, the `phase` conflict must be resolved, but both approaches work |
| A3 | `WorkflowRunner.tsx` is effectively replaced by `DashboardsView` (not imported as child) | Detailed Component Change Map | Medium — if WorkflowRunner is kept as a child, it must be heavily stripped; if replaced, its SSE/run logic must be re-implemented in DashboardsView |

**If A3 is wrong:** The planner could structure WorkflowRunner as a child of DashboardsView's `running` state. This reduces the refactor scope but leaves a component with confusing naming. Either approach is valid — the planner should pick one and commit.

---

## Open Questions

1. **WorkflowRunner replacement vs refactoring**
   - What we know: `WorkflowRunner` contains ~130 lines of SSE/run/abort logic that `DashboardsView` needs. It also renders `CommandPalette`, `RunHistory`, `ArgumentInput` which are being removed.
   - What's unclear: Should `DashboardsView` absorb WorkflowRunner's logic (clean, one file), or should WorkflowRunner be stripped of its UI and kept as a logic-only component?
   - Recommendation: Absorb the logic into `DashboardsView`. WorkflowRunner was always a "fat view" — the refactor is the natural time to split concern.

2. **App name dropdown source**
   - What we know: `/ui/themes` exists. `/ui/context` does not. `apps/` dir scan could provide app names.
   - What's unclear: Whether the planner should add a gateway endpoint or skip the app dropdown.
   - Recommendation: Skip the app dropdown in Phase 7 — the only known app is `Splunk_Ninja`, and the form works without it. Add `/ui/context` in a later phase when the full context data model is defined.

---

## Sources

### Primary (HIGH confidence)
- Codebase inspection: `WorkflowRunner.tsx`, `PipelineDAG.tsx`, `PipelineNode.tsx`, `InfoBubble.tsx`, `QuestionForm.tsx`, `workflowStore.ts`, `gatewayStore.ts`, `useSSEStream.ts`, `useThemeList.ts`, `Sidebar.tsx`, `App.tsx`, `ArgumentInput.tsx`, `LogTerminal.tsx`, `CommandPalette.tsx`, `CommandItem.tsx`, `RunHistory.tsx`, `glass.css`, `index.css` — all read directly
- `package.json` — dependency versions verified
- `node_modules/framer-motion/package.json` — version 12.38.0 confirmed
- `node_modules/lucide-react` — all 14 required icons confirmed present (node introspection)
- `agent-gateway/src/ui/router.py` — all gateway endpoints enumerated; `/ui/context` confirmed absent
- `07-CONTEXT.md` — locked decisions read verbatim
- `07-UI-SPEC.md` — component inventory, animation contracts, color contract all read
- `tsc --noEmit` — baseline TypeScript build confirmed clean

### Secondary (MEDIUM confidence)
- Phase 6 RESEARCH.md and SUMMARY files — confirmed glass.css is live, design system is complete
- Framer Motion AnimatePresence `mode="wait"` behavior — [ASSUMED: from training knowledge; consistent with codebase usage pattern in PipelineNode/InfoBubble]

### Tertiary (LOW confidence)
None

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries verified in node_modules
- Architecture: HIGH — all reusable components read directly; patterns derived from existing working code
- Pitfalls: HIGH — most pitfalls derived from direct code inspection (actual conflicts found)
- Animation contracts: MEDIUM — animation values from UI-SPEC (authored by gsd-ui-researcher); framer-motion API consistent with existing codebase usage

**Research date:** 2026-04-13
**Valid until:** 2026-05-13 (30 days — stable library versions, no fast-moving dependencies)
