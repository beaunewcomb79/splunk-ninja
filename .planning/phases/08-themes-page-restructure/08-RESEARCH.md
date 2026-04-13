# Phase 8: Themes Page Restructure - Research

**Researched:** 2026-04-13
**Domain:** React component refactor — horizontal scroll strip, parallax metadata animation, state machine, agent introspection
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- 2x current card size — bigger thumbnails showing more dashboard panel detail in the preview
- Metadata displayed below carousel: theme name, creation prompt (if stored in theme JSON), color count, series count, dark/light indicator
- Replace existing CSS perspective 3D carousel with Apple-style horizontal scroll strip — smooth snap scrolling, cards slide through with momentum
- Metadata populates below the selected theme in an animated parallax way — synchronized with card transitions as themes slide in and out
- "Create" and "Browse" as primary command buttons — same glass-panel card pattern as the Dashboards page CommandCard component
- Introspect the theme agent definition via `/ui/agents` endpoint at runtime — extract parameter hints from the agent's description to construct intelligent form fields
- Same fly-out pattern as Dashboards — buttons animate out, form slides in with Back button (reuse CommandForm pattern)
- Command buttons positioned below the carousel and metadata panel — secondary section with subtle divider

### Claude's Discretion

- Scroll strip momentum and snap behavior tuning
- Parallax animation timing and offset values
- MiniDashPreview sizing within the larger cards
- How to extract/present "creation prompt" from theme JSON metadata

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| TH-05 | Theme carousel significantly larger with bigger preview thumbnails | Resize `ThemeCard` 220×280 → 340×420; replace `ThemeCarousel` with `ThemeScrollStrip` using CSS `scroll-snap-type: x mandatory` |
| TH-06 | Theme metadata displayed below carousel — original prompt (if exists), stats, metadata | New `ThemeMetaPanel` component using `AnimatePresence key={selectedTheme.name}` for parallax swap; reads `theme.generation?.prompt`, `theme.generation?.model`, `theme.generation?.date`, `theme.seriesColors.length`, luminance-detect dark/light |
| TH-07 | Theme commands displayed as buttons — first buttons are "Create" and "Browse" | Reuse `CommandCard` / `CommandGrid` from Phase 7; hardcode "Create" and "Browse" as theme `CommandMeta` objects since `/ui/commands` only exposes `dash:studio` namespace |
| TH-08 | Theme page command forms inspect create command and theme agent definitions to construct intelligent forms | Fetch `/ui/agents`, find theme agent by name, extract `description` field; derive form field hints; fall back to single free-text input if endpoint unavailable |
</phase_requirements>

---

## Summary

Phase 8 is a pure front-end refactor with zero new dependencies. Every library required — Framer Motion 12.38, Lucide React 1.8, Zustand 5, Tailwind v4, shadcn/ui — is already installed and used in Phases 6 and 7.

The work has four distinct units: (1) replace `ThemeCarousel` with `ThemeScrollStrip` (flat horizontal scroll with CSS snap), (2) add `ThemeMetaPanel` with Framer Motion parallax swap animation, (3) add the command section below metadata using existing Phase 7 `CommandCard`/`CommandGrid` components, and (4) rewrite `ThemesView` to own a 3-state machine (`browse` / `form` / `running`) identical in structure to `DashboardsView`.

One non-obvious wrinkle: `/ui/commands` is filtered to `dash:studio` commands only — it does not serve theme commands. The theme "Create" and "Browse" buttons must be constructed as synthetic `CommandMeta` objects in `ThemesView`, not fetched from the command catalog. The `/ui/agents` endpoint does exist and returns agent name + description from YAML frontmatter — it does not expose structured parameter fields, so TH-08 form introspection is limited to parsing the `description` string for natural-language hints.

