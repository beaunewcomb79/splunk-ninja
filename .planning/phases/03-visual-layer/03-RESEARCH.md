# Phase 3: Visual Layer - Research

**Researched:** 2026-04-13
**Domain:** React animation (Framer Motion), CSS 3D transforms, SSE-driven UI state, theme data pipeline
**Confidence:** HIGH

## Summary

Phase 3 adds two visual features on top of the Phase 2 foundation: (1) an animated pipeline DAG that reads from the existing `workflowStore.steps` array and drives per-node Framer Motion state transitions during live SSE progress events, and (2) a 3D theme carousel that reads theme JSON files from the gateway and integrates with the existing `QuestionForm` Q&A flow when the Theme Builder agent asks for a theme selection.

The existing `workflowStore.ts` already contains all six pipeline steps in the correct order with `idle | running | complete | error` status values — the DAG just needs to visualize this data. No new Zustand state is needed for the pipeline; the theme carousel does need a `themeList` extension to the store. The `framer-motion` package (not yet installed) must be added; it is currently at v12.38.0 and supports React 19. The import path is `framer-motion/react` (subpath export from the `framer-motion` package — no need to install the separate `motion` package).

The gateway has no `/ui/themes` endpoint yet — one must be added to serve `themes/*.json` data to the React app. Theme files have a well-defined structure (`seriesColors`, `status`, `backgrounds`, `text`, `name`). The mini dashboard preview in theme cards uses only CSS-rendered mock elements (divs with background colors), not actual Splunk dashboard JSON. The `QuestionForm` detects theme-type questions by matching option strings against loaded theme names.

**Primary recommendation:** Install `framer-motion`, add `/ui/themes` gateway endpoint, build `PipelineDAG` + `ThemeCarousel` as independent component trees consuming existing store data.

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-21:** Abstract status animations per pipeline node — pulsing glow, spinning icon, progress ring for "running" state. Fits dark dev-tool aesthetic without heavy illustration.
- **D-22:** Horizontal DAG layout — left-to-right flow matching pipeline order (Builder→Optimizer→Viz Tuner→Theme Builder→Validator→Deploy). Fits wide content area.
- **D-23:** Info bubbles show current action text + elapsed time during running state — e.g., "Running SPL query... (12s)". Derived from SSE `progress` events.
- **D-24:** Framer Motion for all animations — layout transitions, status state changes (idle→running→complete→error), info bubble enter/exit. Matches PV-06 requirement.
- **D-25:** CSS perspective transforms for 3D effect — `rotateY` + `translateZ` card rotation with depth. Pure CSS, no WebGL. Runs everywhere.
- **D-26:** Theme cards show mini dashboard previews — mock KPI single value, line chart, and table panels rendered with the theme's actual colors from `themes/*.json`. Shows how dashboards will look.
- **D-27:** Carousel replaces QuestionForm dropdown when Theme Builder agent asks "choose a theme" — selected theme submitted as the answer via existing Q&A flow (POST /ui/answer).
- **D-28:** Drag/swipe + arrow key interaction — natural touch/mouse drag to spin carousel, left/right arrows for keyboard navigation, click card to select.
- **D-29:** Pipeline DAG lives in top section of PipelineView — above existing WorkflowRunner components. Always visible; log terminal and details below.
- **D-30:** Theme carousel lives in ThemesView (replaces placeholder) as primary content. Also appears inline in PipelineView when Theme Builder Q&A triggers.
- **D-31:** Pipeline DAG reads from existing `workflowStore` — same `steps` array that StepList uses, rendered as visual nodes. No new state needed.
- **D-32:** Idle state shows all 6 pipeline nodes greyed out with agent names — visual preview of the pipeline before any workflow starts.

### Claude's Discretion

- Node shape and size (circles, rounded rects, hexagons)
- Exact Framer Motion spring/tween configs
- Info bubble positioning (above, below, or beside node)
- Theme card dimensions and spacing in carousel
- How many cards are visible at once in the carousel
- Mini dashboard preview layout within each card
- CSS perspective distance and rotation angles

### Deferred Ideas (OUT OF SCOPE)

