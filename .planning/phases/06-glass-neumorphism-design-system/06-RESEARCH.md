# Phase 6: Glass Neumorphism Design System - Research

**Researched:** 2026-04-13
**Domain:** CSS design system — Tailwind v4 custom property overrides, CSS glass utility classes, hardcoded hex elimination
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- Use `backdrop-filter: blur(12px)` with semi-transparent backgrounds for frosted glass
- Moderate glass intensity: blur 12px, background opacity 60-70%
- Apply glass treatment to ALL surfaces: cards, sidebar, modals, tooltips, inputs
- 1px top-left white border at 8% opacity for glass edge illusion
- Ocean blue primary: `oklch(0.55 0.15 230)` (~#2E7DA8)
- Override shadcn CSS custom properties in `index.css` `.dark` block — single source of truth
- Linear top-to-bottom background gradient: dark blue-gray (#0F1A24) at top fading to pure black (#0A0A0F) at bottom
- 3 accent shades: light (hover/focus), medium (primary), dark (pressed/active)
- Layered box-shadows with blue-tinted outer glow: `0 4px 24px rgba(30,80,120,0.15)`
- 3 elevation tiers: flat (0), raised (cards/panels), floating (modals/tooltips)
- Replace `ring-1 ring-foreground/10` on cards with glass border
- Drop light mode entirely — remove `:root` light theme block
- Both CSS token overrides AND glass utility classes
- Big-bang rollout — all surfaces in one phase
- Create `glass.css` with glass utility classes, imported in `index.css`
- Replace ALL hardcoded hex colors with CSS custom properties or Tailwind token classes

### Claude's Discretion

None — discussion stayed within phase scope.

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| VR-01 | UI uses glass neumorphism style with frosted glass panels, subtle shadows, and translucent surfaces | glass.css utility classes (.glass-panel, .glass-input, .glass-modal, .glass-tooltip) implement this; backdrop-filter + rgba backgrounds are the mechanism |
| VR-02 | Color palette uses gradients of black, gray, ocean blue, and light gray throughout all views | Overriding `.dark` block CSS custom properties in index.css propagates the new palette to all shadcn components automatically |
| VR-03 | All existing components (sidebar, health dot, buttons, cards, inputs) updated to match the new glass neumorphism aesthetic | 32 files contain 192 hardcoded hex instances; the hex replacement map in UI-SPEC is the complete inventory |
</phase_requirements>

---

## Summary

Phase 6 is a pure visual redesign with no new features, no new dependencies, and no architectural changes. The work divides cleanly into two parallel tracks: (1) CSS infrastructure changes in `index.css` and the new `glass.css` file, and (2) hardcoded hex elimination across 32 component files.

The codebase uses Tailwind v4 with OKLCH-based CSS custom properties inside a `.dark` block in `src/index.css`. Shadcn components consume these tokens automatically via `bg-card`, `text-foreground`, `border-border`, etc. The token override strategy works by simply replacing the values inside the `.dark` block — every shadcn component inherits the new palette without any component-level changes, except where hardcoded hex colors bypass the token system.

The hardcoded hex problem is pervasive: **192 hardcoded hex instances across 32 files**. These were intentional during initial build (before a design system was in place) and now all need systematic replacement. The UI-SPEC's "Hardcoded Hex Replacement Map" is authoritative and complete — the planner should treat it as the work definition for the component editing track.

**Primary recommendation:** Execute in two ordered waves: Wave 0 creates the CSS infrastructure (glass.css + index.css token overrides), Wave 1 replaces hardcoded hex in all components. Wave 0 must complete before Wave 1 so the token classes exist when components are edited.

---

## Standard Stack

### Core (already installed — no new dependencies)
[VERIFIED: codebase grep]

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Tailwind CSS | ^4.2.2 | Utility class generation + CSS custom property tokens | Already installed; v4's `@theme inline` block + CSS variables is the canonical way to extend shadcn tokens |
| shadcn/ui | base-nova / neutral | Component library consuming CSS tokens | Already initialized; all components use `--background`, `--card`, `--border` etc. automatically |
| `backdrop-filter` CSS | native | Frosted glass blur effect | Browser-native — no library needed; supported in all modern browsers including those used in Splunk Web |

### No New Dependencies Required
[VERIFIED: codebase scan]

This phase requires zero new npm packages. All needed capabilities exist:
- `backdrop-filter: blur()` is native CSS
- Tailwind v4 already supports arbitrary CSS custom properties via `@theme inline`
- All glass effect properties (rgba backgrounds, box-shadow, border) are native CSS

---

## Architecture Patterns

### Recommended File Structure After Phase 6

```
ui-src/src/
├── index.css              # Modified: remove :root block, update .dark tokens, import glass.css
├── glass.css              # NEW: .glass-panel, .glass-input, .glass-modal, .glass-tooltip, .bg-app-gradient
├── components/
│   ├── layout/
│   │   ├── AppShell.tsx   # Modified: bg-[#141A1E] → bg-app-gradient
│   │   ├── Sidebar.tsx    # Modified: bg-[#141A1E] → glass-panel
│   │   └── NavItem.tsx    # Modified: all hardcoded hex → token classes
│   ├── health/
│   │   ├── HealthDot.tsx  # Modified: hardcoded status hex → CSS var()
│   │   └── GatewayBanner.tsx # Modified: hardcoded hex → token classes
│   ├── ui/
│   │   ├── card.tsx       # Modified: ring-1 ring-foreground/10 → no ring (glass-panel applied by users)
│   │   └── input.tsx      # No change needed (already uses token classes)
│   ├── workflow/          # 12 files — all need hardcoded hex replacement
│   ├── pipeline/          # 4 files — use CSS var() for inline styles
│   ├── settings/          # 2 files — hardcoded hex replacement
│   └── themes/            # 4 files — hardcoded hex replacement
└── views/                 # 4 files — hardcoded hex replacement
```

### Pattern 1: CSS Token Override (`.dark` block)

**What:** Replace the entire `.dark` block in `index.css` with new OKLCH ocean blue values.

**When to use:** For any color that shadcn components consume via `bg-card`, `text-foreground`, `border-border`, etc.

**Example:**
```css
/* Source: 06-UI-SPEC.md Color Contract — verified from codebase */
.dark {
    --background: oklch(0.09 0.01 230);
    --foreground: oklch(0.93 0.005 210);
    --card: oklch(0.14 0.015 220);
    --primary: oklch(0.55 0.15 230);
    --border: oklch(1 0 0 / 8%);
    --ring: oklch(0.55 0.15 230);
    /* ... full table in UI-SPEC */

    /* Semantic extras (NOT shadcn tokens — additional custom props) */
    --color-status-connected: oklch(0.62 0.15 152);
    --color-status-connecting: oklch(0.65 0.14 55);
    --color-status-error: oklch(0.55 0.22 25);
    --color-step-idle: oklch(0.40 0.01 215);
    --color-step-running: oklch(0.65 0.14 55);
    --color-step-complete: oklch(0.62 0.15 152);
    --color-step-error: oklch(0.55 0.22 25);
    --color-link-blue: oklch(0.62 0.16 235);
}
```

### Pattern 2: Glass Utility Classes (`glass.css`)

**What:** New CSS file with four utility classes implementing different surface intensities.

**When to use:** Applied directly in component `className` props to replace hardcoded background hex values on panels, inputs, modals, tooltips.

**Example:**
```css
/* Source: 06-UI-SPEC.md Glass Utility Classes */
.glass-panel {
    backdrop-filter: blur(12px);
    background: rgba(15, 26, 36, 0.65);
    border: 1px solid rgba(255, 255, 255, 0.08);
    box-shadow: 0 4px 24px rgba(30, 80, 120, 0.15);
}

.glass-input {
    backdrop-filter: blur(8px);
    background: rgba(15, 26, 36, 0.70);
    border: 1px solid rgba(255, 255, 255, 0.08);
}

.glass-modal {
    backdrop-filter: blur(16px);
    background: rgba(10, 10, 15, 0.80);
    border: 1px solid rgba(255, 255, 255, 0.10);
    box-shadow: 0 8px 40px rgba(30, 80, 120, 0.25);
}

.glass-tooltip {
    backdrop-filter: blur(8px);
    background: rgba(10, 10, 15, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.08);
    box-shadow: 0 2px 12px rgba(30, 80, 120, 0.20);
}

/* Page background gradient — replaces bg-[#141A1E] on AppShell */
.bg-app-gradient {
    background: linear-gradient(180deg, #0F1A24 0%, #0A0A0F 100%);
    min-height: 100vh;
}
```

### Pattern 3: Hardcoded Hex Replacement (Tailwind token classes)

**What:** Replace every `text-[#E8EEF2]`, `bg-[#1E2428]`, `border-[#2E373E]` etc. with the corresponding Tailwind token class or CSS var reference.

**When to use:** Every component that currently uses hardcoded hex. The UI-SPEC Hardcoded Hex Replacement Map is the authoritative source.

**Key mappings:**
```
bg-[#141A1E]     → bg-app-gradient (AppShell, PipelineDAG) or glass-panel (Sidebar)
bg-[#1E2428]     → glass-panel (cards, panels, dialogs, form areas)
bg-[#272E34]     → bg-secondary (inputs, scroll buttons)
text-[#E8EEF2]   → text-foreground
text-[#8A9BA8]   → text-muted-foreground
text-[#62929E]   → text-sidebar-primary
border-[#2E373E] → border-border
bg-[#3DA97C]     → bg-[var(--color-status-connected)]
bg-[#C0392B]     → bg-destructive
focus-visible:border-[#62929E] → focus-visible:ring-1 focus-visible:ring-ring
```

### Pattern 4: Inline Style Hex Replacement (SVG / style prop components)

**What:** Several components use inline `style={}` props for hex values — PipelineNode, NodeConnector, InfoBubble, ThemeCarousel, ThemeCard. These cannot use Tailwind classes. Use CSS `var()` references instead.

**When to use:** When a component uses `style={{ color: '#62929E' }}` or similar inline hex.

**Example:**
```tsx
// Before
style={{ color: '#62929E' }}
style={{ backgroundColor: '#1E2428', border: '1px solid #62929E' }}

// After
style={{ color: 'var(--color-sidebar-primary)' }}
style={{ backgroundColor: 'rgba(15,26,36,0.65)', border: '1px solid var(--border)' }}
```

**Note for PipelineNode:** The hardcoded hex values live in TypeScript constant objects (`RING_COLOR`, `FILL_TINT`, `ICON_COLOR`, `LABEL_COLOR`, `GLOW_FILTER`). These must be updated to reference CSS custom property strings via `getComputedStyle` or changed to use the standard semantic variable names.

### Anti-Patterns to Avoid

- **Applying `glass-panel` to `card.tsx` directly:** The shadcn `Card` component uses `ring-1 ring-foreground/10` which conflicts with the glass border. Remove the ring and let consumers add `glass-panel` via `className`. The UI-SPEC already accounts for this — card.tsx's base `ring-1 ring-foreground/10` is replaced, and glass classes are applied at the call site.
- **Using `backdrop-filter` without a semi-transparent background:** `backdrop-filter: blur()` has no visual effect if the element is fully opaque. The background must use `rgba()` or equivalent.
- **Applying `glass-panel` to elements without a stacking context:** `backdrop-filter` creates a new stacking context; make sure z-index ordering in Sidebar and dialogs is compatible. Current z-index values (Sidebar: z-40, dialogs: Radix default ~50+) are fine.
- **Forgetting `@import "./glass.css"` in index.css:** The glass utility classes are only available if imported. The import order matters — must come after `@import "tailwindcss"` so Tailwind processes the file.
- **Leaving `:root` light theme block:** The user decision is to remove `:root` entirely and keep only `.dark`. The app uses the `dark` class on the html/body (Splunk injects this). Leaving `:root` means some tokens fall back to the light theme defaults unexpectedly.
- **Forgetting `@theme inline` entries for new semantic custom props:** The `--color-status-*` and `--color-step-*` properties added to `.dark` also need `@theme inline` registrations if they are to be used as Tailwind `bg-*` utilities. If used only as `var()` references in className strings (e.g., `bg-[var(--color-status-connected)]`), no `@theme inline` entry is required.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Glass blur effect | Custom blur simulation | Native `backdrop-filter: blur()` | Browser handles compositing correctly; hand-rolled blur (canvas, filter) would be slower and visually incorrect |
| Color token distribution | Per-component theme prop system | CSS custom properties in `.dark` block | shadcn already reads these; changing the `.dark` block values propagates to every component automatically |
| Design token management | Custom JS token object | CSS custom properties | Zero runtime cost; works with Tailwind's `var()` in class strings; no additional abstraction needed |
| Gradient background | React component | CSS utility class `bg-app-gradient` | Simpler — one class on AppShell |

---

## Complete File Inventory (32 files with hardcoded hex)

[VERIFIED: grep across codebase — 192 hex instances in 32 files]

### CSS Files (Wave 0)
| File | Change |
|------|--------|
| `src/index.css` | Remove `:root` block; replace `.dark` block values; add semantic color vars; add `@import "./glass.css"` |
| `src/glass.css` | NEW — create with 4 glass utility classes + `bg-app-gradient` |

### Layout (Wave 1)
| File | Hex Count | Primary Changes |
|------|-----------|----------------|
| `AppShell.tsx` | 1 | `bg-[#141A1E]` → `bg-app-gradient` on wrapper div |
| `Sidebar.tsx` | 3 | `bg-[#141A1E]` → `glass-panel`; logo text hex → token classes |
| `NavItem.tsx` | 6 | Active border, bg, icon, label — all → token classes |

### Health (Wave 1)
| File | Hex Count | Primary Changes |
|------|-----------|----------------|
| `HealthDot.tsx` | 5 | Status dot colors → CSS var(); badge text → `text-muted-foreground` |
| `GatewayBanner.tsx` | 4 | Alert bg/border/text → token classes |

### Views (Wave 1)
| File | Hex Count | Primary Changes |
|------|-----------|----------------|
| `LogsView.tsx` | 15 | Header text, card bg/border, link hover border — all → token classes |
| `ThemesView.tsx` | 2 | Header text → token classes |
| `SettingsView.tsx` | 2 | Header text → token classes |
| `PipelineView.tsx` | 0 | No changes needed |

### Workflow (Wave 1)
| File | Hex Count | Primary Changes |
|------|-----------|----------------|
| `WorkflowRunner.tsx` | 6 | Header text, run panel bg/border, error panel → token classes |
| `CommandPalette.tsx` | 2 | Header text, empty state → token classes |
| `CommandItem.tsx` | 6 | Selected/hover states, focus outline, text → token classes |
| `ArgumentInput.tsx` | 5 | Input bg/border/text, button bg → token classes |
| `StepList.tsx` | 1 | Header text → `text-foreground` |
| `StepItem.tsx` | 10 | Status dot/badge/card colors → CSS var() |
| `LogTerminal.tsx` | 5 | Container bg, border, log line colors, jump button → token classes |
| `AbortButton.tsx` | 1 | Button border/text → `border-destructive text-destructive` |
| `AbortDialog.tsx` | 6 | Content bg/border, button styles → token classes + glass-modal |
| `QuestionForm.tsx` | 12 | Form bg/border, checkbox, select, textarea, button → token classes |
| `OutputCard.tsx` | 6 | Card bg/border, copy button colors → token classes |
| `DeployButton.tsx` | 7 | All deploy states (default/loading/success/error) → token classes |
| `RunHistory.tsx` | 2 | Header text, empty state → token classes |
| `RunHistoryItem.tsx` | 8 | Status badge colors → CSS var() |

### Settings (Wave 1)
| File | Hex Count | Primary Changes |
|------|-----------|----------------|
| `SettingsForm.tsx` | 12 | Card bg/border, inputs, buttons, toast → token classes |
| `AgentList.tsx` | 10 | Card bg/border, agent text/icon colors → token classes |

### Pipeline (Wave 1 — requires CSS var() in inline styles)
| File | Hex Count | Primary Changes |
|------|-----------|----------------|
| `PipelineDAG.tsx` | 4 | Container bg/border, heading, idle text → token classes |
| `PipelineNode.tsx` | 17 | Status color maps (RING_COLOR, FILL_TINT, etc.) → CSS var() strings |
| `NodeConnector.tsx` | 2 | Framer Motion variant stroke values → CSS var() |
| `InfoBubble.tsx` | 6 | Bubble bg/border, arrow colors → CSS var() |

### Themes (Wave 1)
| File | Hex Count | Primary Changes |
|------|-----------|----------------|
| `ThemeCarousel.tsx` | 7 | Button borders, text, dot colors → token classes / CSS var() |
| `ThemeCard.tsx` | 7 | Card bg/border, select button → token classes / CSS var() |
| `CarouselInline.tsx` | 3 | Container bg, prompt text, confirmation text → token classes |
| `MiniDashPreview.tsx` | 9 | Fallback colors only — these are theme-driven defaults, keep as fallbacks |

---

## Common Pitfalls

### Pitfall 1: `card.tsx` ring vs. glass-panel conflict
**What goes wrong:** `card.tsx` has `ring-1 ring-foreground/10` baked in. If `.glass-panel` is added to the card via className AND the ring remains, the ring draws over the glass border, creating a double-border visual.
**Why it happens:** The ring is part of the base shadcn Card styling; glass-panel adds its own border.
**How to avoid:** Remove `ring-1 ring-foreground/10` from `card.tsx` base styles. Glass-panel's `1px solid rgba(255,255,255,0.08)` replaces it. Alternatively, cards that get glass-panel should pass `className="glass-panel [&]:ring-0"` but the cleaner approach is removing the ring from the base component.
**Warning signs:** Double-border visible on cards in browser devtools.

### Pitfall 2: `backdrop-filter` not visible in Splunk's iFrame context
**What goes wrong:** Splunk serves the React app inside an iFrame or within a page that may suppress `backdrop-filter` if the element has no visible background behind it.
**Why it happens:** `backdrop-filter` blurs what is BEHIND the element. If the element sits on a solid-color background (which is the case here — the page gradient is behind everything), the blur effect is subtle but still correct. The glass effect primarily comes from the rgba transparency + border + shadow, not the blur alone.
**How to avoid:** This is not a blocking issue. The visual effect still works on a gradient background. The UI-SPEC has designed for this: the 60% background opacity ensures the gradient shows through.
**Warning signs:** If blur appears absent, check that `backdrop-filter: blur(12px)` is not being overridden by a parent `overflow: hidden` — Tailwind v4's `overflow-hidden` can clip the blur in some configurations.

### Pitfall 3: Framer Motion's `animate` prop receiving CSS var() strings
**What goes wrong:** `NodeConnector.tsx` uses Framer Motion's `variants` to animate `stroke` values. If `stroke` is set to a CSS var() string (e.g., `stroke: 'var(--border)'`), Framer Motion cannot interpolate between CSS variable references — it can only interpolate between concrete color values.
**Why it happens:** Framer Motion resolves values at animation time; CSS custom properties are resolved by the browser separately and Framer can't read them.
**How to avoid:** For `NodeConnector`, keep concrete hex/rgba values in the Framer variants but replace them with the new design system colors. Use `'rgba(255,255,255,0.08)'` (border) and `'oklch(0.55 0.15 230)'` (primary) as concrete values rather than var() references.
**Warning signs:** Connector animation shows no color transition or snaps between values.

### Pitfall 4: PipelineNode's inline style color constants
**What goes wrong:** `PipelineNode.tsx` defines its colors in TypeScript `Record<StepStatus, string>` objects (`RING_COLOR`, `FILL_TINT`, `ICON_COLOR`, etc.) and passes them as inline `style` props. These cannot be replaced with Tailwind classes.
**Why it happens:** SVG `stroke` and complex `filter` values must be inline styles — no Tailwind class equivalent.
**How to avoid:** Update the constant values from old hex to new hex equivalents (matching the new design system palette), not CSS var(). This is acceptable for the status-semantic colors (idle/running/complete/error) because these are data-driven and not user-themeable.
**Warning signs:** After editing, verify all 5 color maps are updated: RING_COLOR, FILL_TINT, ICON_COLOR, GLOW_FILTER, LABEL_COLOR — plus the hardcoded `#D4891A` in the spinning arc SVG circle.

### Pitfall 5: `index.css` import order
**What goes wrong:** If `@import "./glass.css"` is placed after `@theme inline {}` or in the wrong order, Tailwind v4 may not process the glass classes correctly.
**Why it happens:** Tailwind v4 uses CSS cascade layers; import order determines specificity.
**How to avoid:** Import order must be:
```css
@import "tailwindcss";
@import "tw-animate-css";
@import "shadcn/tailwind.css";
@import "@fontsource-variable/geist";
@import "./glass.css";   ← after all framework imports
```

### Pitfall 6: `MiniDashPreview.tsx` fallback hex values
**What goes wrong:** `MiniDashPreview.tsx` uses theme-driven colors (from the `ThemeData` object) with fallback hex values. The fallbacks `'#62929E'`, `'#1E2428'`, `'#141A1E'` are only used when the theme data is missing a field.
**Why it happens:** These are defensive fallbacks, not the design system colors.
**How to avoid:** Update the fallbacks to the new design system values: `seriesColors[0] ?? 'var(--primary)'`, `panelBg ?? 'rgba(15,26,36,0.65)'`, `dashBg ?? '#0F1A24'`. Since these are inline style strings, use concrete values, not var() references (inline style rendering is browser-native but `var()` in style attribute IS supported in modern browsers).
**Warning signs:** Carousel shows old teal on themes that don't define seriesColors.

---

## Code Examples

### Complete `glass.css` file
```css
/* Source: 06-UI-SPEC.md — Glass Utility Classes section */
.glass-panel {
    backdrop-filter: blur(12px);
    background: rgba(15, 26, 36, 0.65);
    border: 1px solid rgba(255, 255, 255, 0.08);
    box-shadow: 0 4px 24px rgba(30, 80, 120, 0.15);
}

.glass-input {
    backdrop-filter: blur(8px);
    background: rgba(15, 26, 36, 0.70);
    border: 1px solid rgba(255, 255, 255, 0.08);
}

.glass-modal {
    backdrop-filter: blur(16px);
    background: rgba(10, 10, 15, 0.80);
    border: 1px solid rgba(255, 255, 255, 0.10);
    box-shadow: 0 8px 40px rgba(30, 80, 120, 0.25);
}

.glass-tooltip {
    backdrop-filter: blur(8px);
    background: rgba(10, 10, 15, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.08);
    box-shadow: 0 2px 12px rgba(30, 80, 120, 0.20);
}

.bg-app-gradient {
    background: linear-gradient(180deg, #0F1A24 0%, #0A0A0F 100%);
    min-height: 100vh;
}
```

### `card.tsx` ring removal
```tsx
// Source: codebase read + UI-SPEC requirement to remove ring-1 ring-foreground/10
// Before:
className={cn(
    "group/card flex flex-col gap-4 overflow-hidden rounded-xl bg-card py-4 text-sm text-card-foreground ring-1 ring-foreground/10 ...",
    className
)}
// After (remove ring-1 ring-foreground/10):
className={cn(
    "group/card flex flex-col gap-4 overflow-hidden rounded-xl bg-card py-4 text-sm text-card-foreground ...",
    className
)}
// Glass border applied at call site via glass-panel class
```

### AppShell with gradient
```tsx
// Source: codebase read (current: bg-[#141A1E])
// Before:
<div className="min-h-screen bg-[#141A1E]">
// After:
<div className="min-h-screen bg-app-gradient">
```

### PipelineNode new color constants
```tsx
// Source: codebase read — these objects need updated values matching new palette
const RING_COLOR: Record<StepStatus, string> = {
    idle:     'var(--color-step-idle)',       // renders as oklch(0.40 0.01 215)
    running:  'var(--color-step-running)',    // renders as oklch(0.65 0.14 55)
    complete: 'var(--color-step-complete)',   // renders as oklch(0.62 0.15 152)
    error:    'var(--color-step-error)',      // renders as oklch(0.55 0.22 25)
}
// NOTE: CSS var() IS valid in inline style attributes (style={{ stroke: 'var(--color-step-idle)' }})
// This works in all modern browsers but NOT in Framer Motion animation values
```

### NodeConnector — concrete values for Framer Motion
```tsx
// Source: codebase read — Framer Motion cannot interpolate CSS var() strings
// Keep concrete values, but updated to new palette:
const connectorVariants = {
    idle:   { pathLength: 0, opacity: 0.3, stroke: 'rgba(255,255,255,0.08)' },
    active: { pathLength: 1, opacity: 1.0, stroke: 'oklch(0.55 0.15 230)' },
    // 'oklch(...)' IS valid as a Framer Motion color string — it can interpolate OKLCH
}
```

### HealthDot with CSS var()
```tsx
// Source: codebase read + UI-SPEC HealthDot spec
const dotColor =
    status === 'connected'
        ? 'bg-[var(--color-status-connected)]'
        : status === 'connecting'
            ? 'bg-[var(--color-status-connecting)] animate-health-pulse'
            : 'bg-destructive'
```

---

## State of the Art

| Old Approach | Current Approach | Impact |
|--------------|------------------|--------|
| Hardcoded hex in component className | CSS custom properties in `.dark` block | Design changes require CSS edits only, not component edits |
| Tailwind v3 separate config file | Tailwind v4 `@theme inline` in CSS | No `tailwind.config.js` needed; tokens live in CSS |
| Single opaque dark background | `backdrop-filter` glass with rgba backgrounds | Modern frosted glass aesthetic; better depth |
| shadcn default neutral dark theme | Ocean blue OKLCH-based palette | Brand identity |

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | CSS `var()` in `style={{ color: 'var(--x)' }}` inline style props works in the Splunk Web browser environment | Code Examples / PipelineNode | If Splunk's Chromium version is too old, var() in style props may not work — fallback is to use concrete hex values matching the new palette. Splunk 9.4 uses Chromium 114+ which fully supports this. |
| A2 | `oklch()` color strings are valid in Framer Motion animation values | Code Examples / NodeConnector | Framer Motion 12.x supports oklch interpolation [ASSUMED based on training data — if it fails, use fallback `rgba()` values instead] |
| A3 | `backdrop-filter: blur()` works inside Splunk Web's iFrame for the Splunk_Ninja app page | Common Pitfalls | No restriction found in Splunk documentation; standard iFrame restrictions don't block backdrop-filter. LOW risk. |

---

## Open Questions

1. **Framer Motion OKLCH interpolation support**
   - What we know: Framer Motion 12.x is installed; OKLCH is a modern color space
   - What's unclear: Whether `animate={{ stroke: 'oklch(...)' }}` interpolates correctly vs. snapping
   - Recommendation: Use concrete `rgba()` values in Framer Motion `variants` for `NodeConnector` to avoid any risk. OKLCH tokens work fine for non-animated colors.

2. **`glass-panel` on shadcn `Dialog` / `DialogContent`**
   - What we know: `DialogContent` in shadcn/Radix has its own background set via `--popover` token. The UI-SPEC says to use `glass-modal` on DialogContent.
   - What's unclear: Whether adding `className="glass-modal"` to `DialogContent` overrides the `bg-popover` that shadcn applies, or conflicts.
   - Recommendation: The glass-modal class uses a higher-specificity explicit `background` property. Since the component uses `bg-popover` (a Tailwind utility that sets `background-color`), and glass-modal's CSS rule comes later in the cascade (it's imported last), glass-modal wins. Verify in browser after implementation.

---

## Environment Availability

Step 2.6: SKIPPED — this phase is purely CSS and component edits. No external tools, services, or CLIs are required. The build tool (`vite`, `npm run build`) is already installed and functional.

---

## Validation Architecture

nyquist_validation is explicitly `false` in `.planning/config.json`. This section is omitted per spec.

---

## Security Domain

This phase introduces no authentication, no data handling, no user inputs, no API calls, and no new dependencies. The changes are purely cosmetic CSS/Tailwind token updates. Security domain is not applicable.

---

## Sources

### Primary (HIGH confidence)
- `06-UI-SPEC.md` (codebase) — complete glass contract, token table, component specs, hex replacement map
- `06-CONTEXT.md` (codebase) — locked decisions for glass implementation
- `src/index.css` (codebase) — verified current token structure and `.dark` block values
- All 32 component `.tsx` files (codebase) — verified current hardcoded hex usage (192 instances)
- `components.json` (codebase) — verified shadcn setup: base-nova/neutral/cssVariables
- `package.json` (codebase) — verified Tailwind v4.2.2, Framer Motion 12.38, Node 20

### Secondary (MEDIUM confidence)
- Tailwind v4 CSS custom properties pattern — verified via codebase `@theme inline` block usage

### Tertiary (LOW confidence)
- Framer Motion 12.x OKLCH interpolation support [ASSUMED] — see Assumptions Log A2

---

## Metadata

**Confidence breakdown:**
- CSS infrastructure (glass.css + token overrides): HIGH — all values are in UI-SPEC, mechanism is verified CSS
- Component hex replacement: HIGH — 32 files inventoried, hex replacement map is in UI-SPEC
- PipelineNode/NodeConnector inline style approach: MEDIUM — CSS var() in inline styles is standard but Framer Motion OKLCH is assumed
- Framer Motion color interpolation: LOW — not verified against Framer Motion 12.x docs

**Research date:** 2026-04-13
**Valid until:** 2026-05-13 (stable CSS/library stack — 30 days)