A second note: `scrollbar-hide` is not a built-in Tailwind v4 utility and is not yet defined in the project's CSS. It must either be added as a custom utility in `index.css` or `glass.css`, or implemented inline via `style={{ scrollbarWidth: 'none' }}` + `::-webkit-scrollbar { display: none }`.

**Primary recommendation:** Build in 3 plans — Plan 1: `ThemeScrollStrip` + enlarged `ThemeCard`/`MiniDashPreview`; Plan 2: `ThemeMetaPanel` + command section + `ThemesView` state machine; Plan 3: form introspection wire-up (TH-08). This matches the natural dependency order and keeps each plan focused.

---

## Standard Stack

### Core (all installed — no new dependencies)
[VERIFIED: package.json]

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| framer-motion | 12.38.0 | `AnimatePresence`, `motion.div`, `useReducedMotion` | Used in `PipelineNode.tsx`, `DashboardsView.tsx`, `CarouselInline.tsx` |
| lucide-react | 1.8.0 | `PlusCircle`, `Search`, `Terminal`, `ArrowLeft` icons | Established icon set — all required icons verified present |
| zustand | 5.0.12 | `useWorkflowStore` for themeList, `useGatewayStore` for gateway URL/token | Canonical state store |
| tailwindcss | 4.2.2 | Utility classes, CSS custom properties | Glass utilities in `glass.css`, tokens in `index.css` |
| react | 19.2.5 | Component framework | — |
| shadcn (Radix UI) | 4.2.0 | `Button`, `Input`, `Label`, `Select`, `Separator`, `Badge` | All these are already installed per `components.json` |

### No New Dependencies Required
[VERIFIED: all required icons and animation primitives already installed per package.json]

---

## Architecture Patterns

### File Structure Changes

```
src/
├── views/
│   └── ThemesView.tsx          REWRITE — owns 3-state machine (browse/form/running)
├── components/
│   └── themes/
│       ├── ThemeScrollStrip.tsx  NEW — replaces ThemeCarousel
│       ├── ThemeMetaPanel.tsx    NEW — animated metadata panel
│       ├── ThemeCard.tsx         MODIFY — resize to 340×420, scale MiniDashPreview
│       ├── MiniDashPreview.tsx   MODIFY — increase padding to 12px, scale KPI fonts
│       ├── ThemeCarousel.tsx     KEEP (used by CarouselInline in QuestionForm)
│       ├── CarouselInline.tsx    NO CHANGE — still references ThemeCarousel
│       └── PaletteSwatch.tsx     NO CHANGE
```

**Critical:** `ThemeCarousel.tsx` must NOT be deleted. `CarouselInline.tsx` imports it directly for the Q&A carousel during running workflows. The UI-SPEC removes it from `ThemesView` only — it lives on as an internal component.

### Pattern 1: ThemeScrollStrip — CSS Native Scroll Snap

Replace the 3D `preserve-3d` / `perspective` carousel with a flat horizontally-scrolling container.

```tsx
// Source: UI-SPEC 08-UI-SPEC.md, CSS scroll snap spec
<div
  ref={containerRef}
  className="flex flex-row gap-[16px] px-[16px] w-full overflow-x-auto"
  style={{
    scrollSnapType: 'x mandatory',
    scrollBehavior: 'smooth',
    scrollbarWidth: 'none',   // Firefox
  }}
  onKeyDown={handleKeyDown}
  tabIndex={0}
>
  {themes.map((theme, i) => (
    <div
      key={theme.name}
      style={{
        scrollSnapAlign: 'center',
        flexShrink: 0,
        opacity: i === selectedIndex ? 1 : 0.5,
        transform: i === selectedIndex ? 'scale(1)' : 'scale(0.88)',
        transition: 'transform 0.3s ease, opacity 0.3s ease',
      }}
    >
      <ThemeCard theme={theme} isCenter={i === selectedIndex} ... />
    </div>
  ))}
</div>
```

**Scrollbar hiding** requires both `style={{ scrollbarWidth: 'none' }}` (Firefox) AND a CSS rule for Chrome/Safari. Add to `glass.css`:

```css
.scroll-strip-hide-scrollbar::-webkit-scrollbar {
  display: none;
}
```

Or add a Tailwind custom utility in `index.css`:

```css
@utility scrollbar-hide {
  scrollbar-width: none;
  &::-webkit-scrollbar {
    display: none;
  }
}
```

The Tailwind v4 `@utility` directive is the correct pattern for custom utilities. [VERIFIED: Tailwind v4 docs via codebase convention]

**Programmatic scroll** for prev/next buttons and keyboard nav:

```tsx
const advance = (delta: number) => {
  const next = Math.max(0, Math.min(themes.length - 1, selectedIndex + delta))
  setSelectedIndex(next)
  const card = containerRef.current?.children[next] as HTMLElement | undefined
  card?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' })
}
```

`scrollIntoView({ inline: 'center' })` targets the correct card without calculating pixel offsets manually. [ASSUMED: browser support is sufficient for this use case — all modern browsers support `inline: 'center'`]

### Pattern 2: ThemeMetaPanel — Framer Motion key-swap Animation

The parallax metadata swap uses `AnimatePresence` with a `key` that changes on each theme selection. The exit and enter animations create the parallax feel without requiring custom scroll tracking.

```tsx
// Source: UI-SPEC 08-UI-SPEC.md ThemeMetaPanel Specification
<AnimatePresence mode="wait">
  <motion.div
    key={selectedTheme.name}
    initial={{ opacity: 0, y: 10 }}
    animate={{ opacity: 1, y: 0, transition: { type: 'spring', stiffness: 400, damping: 28 } }}
    exit={{ opacity: 0, y: -8, transition: { duration: 0.15, ease: 'easeIn' } }}
    className="glass-panel rounded-lg p-[24px]"
  >
    {/* metadata fields */}
  </motion.div>
</AnimatePresence>
```

`mode="wait"` ensures exit completes before enter begins — this is the "parallax" effect: content slides out upward then new content slides in from below. [VERIFIED: framer-motion AnimatePresence API — used identically in DashboardsView.tsx]

### Pattern 3: ThemesView State Machine

The state machine mirrors `DashboardsView` exactly. Key difference: the `browse` state shows carousel + metadata + command section stacked vertically; the `form` state hides them and shows `CommandForm`; the `running` state shows `PipelineDAG` + `LogPanel`.

```tsx
type ThemePageState = 'browse' | 'form' | 'running'
const [pageState, setPageState] = useState<ThemePageState>('browse')
const [selectedCommand, setSelectedCommand] = useState<CommandMeta | null>(null)
```

All SSE handling, abort, and answer logic is copied from `DashboardsView` — it is identical. The same `handleRun`, `handleAnswer`, `handleAbort`, `handleSSEEvent` pattern applies.

### Pattern 4: Synthetic Theme Commands (TH-07)

`/ui/commands` is filtered to `dash:studio` namespace — theme commands are NOT served by that endpoint. [VERIFIED: `load_commands()` in `introspect.py` uses `namespace_filter="dash/studio"` hardcoded]

Theme commands are constructed as static `CommandMeta` objects inside `ThemesView`:

```tsx
const THEME_COMMANDS: CommandMeta[] = [
  {
    name: 'theme:create',
    namespace: 'theme',
    slug: 'create',
    description: 'Create a new dashboard theme from a color palette or description.',
  },
  {
    name: 'theme:browse',
    namespace: 'theme',
    slug: 'browse',
    description: 'Browse and preview available dashboard themes.',
  },
]
```

These are passed directly to `CommandGrid` and `CommandCard`. `CommandCard` already handles `create` → `PlusCircle` icon and will need `Search` added to its icon map for `browse`. [VERIFIED: `CommandCard.tsx` COMMAND_ICONS map — `browse` slug is not present, needs addition]