- User feedback from Phase 2: Drop `dash:studio:` prefix from command names, animated expand/collapse on command selection, show in-progress run status — these are Phase 2 refinements, not Phase 3 scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PV-01 | Pipeline DAG visualization — Builder→Optimizer→Viz Tuner→Theme Builder→Validator→Deploy | `workflowStore.INITIAL_STEPS` already defines all 6 in order; DAG reads `steps` array directly |
| PV-02 | Each pipeline node has status indicators: idle, running, complete, error | `StepStatus` type in `workflowStore.ts`; color map from `StepItem.tsx` reusable as reference |
| PV-03 | Animated agent scenes — each node has a themed visual metaphor | Lucide icons per agent (Hammer, Wrench, SlidersHorizontal, Palette, ShieldCheck, Rocket); Framer Motion drives ring/glow animations |
| PV-04 | Animations activate when agent enters "running" state, deactivate on completion | `workflowStore.updateStep()` already called by WorkflowRunner SSE handler; DAG subscribes reactively |
| PV-05 | Info bubbles pop up on active nodes showing current action text and elapsed time | SSE `progress` event carries `step` + `message` fields; `useElapsedTimer` hook counts from step start |
| PV-06 | Framer Motion state transitions between idle, running, complete, and error | Locked (D-24); `framer-motion/react` v12.38.0 confirms full React 19 + Framer Motion compatibility |
| TH-01 | 3D carousel displays all available themes from `themes/*.json` | Gateway needs `/ui/themes` endpoint; 13 theme files confirmed in `themes/` directory |
| TH-02 | Each theme card shows color palette (series colors, status colors, backgrounds) | Theme JSON structure confirmed: `seriesColors[]`, `status{}`, `backgrounds{}` keys all present |
| TH-03 | Theme preview renders sample dashboard panels (KPI, chart, table) with theme colors | Pure CSS mock panels colored with theme data; no Splunk SDK required |
| TH-04 | User can select theme from carousel when Theme Builder agent asks for choice | `QuestionForm` extended to detect theme question; submits answer via existing `POST /ui/answer` |
</phase_requirements>

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| framer-motion | 12.38.0 | React animation — variants, spring physics, AnimatePresence for enter/exit | Locked (D-24); full React 19 support confirmed; v12 at same version as `motion` package |
| React | 19.2.5 (installed) | Component framework | Already installed Phase 1/2 |
| Zustand | 5.0.12 (installed) | Global state — extend with `themeList` | Already installed Phase 1/2 |
| Tailwind CSS v4 | 4.2.2 (installed) | Utility styling | Already installed Phase 1/2 |
| Lucide React | 1.8.0 (installed) | Agent icon set (Hammer, Wrench, etc.) | Already installed Phase 1/2 |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| CSS perspective transforms | Browser native | 3D carousel card rotation | Locked (D-25); no third-party library needed |
| `motion/react` (separate package) | 12.38.0 | Alternative import of same codebase | NOT needed — `framer-motion/react` subpath export provides identical API |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `framer-motion` package | `motion` package | `motion` depends on `framer-motion` internally; installing `framer-motion` directly is sufficient and avoids double install |
| CSS perspective for carousel | Three.js / WebGL | WebGL adds 3MB+ bundle, build complexity, and no CSP issues to solve that CSS already handles |
| CSS keyframe for running spin | Framer Motion animate | CSS keyframe is appropriate for the infinite spin arc overlay; Framer Motion handles state transitions |

**Installation:**
```bash
cd apps_source/Splunk_Ninja/ui-src
npm install framer-motion
```

**Version verification:** `npm view framer-motion version` returns `12.38.0` [VERIFIED: npm registry]

---

## Architecture Patterns

### Recommended Project Structure

```
src/
├── components/
│   ├── pipeline/            # DAG components (new)
│   │   ├── PipelineDAG.tsx       # Container — 6 nodes + connectors, reads workflowStore
│   │   ├── PipelineNode.tsx      # Single node — circle, icon, ring, glow, Framer Motion variants
│   │   ├── NodeConnector.tsx     # SVG line between two nodes, activates on source complete
│   │   └── InfoBubble.tsx        # Tooltip bubble above active node — action text + timer
│   ├── themes/              # Carousel components (new)
│   │   ├── ThemeCarousel.tsx     # Container — CSS 3D perspective, drag/key nav, card math
│   │   ├── ThemeCard.tsx         # Single card — palette swatches + mini preview + select CTA
│   │   ├── MiniDashPreview.tsx   # CSS mock KPI + chart bar + table rows
│   │   ├── PaletteSwatch.tsx     # Row of colored circles from theme seriesColors
│   │   └── CarouselInline.tsx    # Wraps ThemeCarousel for Q&A slot in PipelineView
│   └── workflow/            # Phase 2 — extend QuestionForm only
│       └── QuestionForm.tsx      # Add theme-type detection, render CarouselInline
├── hooks/
│   ├── useThemeList.ts      # Fetch /ui/themes, cache in workflowStore.themeList
│   └── useElapsedTimer.ts   # Counts seconds from a start timestamp
├── stores/
│   └── workflowStore.ts     # Extend with ThemeData type + themeList + setThemeList
└── views/
    ├── PipelineView.tsx     # Add <PipelineDAG> above <WorkflowRunner>
    └── ThemesView.tsx       # Replace placeholder with <ThemeCarousel>
```

