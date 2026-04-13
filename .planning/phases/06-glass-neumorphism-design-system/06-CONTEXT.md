# Phase 6: Glass Neumorphism Design System - Context

**Gathered:** 2026-04-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Apply a unified glass neumorphism visual language across the entire Splunk Ninja UI. Every surface — sidebar, cards, inputs, buttons, modals, tooltips, health dot — renders with frosted glass translucency, ocean blue / black / gray palette, and layered depth shadows. All four views (Dashboards, Themes, Settings, Logs) must display the new aesthetic with zero unstyled or legacy elements.

</domain>

<decisions>
## Implementation Decisions

### Glass Effect Implementation
- Use `backdrop-filter: blur(12px)` with semi-transparent backgrounds for frosted glass — standard CSS with good browser support
- Moderate glass intensity: blur 12px, background opacity 60-70% — visible translucency but text stays crisp
- Apply glass treatment to ALL surfaces: cards, sidebar, modals, tooltips, inputs — consistent across every element
- 1px top-left white border at 8% opacity for glass edge illusion

### Color Palette & Token Strategy
- Ocean blue primary: `oklch(0.55 0.15 230)` (~#2E7DA8) — deep ocean blue, rich but not electric
- Override shadcn CSS custom properties in `index.css` `.dark` block — single source of truth, all shadcn components auto-update
- Linear top-to-bottom background gradient: dark blue-gray (#0F1A24) at top fading to pure black (#0A0A0F) at bottom
- 3 accent shades: light (hover/focus), medium (primary), dark (pressed/active) — derived via OKLCH lightness shifts

### Depth & Shadow System
- Layered box-shadows with blue-tinted outer glow: `0 4px 24px rgba(30,80,120,0.15)` — reinforces ocean blue theme
- 3 elevation tiers: flat (0), raised (cards/panels), floating (modals/tooltips)
- Replace existing `ring-1 ring-foreground/10` on cards with glass border (`1px solid rgba(255,255,255,0.08)`)
- Drop light mode entirely — remove `:root` light theme block, Splunk is always dark

### Rollout Strategy
- Both CSS token overrides AND glass utility classes — update tokens for global palette, add `glass-panel` / `glass-input` Tailwind utilities
- Big-bang rollout in this phase — design system is foundational, partial application looks broken
- Create `glass.css` with glass utility classes, imported in `index.css` — keeps glass logic separate from shadcn tokens
- Replace ALL hardcoded hex colors with CSS custom properties or Tailwind token classes — zero hardcoded hex should remain

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- shadcn/ui components: card, button, input, badge, dialog, select, checkbox, textarea, progress, scroll-area, tooltip, separator, alert, label
- Tailwind CSS v4 with OKLCH-based CSS custom properties
- Framer Motion already installed for animations
- Geist Variable font configured

### Established Patterns
- CSS custom properties in `index.css` with `.dark` block for dark theme tokens
- shadcn components use `cn()` utility for class merging
- Components use mix of Tailwind token classes (`bg-card`, `text-foreground`) and hardcoded hex (`#141A1E`, `#62929E`, `#8A9BA8`)
- Custom animations defined in `index.css` (`health-pulse`, `node-pulse`, `spin-ring`)

### Integration Points
- `index.css` — primary entry point for all CSS tokens and imports
- `AppShell.tsx` — top-level layout wrapper (`bg-[#141A1E]` needs replacement)
- `Sidebar.tsx` — fixed sidebar with `bg-[#141A1E]`, hardcoded hex for text/accent
- `HealthDot.tsx` — status colors (`#3DA97C`, `#D4891A`, `#C0392B`)
- `card.tsx` — shadcn Card uses `bg-card` and `ring-foreground/10` (needs glass treatment)
- All view files: PipelineView, ThemesView, LogsView, SettingsView

### Hardcoded Hex Colors to Replace
- `#141A1E` — dark background (AppShell, Sidebar)
- `#62929E` — teal accent (Sidebar logo)
- `#E8EEF2` — light text (Sidebar title)
- `#8A9BA8` — muted text (HealthDot label)
- `#3DA97C` — green/connected status
- `#D4891A` — amber/connecting status
- `#C0392B` — red/error status
- Various hex colors in workflow, pipeline, and theme components

</code_context>

<specifics>
## Specific Ideas

- Linear gradient background from dark blue-gray to black (user selected over radial or flat)
- Glass edge highlight: 1px top-left border at 8% opacity
- Blue-tinted shadows reinforce the ocean blue palette identity
- Separate `glass.css` file for glass-specific utilities, imported alongside shadcn tokens

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>