### Pattern 5: Agent Introspection for Form Fields (TH-08)

`/ui/agents` returns a flat array of agent objects: `{ name, description, model, file }`. There are no structured parameter fields — only the agent's `description` string from YAML frontmatter.

The Theme Builder agent returns: `{ name: "Theme Builder", description: "Builds, applies, and creates color themes for Dashboard Studio dashboards with full visualization-aware color control.", model: "sonnet" }`.

This is not rich enough for automatic field generation. The correct TH-08 implementation is:

1. Fetch `/ui/agents` on `ThemesView` mount (similar to how `DashboardsView` fetches `/ui/commands`)
2. Find the agent whose `name` matches `"Theme Builder"` (or contains `"theme"` case-insensitive)
3. Use the agent `description` as supplementary helper text in the form (below the main argument input)
4. Fall back gracefully if `/ui/agents` is unavailable or no theme agent is found

The per-command placeholder text (`"Describe the theme you want to create..."`, `"Search for a theme..."`) and helper text (`"Describe the color palette, mood, or style..."`) are defined in the UI-SPEC Copywriting Contract and should be hardcoded by `slug` rather than derived from the agent description.

**The form fields themselves** (argument input + theme/app dropdowns) are the same `CommandForm` component used in `DashboardsView`, reused without changes. The "introspection" for TH-08 means using agent context to populate helper text, not generating new form field types.

### Anti-Patterns to Avoid

- **Deleting `ThemeCarousel.tsx`:** `CarouselInline.tsx` still imports it for Q&A during running workflows. Delete only the import from `ThemesView.tsx`, not the file itself.
- **Using `mode="sync"` in AnimatePresence for metadata:** `mode="wait"` is required for the key-swap parallax effect. `mode="sync"` runs enter and exit simultaneously — the "y: -8" exit and "y: 10" enter would overlap and cancel visually.
- **Fetching agents every render:** Fetch `/ui/agents` once on mount with the same `useEffect` pattern as command loading — guard with `agentsLoaded` local state or a `useRef` flag.
- **Applying scroll snap to the outer flex container:** `scroll-snap-type` must be on the scrollable container itself, not a parent. The container with `overflow-x-auto` is the snap root.
- **Using `ThemeData` type from workflowStore for generation fields:** `ThemeData` in `workflowStore.ts` does not declare a `generation` field. Either extend `ThemeData` to include `generation?: { prompt?: string; model?: string; date?: string }` or cast the fetched data appropriately in `ThemeMetaPanel`. [VERIFIED: workflowStore.ts ThemeData interface — generation field absent]

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Fly-out form animation | Custom CSS transitions | Framer Motion `AnimatePresence` + `motion.div` with Phase 7 variants | Variants are already defined and tested in `DashboardsView` |
| Command card grid | Custom grid component | `CommandGrid` + `CommandCard` from Phase 7 | Already handles auto-fill, icons, glass styling, disabled state |
| Form with contextual dropdowns | New form component | `CommandForm` from Phase 7 | Already handles app/theme/index dropdowns, focus management, Run CTA |
| SSE streaming and Q&A | New hook | `useSSEStream` + `handleSSEEvent` pattern from `DashboardsView` | Copy-adapt the handler — same SSE protocol |
| Luminance detection for dark/light badge | External library | Inline hex → RGB → relative luminance formula (W3C formula) | 4 lines of math, no dep needed |
| Back button | New pattern | Copy exact button markup from `CommandForm` / `DashboardsView` | Identical spec — same classes and icon |

---

## Common Pitfalls

### Pitfall 1: ThemeData Type Missing `generation`
**What goes wrong:** `ThemeMetaPanel` reads `theme.generation?.prompt` but TypeScript complains — `ThemeData` interface has no `generation` property.
**Why it happens:** The `ThemeData` type was defined before `generation` metadata was added to theme JSON files. Only 4 of 13 current themes have `generation` data.
**How to avoid:** Extend `ThemeData` in `workflowStore.ts`:
```ts
export interface ThemeData {
  // ... existing fields ...
  generation?: {
    prompt?: string
    model?: string
    date?: string
    source?: string
  }
}
```
**Warning signs:** TypeScript error `Property 'generation' does not exist on type 'ThemeData'`.