### Pattern 1: Framer Motion Status Variants

**What:** Define named variant states per component; drive transitions by passing the status string as `animate` prop. Parent variants cascade to children automatically.

**When to use:** Any component that changes visual state based on `StepStatus` — PipelineNode ring, fill, glow.

**Example:**
```typescript
// Source: motion.dev/docs/react-motion-component (verified)
// Import from framer-motion/react subpath (v12 — same API as motion/react)
import { motion } from 'framer-motion/react'

const nodeVariants = {
  idle:     { scale: 1.0, opacity: 0.5 },
  running:  { scale: 1.05, opacity: 1.0 },
  complete: { scale: 1.0, opacity: 1.0 },
  error:    { scale: 1.0, opacity: 1.0 },
}

// Driven by StepStatus from workflowStore
<motion.div
  variants={nodeVariants}
  animate={step.status}          // "idle" | "running" | "complete" | "error"
  transition={
    step.status === 'running'
      ? { type: 'spring', stiffness: 300, damping: 20 }
      : { type: 'spring', stiffness: 400, damping: 25 }
  }
/>
```

### Pattern 2: AnimatePresence for Info Bubbles

**What:** Wrap the conditionally rendered InfoBubble in `<AnimatePresence>` so exit animations run before the element is removed from the DOM.

**When to use:** Any element that conditionally mounts/unmounts and needs an exit animation.

**Example:**
```typescript
// Source: motion.dev/docs (verified pattern)
import { AnimatePresence, motion } from 'framer-motion/react'

<AnimatePresence>
  {step.status === 'running' && (
    <motion.div
      key={step.name}
      initial={{ opacity: 0, y: 8, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1.0 }}
      exit={{ opacity: 0, y: 4, scale: 0.97 }}
      transition={{ type: 'spring', stiffness: 500, damping: 30 }}
    />
  )}
</AnimatePresence>
```

### Pattern 3: CSS Perspective Carousel

**What:** A container with `perspective: 800px` and `transform-style: preserve-3d`. Each card gets an inline `transform` computed from its offset from the selected index. Transition handled by CSS `transition` property, not Framer Motion.

**When to use:** 3D card array (ThemeCarousel). CSS handles it better than Framer Motion for this pattern because the math is positional arithmetic, not physics.

**Example:**
```typescript
// Source: 3dtransforms.desandro.com/carousel (verified pattern) [CITED]
// Container
<div style={{ perspective: '800px' }}>
  <div style={{ transformStyle: 'preserve-3d', position: 'relative' }}>
    {themes.map((theme, i) => {
      const offset = i - selectedIndex
      return (
        <div
          key={theme.name}
          style={{
            transform: `rotateY(${offset * 35}deg) translateZ(${Math.abs(offset) * -60}px)`,
            opacity: offset === 0 ? 1 : Math.abs(offset) === 1 ? 0.6 : 0,
            transition: 'transform 0.35s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.35s ease',
            pointerEvents: Math.abs(offset) <= 1 ? 'auto' : 'none',
          }}
        />
      )
    })}
  </div>
</div>
```

### Pattern 4: Framer Motion `prefers-reduced-motion` Compliance

**What:** Framer Motion respects `prefers-reduced-motion` automatically when using `useReducedMotion()` hook. Check it at the component level and set `animate` to a static state if true.

**When to use:** All animated components in this phase — PipelineNode, InfoBubble, CarouselInline slide-in.

**Example:**
```typescript
// Source: Framer Motion docs (verified capability) [ASSUMED exact API]
import { useReducedMotion, motion } from 'framer-motion/react'

function PipelineNode({ step }) {
  const reducedMotion = useReducedMotion()
  return (
    <motion.div
      animate={step.status}
      variants={reducedMotion ? staticVariants : nodeVariants}
    />
  )
}
```

### Pattern 5: SSE Action Text for Info Bubbles

**What:** The SSE `progress` event carries `message` (full text block) and `step` (pipeline step name). The InfoBubble displays a truncated first line of `message` as the action text. Store the last message per step in component-local state (not the global store — avoid polluting workflowStore with bubble-only data).

**When to use:** InfoBubble receives the last `progress.message` for the currently running step via a prop passed from PipelineDAG.

**Integration point:** `WorkflowRunner.tsx` `handleSSEEvent` already calls `appendLogLine(event.message)` and `updateStep(event.step, 'running')`. PipelineDAG needs the action text too — extend `workflowStore.StepState` with an optional `actionText?: string` field, populated by a new `updateStepAction` action or by extending `updateStep`.

### Pattern 6: Elapsed Timer Hook

**What:** A custom hook that takes a `startedAt: number | null` timestamp and returns a `seconds: number` that increments every second via `setInterval`.

**When to use:** InfoBubble — displays "(12s)" next to action text.

**Example:**
```typescript
// [ASSUMED pattern — standard React pattern, no library needed]
function useElapsedTimer(startedAt: number | null): number {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    if (!startedAt) { setSeconds(0); return }
    const id = setInterval(() => {
      setSeconds(Math.floor((Date.now() - startedAt) / 1000))
    }, 1000)
    return () => clearInterval(id)
  }, [startedAt])
  return seconds
}
```

### Pattern 7: Theme Carousel — Drag-to-Rotate

**What:** Track `pointerdown` + `pointermove` delta; when horizontal drag exceeds a threshold (e.g., 60px), advance the selected index. No physics library needed — this is a discrete index advance, not a momentum scroll.

**When to use:** `ThemeCarousel.tsx` — satisfies D-28 drag/swipe requirement.

**Example:**
```typescript
// [ASSUMED standard pattern]
const dragStartX = useRef<number | null>(null)

const handlePointerDown = (e: React.PointerEvent) => {
  dragStartX.current = e.clientX
  e.currentTarget.setPointerCapture(e.pointerId)
}
const handlePointerUp = (e: React.PointerEvent) => {
  if (dragStartX.current === null) return
  const delta = e.clientX - dragStartX.current
  if (delta < -60) advance(+1)
  else if (delta > 60) advance(-1)
  dragStartX.current = null
}
```

### Anti-Patterns to Avoid

- **Storing bubble action text in workflowStore as a separate full-log:** The store already caches 5000 log lines. InfoBubble only needs the last `message` per active step — store it as `actionText?: string` on `StepState`, not a separate array.
- **Using Framer Motion for carousel card rotation:** CSS `transform` with `transition` is the right tool here (D-25). Mixing Framer Motion layout animations with CSS perspective causes jank because Framer Motion's layout engine conflicts with 3D CSS transforms.
- **Fetching themes directly from the filesystem in the React app:** The React app runs in the browser (inside Splunk Web). It cannot read `themes/*.json` from disk. It must go through the gateway `/ui/themes` endpoint.
- **Importing from `motion` package:** The project should install and import from `framer-motion` (and use the `framer-motion/react` subpath). Installing `motion` would add a second package that itself depends on `framer-motion`, bloating the install.
- **Hardcoding the 6 pipeline steps in PipelineDAG:** Read them from `workflowStore.steps`. The `PIPELINE_STEPS` constant in `session.py` and `INITIAL_STEPS` in `workflowStore.ts` must stay in sync — the DAG renders whatever the store says.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| State transition animations | Custom CSS keyframe per state combination | Framer Motion variants | Variants handle 4×4 state pairs automatically; spring physics prevent janky linear transitions |
| AnimatePresence (exit animations) | `setTimeout` + manual CSS class toggle | `<AnimatePresence>` from framer-motion/react | React removes elements synchronously; AnimatePresence keeps them in DOM during exit animation |
| Elapsed seconds counter | Complex performance.now() RAF loop | Simple `setInterval` in `useElapsedTimer` | 1-second resolution is sufficient; setInterval at 1000ms costs negligible CPU |
| 3D card math | Third-party carousel library | Inline CSS `rotateY` + `translateZ` math | Libraries add bundle weight; the math is 2 lines per card |
| Touch drag handling | Hammer.js / gesture library | Native pointer events API | Pointer events API is universally supported; discrete index advance needs no physics |

**Key insight:** Framer Motion is the only animation library needed. CSS native handles the 3D carousel. Everything else (timer, drag) is standard React + DOM.

---

## Gateway: New Endpoint Required

### `/ui/themes` GET endpoint

The React app cannot read `themes/*.json` directly from disk — it runs in the browser. The gateway must serve theme files.

**What the endpoint does:**
1. Reads all `.json` files from the `themes/` directory (project root)
2. Parses each file
3. Returns an array of theme objects

**Response shape** (derived from actual theme JSON structure [VERIFIED: read themes/ocean-glass.json]):
```python
# Each theme object in the array contains:
{
  "name": str,          # e.g. "Ocean Glass Dark"
  "description": str,
  "seriesColors": list[str],       # hex color strings
  "status": {
    "critical": str, "warning": str, "healthy": str, "info": str, "unknown": str
  },
  "backgrounds": {
    "dashboard": str, "panel": str, "header": str, "border": str, "accent": str, "input": str
  },
  "text": {
    "primary": str, "secondary": str, "muted": str, "link": str
  },
  "vizDefaults": {...},    # sparkline colors etc.
}
```