### Pitfall 2: `scrollbar-hide` Tailwind Class Missing
**What goes wrong:** Using `className="scrollbar-hide"` throws no error at build time (Tailwind v4 purges unknown utilities silently) but the scrollbar remains visible at runtime.
**Why it happens:** `scrollbar-hide` is not a built-in Tailwind v4 utility. It exists in the community plugin `tailwind-scrollbar-hide` which is NOT installed.
**How to avoid:** Add to `index.css` as a `@utility`:
```css
@utility scrollbar-hide {
  scrollbar-width: none;
  &::-webkit-scrollbar { display: none; }
}
```
Or use inline style: `style={{ scrollbarWidth: 'none' as React.CSSProperties['scrollbarWidth'] }}` + add `glass.css` rule for webkit.

### Pitfall 3: `browse` Command Not in CommandCard Icon Map
**What goes wrong:** `CommandCard` renders `Terminal` fallback icon for the `browse` command instead of `Search`.
**Why it happens:** `COMMAND_ICONS` in `CommandCard.tsx` doesn't include a `browse` entry — it was built for Dashboard commands.
**How to avoid:** Add `browse: Search` to `COMMAND_ICONS` in `CommandCard.tsx` when introducing theme commands. Import `Search` from `lucide-react`.
**Warning signs:** Browse button shows a terminal icon instead of a search icon.

### Pitfall 4: `mode="wait"` Absent on AnimatePresence for MetaPanel
**What goes wrong:** Exit and enter animations run simultaneously — the content flickers instead of sliding out then in.
**Why it happens:** Default AnimatePresence mode is `"sync"` (concurrent exit + enter).
**How to avoid:** Always use `mode="wait"` on `AnimatePresence` wrapping `ThemeMetaPanel`.

### Pitfall 5: `ThemeCarousel.tsx` Accidentally Deleted
**What goes wrong:** `CarouselInline.tsx` throws a module-not-found error at build time.
**Why it happens:** Phase 8 replaces `ThemeCarousel` in `ThemesView` — it's easy to assume the file is now dead.
**How to avoid:** Only remove the `import` of `ThemeCarousel` from `ThemesView.tsx`. The file stays. `CarouselInline` still depends on it.

### Pitfall 6: Selected Card Not Centered After Programmatic Scroll
**What goes wrong:** Prev/Next buttons advance the `selectedIndex` state but the card doesn't scroll to center visually — the DOM element isn't in view.
**Why it happens:** State change re-renders opacity/scale (CSS), but doesn't scroll the container.
**How to avoid:** In the `useEffect` watching `selectedIndex`, call `card.scrollIntoView({ behavior: 'smooth', inline: 'center' })`:
```tsx
useEffect(() => {
  const container = containerRef.current
  if (!container) return
  const card = container.children[selectedIndex] as HTMLElement | undefined
  card?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' })
}, [selectedIndex])
```