**FastAPI route to add in `agent-gateway/src/ui/router.py`:**
```python
@ui_router.get("/themes", dependencies=[Depends(_verify_ui_token)])
async def list_themes(request: Request) -> list[dict]:
    """Return all available themes from themes/ directory (authenticated)."""
    import pathlib, json
    themes_dir = pathlib.Path(request.app.state.project_root) / "themes"
    result = []
    for f in sorted(themes_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            result.append(data)
        except (json.JSONDecodeError, OSError):
            pass
    return result
```

Note: `request.app.state.project_root` — need to verify this attribute exists or use `session_manager._project_root`. [ASSUMED attribute name — verify against `main.py`]

**13 theme files confirmed** in `themes/` directory [VERIFIED: ls themes/ output]:
`a-sunny-beach-day.json`, `arctic-frost.json`, `corporate-slate.json`, `forest-canopy.json`, `midnight-purple.json`, `modern-slate.json`, `neon-pulse.json`, `ocean-breeze.json`, `ocean-glass.json`, `siemens.json`, `splunk-classic.json`, `splunk-slate.json`, `sunset-fire.json`

---

## `workflowStore.ts` Extensions Required

### 1. Add `actionText` to `StepState`

The InfoBubble needs the last progress message for the active step.

```typescript
export interface StepState {
  name: string
  status: StepStatus
  error?: string
  actionText?: string    // NEW: last progress message for this step
  runningStartedAt?: number  // NEW: Date.now() when step entered 'running' state
}
```

### 2. Add theme list state

```typescript
export interface ThemeData {
  name: string
  description?: string
  seriesColors: string[]
  status: Record<string, string>
  backgrounds: Record<string, string>
  text: Record<string, string>
  vizDefaults?: Record<string, string>
}

// Add to WorkflowState:
themeList: ThemeData[]
setThemeList: (themes: ThemeData[]) => void
```

### 3. Extend `updateStep` to track action text and start time

```typescript
updateStep: (stepName: string, status: StepStatus, error?: string, actionText?: string) =>
  set((state) => ({
    steps: state.steps.map((s) =>
      s.name === stepName ? {
        ...s,
        status,
        error,
        actionText: actionText ?? s.actionText,
        runningStartedAt: status === 'running' && s.status !== 'running'
          ? Date.now()
          : status !== 'running' ? undefined : s.runningStartedAt,
      } : s
    ),
  })),
```

---

## `QuestionForm.tsx` Extension: Theme Question Detection

When the Theme Builder agent asks "choose a theme", the question payload will have `options` whose labels match theme names from `themeList`. The `QuestionForm` detects this and renders `<CarouselInline>` instead of the default `<Select>` dropdown.

**Detection logic:**
```typescript
// [ASSUMED — based on session.py AskUserQuestion structure]
const isThemeQuestion = (
  question: QuestionPayload['questions'][number],
  themeList: ThemeData[]
): boolean => {
  if (!question.options?.length) return false
  const themeNames = new Set(themeList.map(t => t.name))
  return question.options.some(o => themeNames.has(o.label))
}
```

**Behavior:** When `isThemeQuestion` is true, render `<CarouselInline>` with an `onSelect(themeName: string)` callback that calls `onAnswer(toolUseId, themeName)`.

---

## Common Pitfalls

### Pitfall 1: `framer-motion` Import Path

**What goes wrong:** Developer imports `from 'framer-motion'` instead of `from 'framer-motion/react'` and gets the vanilla JS exports (no React `motion` component, no `AnimatePresence`).

**Why it happens:** The package has both a root export (vanilla JS) and a `/react` subpath export. Documentation from older versions shows `from 'framer-motion'` which still works for some exports but not the React-specific ones in v12.

**How to avoid:** Always import React-specific APIs from `'framer-motion/react'`. The root import is for vanilla JS usage.

**Warning signs:** TypeScript error "Property 'motion' does not exist on type..." or missing `AnimatePresence`.

### Pitfall 2: CSS `preserve-3d` and Overflow Hidden

**What goes wrong:** Applying `overflow: hidden` to a parent of carousel cards clips the rotated cards (they stick out in 3D space).

**Why it happens:** `overflow: hidden` flattens the 3D rendering context in most browsers.

**How to avoid:** Use `overflow: visible` (or no overflow) on the `preserve-3d` container. If clipping is needed for the page, put `overflow: hidden` on a wrapper that is NOT a `preserve-3d` ancestor.

### Pitfall 3: Framer Motion Layout Conflicts with CSS 3D

**What goes wrong:** Using `layout` prop on a Framer Motion element inside a `preserve-3d` context causes jank or incorrect measurements.