### Pitfall 7: `ThemesView` Running State Shares workflowStore With DashboardsView
**What goes wrong:** Starting a theme workflow from `ThemesView` corrupts the `DashboardsView` SSE state (steps, logLines, phase) because both pages read from the same `useWorkflowStore`.
**Why it happens:** `workflowStore` is a singleton Zustand store — all pages share the same running workflow state.
**How to avoid:** This is not a new issue — it already exists in v1 (there's only 1 concurrent session allowed per gateway). The existing guard in `/ui/run` returns 409 when a session is already active. `ThemesView` can use the same `workflowStore` safely because only one page can have an active session at a time. Navigating away from a running `ThemesView` session to `DashboardsView` will show the same DAG state — which is acceptable.

---

## Code Examples

### Luminance Detection for Dark/Light Badge

```tsx
// Source: W3C WCAG relative luminance formula
function getDarkLightLabel(hex: string): 'Dark' | 'Light' {
  const r = parseInt(hex.slice(1, 3), 16) / 255
  const g = parseInt(hex.slice(3, 5), 16) / 255
  const b = parseInt(hex.slice(5, 7), 16) / 255
  const toLinear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
  const L = 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b)
  return L < 0.2 ? 'Dark' : 'Light'
}
```

Handles standard 6-char hex (`#RRGGBB`). Call with `theme.backgrounds.dashboard`. If `backgrounds.dashboard` is not a hex color (e.g. `oklch(...)` or CSS gradient), fall back to `'Dark'` as the default.

### Agent Fetch in ThemesView

```tsx
// Fetch /ui/agents once on mount — same useEffect pattern as command loading in DashboardsView
const [agentDescription, setAgentDescription] = useState<string | null>(null)

useEffect(() => {
  if (!gatewayUrl || gwStatus !== 'connected') return
  fetch(`${gatewayUrl}/ui/agents`, {
    headers: { Authorization: `Bearer ${authToken}` },
    signal: AbortSignal.timeout(10000),
  })
    .then((res) => res.ok ? res.json() : null)
    .then((data: Array<{ name: string; description: string }> | null) => {
      if (!Array.isArray(data)) return
      const themeAgent = data.find((a) =>
        a.name.toLowerCase().includes('theme builder')
      )
      if (themeAgent) setAgentDescription(themeAgent.description)
    })
    .catch(() => {})
}, [gatewayUrl, gwStatus, authToken])
```

### ThemeScrollStrip Scroll Snap Container

```tsx
// Source: 08-UI-SPEC.md ThemeScrollStrip Visual Specification
<div
  ref={containerRef}
  className="flex flex-row overflow-x-auto gap-[16px] px-[16px] scrollbar-hide"
  style={{ scrollSnapType: 'x mandatory', scrollBehavior: 'smooth' }}
  tabIndex={0}
  onKeyDown={handleKeyDown}
  role="region"
  aria-label="Theme browser"
  aria-roledescription="carousel"
>
  {themes.map((theme, i) => (
    <div
      key={theme.name}
      style={{
        scrollSnapAlign: 'center',
        flexShrink: 0,
        opacity: i === selectedIndex ? 1 : 0.5,
        transform: i === selectedIndex ? 'scale(1.0)' : 'scale(0.88)',
        transition: 'transform 0.3s ease, opacity 0.3s ease',
      }}
    >
      <ThemeCard theme={theme} isCenter={i === selectedIndex} ... />
    </div>
  ))}
</div>
```

### useReducedMotion Integration

Follow the existing pattern in `PipelineNode.tsx`:
```tsx
const reduceMotion = useReducedMotion()

// For CSS transitions (ThemeCard scale/opacity):
const cardStyle = reduceMotion
  ? { opacity: i === selectedIndex ? 1 : 0.5 }           // no scale
  : { opacity: ..., transform: ..., transition: ... }

// For Framer Motion (ThemeMetaPanel):
const metaVariants = {
  initial: { opacity: 0, y: reduceMotion ? 0 : 10 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: reduceMotion ? 0 : -8 },
}
```

---

## Data Contract: ThemeData vs Gateway Response

The `ThemeData` interface in `workflowStore.ts` represents a subset of the full theme JSON. The gateway `/ui/themes` endpoint returns the raw theme JSON objects. The `generation` field exists on some themes but is NOT in `ThemeData`.

| Field | In ThemeData | In Theme JSON | Notes |
|-------|-------------|---------------|-------|
| `name` | yes | yes | Always present |
| `description` | yes (optional) | yes | Always present in current themes |
| `seriesColors` | yes | yes | 32 colors per theme |
| `status` | yes | yes | `critical`, `warning`, `healthy`, `info`, `unknown` |
| `backgrounds` | yes | yes | `dashboard`, `panel`, `header`, `border`, `accent`, `input` |
| `text` | yes | yes | `primary`, `secondary`, `muted`, `link` |
| `vizDefaults` | yes (optional) | yes | Present in some themes |
| `generation` | **NO** | yes (4/13 themes) | Must add to `ThemeData` for TH-06 |

**Action required:** Extend `ThemeData` in `workflowStore.ts` to include `generation?`. This is a backward-compatible additive change — the field is optional and existing code ignores it.

---

## Gateway Endpoint Reference

| Endpoint | Used By | Returns | Notes |
|----------|---------|---------|-------|
| `GET /ui/themes` | `useThemeList` hook | Full theme JSON array | Already implemented; returns raw files from `themes/` dir |
| `GET /ui/agents` | `ThemesView` (new, TH-08) | `[{ name, description, model, file }]` | Already implemented in `ui/router.py`; returns YAML frontmatter of `.claude/agents/*.md` |
| `GET /ui/commands` | `DashboardsView` | CommandMeta array | NOT used by ThemesView — theme commands are synthetic |
| `GET /ui/context` | `DashboardsView` / `ThemesView` | `{ apps, indexes }` | Reused by theme `CommandForm` for app/theme dropdowns |
| `POST /ui/run` | `ThemesView` (running state) | `{ session_id }` | Reused — same endpoint; theme commands need valid command name |

**Important:** `POST /ui/run` validates command against the `request.app.state.commands` cache. Since theme commands (`theme:create`, `theme:browse`) are NOT in that cache (only `dash:studio:*` commands are loaded), the gateway will reject them with 400.

This means: **the theme "Create" and "Browse" buttons cannot use the existing `/ui/run` + SSE workflow path** without either (a) expanding the gateway command namespace filter or (b) handling the 400 gracefully.

For v1.1 scope, the most pragmatic approach is one of:
- Map `theme:create` → `dash:studio:theme` (the closest existing command) in `handleRun` within `ThemesView`
- Or disable Run Workflow submission and show a "coming soon" / connect-to-CLI message in the form

This is a **Claude's Discretion** decision per the context. The planner should pick the pragmatic path.

---

## State Inventory (Phase 8 has no renames or migrations)

Step 2.5 SKIPPED — this is a greenfield component addition and partial rewrite. No string renames, data migrations, or runtime state affected.

---

## Environment Availability

Step 2.6 SKIPPED — Phase 8 has no external tool dependencies beyond the existing frontend stack. Node.js and the build tools are already confirmed working from prior phases.

---

## Validation Architecture

`nyquist_validation: false` in `.planning/config.json` — validation section omitted per instructions.

---

## Security Domain

Phase 8 introduces no new network endpoints, no new authentication flows, and no user-supplied data stored. The only new data display is theme metadata read from the gateway (already trusted). The agent description displayed in form helper text comes from the gateway (`/ui/agents`) — it is displayed as read-only text, not as HTML, so XSS risk is negligible when rendered inside a React `<p>` element.

No new ASVS categories apply beyond those already addressed in Phase 7.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `scrollIntoView({ inline: 'center' })` works correctly in the Splunk Web iframe context | Architecture Patterns, Pitfall 6 | Scroll centering may be off; fallback to `container.scrollLeft = cardOffset - centerOffset` manual calculation |
| A2 | Theme `backgrounds.dashboard` is always a valid 6-char hex string for luminance detection | Code Examples | Luminance defaults to 'Dark'; badge may show wrong label for non-hex themes |
| A3 | Mapping `theme:create` → `dash:studio:theme` is an acceptable gateway workaround for TH-07/TH-08 form submission | Gateway Endpoint Reference | If user/planner wants a real theme creation workflow, the gateway command filter needs expansion |

---

## Open Questions

1. **Can theme command forms submit via `/ui/run`?**
   - What we know: `/ui/run` validates against `dash:studio` commands only. `theme:create` will be rejected with 400.
   - What's unclear: Whether the planner should (a) map theme commands to an existing dash command, (b) expand the gateway filter, or (c) disable Run Workflow and show info text.
   - Recommendation: For v1.1, map "Create" → `dash:studio:theme` (the existing theme builder command) with the argument input as the prompt. This avoids any gateway changes and leverages the existing workflow.

2. **Should `ThemeCard` lose the "Select Theme" button after resize?**
   - What we know: The 3D carousel `ThemeCard` shows a "Select Theme" button only on the center card. In the new scroll strip, "selection" is implicit (center/focused card = selected). The metadata panel always shows the selected card's data.
   - What's unclear: Whether the button is still needed or if selecting a theme is now just scrolling to it.
   - Recommendation: Remove "Select Theme" button from the enlarged `ThemeCard` — in the scroll strip context, the selected card is the centered one. The button was only meaningful in the 3D carousel context where clicking center was ambiguous.

---

## Sources

### Primary (HIGH confidence)
- [VERIFIED: codebase] `ThemeCarousel.tsx`, `ThemeCard.tsx`, `MiniDashPreview.tsx`, `CarouselInline.tsx`, `useThemeList.ts` — direct inspection of component implementations
- [VERIFIED: codebase] `DashboardsView.tsx` — animation variants, state machine pattern, SSE handler — direct model for ThemesView rewrite
- [VERIFIED: codebase] `CommandCard.tsx`, `CommandForm.tsx`, `CommandGrid.tsx` — reuse contract confirmed
- [VERIFIED: codebase] `workflowStore.ts` — `ThemeData` interface missing `generation` field confirmed
- [VERIFIED: codebase] `agent-gateway/src/ui/router.py` — `/ui/agents` endpoint exists and returns `{name, description, model, file}`
- [VERIFIED: codebase] `agent-gateway/src/ui/introspect.py` — `load_commands()` filters to `dash/studio` namespace, confirming theme commands are not served
- [VERIFIED: codebase] `.claude/agents/theme-builder.md` frontmatter — `name: Theme Builder`, `description: "Builds, applies, and creates color themes..."`
- [VERIFIED: codebase] `themes/*.json` — 4 of 13 themes have `generation` metadata; `backgrounds.dashboard` is always a hex color in current themes
- [VERIFIED: codebase] `package.json` — no `tailwind-scrollbar-hide` plugin installed; `scrollbar-hide` class not defined
- [VERIFIED: codebase] `glass.css` — glass utility classes confirmed; `.bg-app-gradient` confirmed
- [VERIFIED: codebase] `PipelineNode.tsx` — `useReducedMotion` pattern confirmed for reference

### Secondary (MEDIUM confidence)
- [CITED: https://developer.mozilla.org/en-US/docs/Web/CSS/scroll-snap-type] CSS scroll snap API — `scroll-snap-type: x mandatory`, `scroll-snap-align: center`
- [CITED: https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollIntoView] `scrollIntoView` `inline: 'center'` — supported in all modern browsers
- [CITED: https://www.w3.org/TR/WCAG21/#dfn-relative-luminance] W3C relative luminance formula for dark/light detection

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all packages verified in package.json
- Architecture: HIGH — patterns verified from DashboardsView (Phase 7) and existing theme components
- Gateway integration: HIGH — endpoints confirmed in ui/router.py
- Pitfalls: HIGH — most derived from direct codebase inspection (missing generation type, missing browse icon, ThemeCarousel dep)
- Scroll snap behavior: MEDIUM — CSS behavior confirmed; edge cases in Splunk Web iframe context assumed-safe

**Research date:** 2026-04-13
**Valid until:** 2026-06-13 (stable stack — no moving parts)