**Why it happens:** Framer Motion's layout system reads `getBoundingClientRect()` which does not account for 3D CSS transforms — measurements are wrong.

**How to avoid:** Never put `layout` prop on carousel cards. The carousel uses CSS transitions for rotation, not Framer Motion layout animations.

### Pitfall 4: Info Bubble Positioning with Absolute Layout

**What goes wrong:** Info bubble appears clipped by the DAG container's `overflow: hidden` or positioned relative to the wrong ancestor.

**Why it happens:** `position: absolute` resolves to the nearest `position: relative` ancestor. If that ancestor has `overflow: hidden`, the bubble is clipped.

**How to avoid:** Set `overflow: visible` on the DAG node container. Use `position: relative` explicitly on each `PipelineNode` wrapper so `InfoBubble` (absolute positioned) resolves to the node, not the DAG container.

### Pitfall 5: Theme Detection in QuestionForm — Options Not Loaded Yet

**What goes wrong:** The carousel does not appear for theme questions because `themeList` is empty when the question arrives (themes haven't loaded from gateway).

**Why it happens:** `useThemeList` fetches on mount. If the gateway is slow or the question arrives before themes load, `isThemeQuestion` returns false.

**How to avoid:** `useThemeList` must load on `ThemesView` mount AND also be called in `WorkflowRunner` (or `PipelineView`) so themes are pre-cached before a workflow runs. Load themes eagerly on gateway connected, not lazily on route visit.

### Pitfall 6: SVG Connector Framer Motion Stroke Animation

**What goes wrong:** Animating `pathLength` via Framer Motion on an SVG `<path>` requires `stroke-dasharray` and `stroke-dashoffset` to work. If the path has no `strokeWidth` set, the animation is invisible.

**Why it happens:** Framer Motion's `pathLength` shorthand controls `stroke-dasharray`/`stroke-dashoffset` automatically, but only if `strokeWidth` is explicitly set on the element (browser default of "1" is not always applied in SVG context).

**How to avoid:** Always set `strokeWidth={2}` explicitly on animated SVG paths. Set `stroke` color on the element, not via CSS class.

### Pitfall 7: `app.state.project_root` May Not Exist

**What goes wrong:** The `/ui/themes` endpoint uses `request.app.state.project_root` but this attribute is not set in `main.py`.

**Why it happens:** `main.py` sets `app.state.session_manager` but the project root path may only be accessible via `session_manager._project_root`.

**How to avoid:** Use `request.app.state.session_manager._project_root` or add an explicit `app.state.project_root = project_root` in `main.py`'s lifespan. Check `main.py` before implementing the endpoint.

---

## Code Examples

Verified patterns from official sources and codebase inspection:

### Framer Motion Variants — Node Status Transition
```typescript
// Source: motion.dev/docs/react-motion-component [CITED]
import { motion, AnimatePresence } from 'framer-motion/react'

const nodeVariants = {
  idle:     { scale: 1.0, opacity: 0.5 },
  running:  { scale: 1.05, opacity: 1.0 },
  complete: { scale: 1.0, opacity: 1.0 },
  error:    { scale: 1.0, opacity: 1.0 },
}

// In PipelineNode.tsx:
<motion.div
  variants={nodeVariants}
  animate={step.status}  // "idle" | "running" | "complete" | "error"
  transition={
    step.status === 'running'
      ? { type: 'spring', stiffness: 300, damping: 20 }
      : { type: 'spring', stiffness: 400, damping: 25 }
  }
  className="relative flex items-center justify-center"
  style={{ width: 72, height: 72, borderRadius: '50%' }}
/>
```

### CSS 3D Carousel Container
```typescript
// Source: 3dtransforms.desandro.com/carousel [CITED]
// getCardStyle utility (from 03-UI-SPEC.md)
const getCardStyle = (offset: number): React.CSSProperties => ({
  transform: `rotateY(${offset * 35}deg) translateZ(${Math.abs(offset) * -60}px)`,
  opacity: offset === 0 ? 1 : Math.abs(offset) === 1 ? 0.6 : 0,
  pointerEvents: Math.abs(offset) <= 1 ? 'auto' : 'none',
  transition: 'transform 0.35s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.35s ease',
  zIndex: 10 - Math.abs(offset),
  position: 'absolute',
})

// Carousel container:
<div style={{ perspective: '800px', overflow: 'visible' }}>
  <div style={{ transformStyle: 'preserve-3d', position: 'relative', height: 280 }}>
    {themes.map((theme, i) => (
      <div
        key={theme.name}
        style={getCardStyle(i - selectedIndex)}
      >
        <ThemeCard theme={theme} isCenter={i === selectedIndex} />
      </div>
    ))}
  </div>
</div>
```

### SVG Connector Animation
```typescript
// Source: Framer Motion SVG animation docs [CITED: motion.dev/docs]
import { motion } from 'framer-motion/react'

// In NodeConnector.tsx:
<motion.line
  x1={x1} y1={y1} x2={x2} y2={y2}
  strokeWidth={2}
  initial={{ pathLength: 0, stroke: '#2E373E', opacity: 0.3 }}
  animate={
    sourceComplete
      ? { pathLength: 1, stroke: '#62929E', opacity: 1.0 }
      : { pathLength: 0, stroke: '#2E373E', opacity: 0.3 }
  }
  transition={{ duration: 0.4, ease: 'easeOut' }}
/>
```

### Theme Card Palette Swatch
```typescript
// [VERIFIED: themes/ocean-glass.json structure — seriesColors is top-level string array]
function PaletteSwatch({ theme }: { theme: ThemeData }) {
  return (
    <div className="flex gap-[4px] flex-wrap">
      {theme.seriesColors.slice(0, 6).map((color) => (
        <div
          key={color}
          className="w-[14px] h-[14px] rounded-full"
          style={{ backgroundColor: color }}
        />
      ))}
      {/* Status colors */}
      {Object.values(theme.status).map((color) => (
        <div
          key={color}
          className="w-[14px] h-[14px] rounded-sm"
          style={{ backgroundColor: color }}
        />
      ))}
    </div>
  )
}
```

### useElapsedTimer Hook
```typescript
// [ASSUMED standard pattern]
import { useState, useEffect } from 'react'

export function useElapsedTimer(startedAt: number | null): number {
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    if (!startedAt) { setSeconds(0); return }
    // Set immediately, then tick
    setSeconds(Math.floor((Date.now() - startedAt) / 1000))
    const id = setInterval(() => {
      setSeconds(Math.floor((Date.now() - startedAt) / 1000))
    }, 1000)
    return () => clearInterval(id)
  }, [startedAt])

  return seconds
}
```

---

## SSE Event Schema — Confirmed

From reading `agent-gateway/src/ui/session.py` [VERIFIED: codebase]:

| Field | Type | Source | Used By |
|-------|------|--------|---------|
| `type` | `"progress"` | SSE event type | All SSE consumers |
| `step` | `string \| null` | `session.current_step` — detected from Claude text | PipelineDAG — which node is active |
| `message` | `string` | Full text block from Claude's assistant message | InfoBubble action text (truncate to 60 chars) |

The `progress` event `message` is a full text block from Claude (can be multi-line, multi-sentence). InfoBubble should truncate to the first 60 characters + "...".

There is **no separate short "action text" field** in the current SSE schema — the full message is what's available. [VERIFIED: session.py `_route_stream_json_line`]

**Step name detection:** The gateway detects the current step by scanning the message text for one of the 6 `PIPELINE_STEPS` strings. This means `step` can be `null` for messages that don't mention a step name. PipelineDAG must handle `step: null` gracefully (do not update any node, or update the last known active step).

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `framer-motion` import from root | `framer-motion/react` subpath import | 2025 (v12) | React-specific APIs moved to subpath; root export is now vanilla JS |
| `framer-motion` package name | Both `framer-motion` (12.38.0) and `motion` (12.38.0) are current | 2025 | `motion` depends on `framer-motion`; for React projects install `framer-motion` directly |
| CSS `overflow: hidden` on 3D containers | Always use `overflow: visible` for `preserve-3d` contexts | Browser behavior — always was this way | Common gotcha when building 3D carousels |

**Deprecated/outdated:**
- Importing `motion` from `'framer-motion'` root: technically still works for some exports but breaks React-specific APIs in v12 — use `'framer-motion/react'`

---

## UI Spec Reference

The `03-UI-SPEC.md` exists and is approved [VERIFIED: file present at `.planning/phases/03-visual-layer/03-UI-SPEC.md`]. It is the authoritative source for:

- Exact color values per node status (glow colors, tint backgrounds)
- Framer Motion spring configs (prescriptive — executors must follow exactly)
- CSS carousel transform math (`getCardStyle` function)
- Agent icon assignments (Hammer/Wrench/SlidersHorizontal/Palette/ShieldCheck/Rocket)
- Component inventory (all new files with paths)
- Copywriting contract (all user-facing strings)
- Accessibility contract (ARIA roles, keyboard nav, `prefers-reduced-motion` requirements)

Plans should reference `03-UI-SPEC.md` for all pixel-level decisions. Research covers only technical feasibility and integration points.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Node.js / npm | framer-motion install | ✓ | (in ui-src environment) | — |
| `framer-motion` on npm | D-24 animation | ✓ | 12.38.0 | — |
| Lucide React | Agent icons | ✓ | 1.8.0 (installed) | — |
| `themes/*.json` files | Carousel data | ✓ | 13 files confirmed | — |
| Gateway `/ui/themes` endpoint | `useThemeList` hook | ✗ (not yet added) | — | Cannot serve themes; must be built in Wave 0 or Wave 1 of this phase |

**Missing dependencies with no fallback:**
- Gateway `/ui/themes` endpoint — blocks carousel data loading; must be implemented before carousel can display themes. This is a backend task in Wave 0 or Wave 1.

**Missing dependencies with fallback:**
- None.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `framer-motion/react` subpath export provides `motion`, `AnimatePresence`, `useReducedMotion` — same as `motion/react` | Standard Stack | Low — both packages are at 12.38.0 and `framer-motion` has a `./react` export confirmed via `npm view framer-motion exports` |
| A2 | `useElapsedTimer` as a simple `setInterval` hook is sufficient for "(12s)" display | Code Examples | Low — 1-second precision is all that's needed; `performance.now` not required |
| A3 | Pointer events API (drag detection) works inside Splunk Web's iframe/page context | Pattern 7 | Medium — Splunk Web may intercept pointer events on its own drag handlers; verify during implementation |
| A4 | `request.app.state.project_root` attribute name in `/ui/themes` endpoint | Gateway: New Endpoint | Medium — may need to use `session_manager._project_root` instead; check `main.py` lifespan |
| A5 | Theme question detection: Theme Builder's `AskUserQuestion` options will have labels matching theme `name` fields exactly | QuestionForm extension | Medium — depends on how Theme Builder agent formats question options; if names differ, detection fails |
| A6 | `useReducedMotion()` is available from `framer-motion/react` v12 | Pattern 4 | Low — Framer Motion has included this hook since v5; confirmed in v12 docs |

---

## Open Questions

1. **`app.state.project_root` vs `session_manager._project_root`**
   - What we know: `main.py` sets `app.state.session_manager`; `session_manager` has `_project_root`
   - What's unclear: Whether `project_root` is separately set on `app.state` in lifespan
   - Recommendation: Read `main.py` lifespan before implementing `/ui/themes`; use the correct attribute

2. **Theme Builder question option format**
   - What we know: `AskUserQuestion` returns `questions[].options[].label` strings
   - What's unclear: Whether Theme Builder formats options as exact theme names (e.g., "Ocean Glass Dark") or display aliases
   - Recommendation: Check `.claude/agents/theme-builder.md` or `.claude/commands/` for how Theme Builder structures its AskUserQuestion calls; if uncertain, add a fallback that checks if the question text contains "theme"

3. **SSE `step: null` handling in PipelineDAG**
   - What we know: `session.current_step` starts as `None` and is only updated when Claude's text mentions a step name
   - What's unclear: Early progress events before any step is mentioned will have `step: null`
   - Recommendation: PipelineDAG tracks `lastActiveStep` in local state; if SSE `step` is null, info bubble shows on `lastActiveStep` or no bubble shows

---

## Sources

### Primary (HIGH confidence)
- [VERIFIED: npm registry] — `framer-motion` v12.38.0, `motion` v12.38.0 package metadata
- [VERIFIED: codebase] — `workflowStore.ts`, `session.py`, `router.py`, `QuestionForm.tsx`, `StepItem.tsx`, `themes/ocean-glass.json`, `package.json`
- [CITED: motion.dev/docs/react-motion-component] — motion component variants, animate prop, state-based animation
- [CITED: motion.dev/docs/react-upgrade-guide] — framer-motion → motion migration, import path changes

### Secondary (MEDIUM confidence)
- [CITED: 3dtransforms.desandro.com/carousel] — CSS perspective carousel pattern (rotateY + translateZ)
- [CITED: motion.dev/docs] — AnimatePresence exit animation pattern

### Tertiary (LOW confidence)
- WebSearch results — Framer Motion v12 React 19 compatibility (corroborated by npm registry inspection)

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — `framer-motion` v12.38.0 verified via npm registry; React 19 compatibility confirmed; existing deps all verified in `package.json`
- Architecture: HIGH — all integration points verified by reading actual source files (`workflowStore.ts`, `session.py`, `QuestionForm.tsx`, `App.tsx`)
- Pitfalls: MEDIUM — CSS 3D overflow, Framer Motion layout conflicts, and SVG strokeWidth issues are well-documented gotchas; SSE schema pitfalls verified from source

**Research date:** 2026-04-13
**Valid until:** 2026-05-13 (stable stack; framer-motion v12 unlikely to break)
