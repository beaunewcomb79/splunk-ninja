# Phase 36: Animated Construction Preview - Research

**Researched:** 2026-04-16
**Domain:** React CSS animations, skeleton UI patterns, state machine-driven visual transitions
**Confidence:** HIGH

## Summary

This phase adds a live skeleton dashboard preview that appears behind the running workflow overlay, giving users a real-time visual sense of build progress. The existing architecture provides all the primitives needed: the workflow overlay already blurs the form beneath it (`blur-sm brightness-50`), the `workflowStore` tracks per-step status with `StepState[]`, and theme data (`ThemeData` with `seriesColors`, `backgrounds`, `text`) is pre-loaded in the store before builds start.

The implementation requires: (1) a new `ConstructionPreview` component rendered in the blurred background layer, (2) a 5-state machine (`SKELETON` -> `STRUCTURED` -> `THEMED` -> `VALIDATED` -> `COMPLETE`) derived reactively from the existing `steps[]` array in `workflowStore`, and (3) CSS-only shimmer animations (no Framer Motion `layout` prop per locked constraint). The `MiniDashPreview` component already renders a mock dashboard with theme colors -- this exact pattern should be extended for the skeleton preview with the same panel structure (3 KPI panels, 1 chart, 1 table) but with shimmer animations and state-driven visual transitions.

**Primary recommendation:** Build a single `ConstructionPreview` component that reads `steps` and `argumentInput` from `workflowStore`, derives the construction phase via a pure function mapping step completions to the 5-state enum, and renders the skeleton with CSS transitions/animations only. Place it inside the already-blurred form container div, replacing the static blurred form as the visual background.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
No locked decisions -- discuss phase was skipped per autonomous workflow. Key constraints from STATE.md are binding:
- No Framer Motion `layout` prop on skeleton panels -- use CSS-only shimmer to avoid reflow thrashing alongside existing pipeline DAG motion.div nodes
- 5-phase state machine: SKELETON -> STRUCTURED -> THEMED -> VALIDATED -> COMPLETE

### Claude's Discretion
All implementation choices are at Claude's discretion -- discuss phase was skipped per autonomous workflow. Use ROADMAP phase goal, success criteria, and codebase conventions to guide decisions.

### Deferred Ideas (OUT OF SCOPE)
- Template-aware skeleton (actual panel count from prompt) -- hardcoded default skeleton is sufficient for v2.3
- Per-user build filtering
- Update/Fix/Publish button functionality
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PREV-01 | During build, the blurred background shows a dashboard skeleton with themed panels being assembled (CSS shimmer -> panels appear as agents complete) | Architecture Pattern 1 (ConstructionPreview component), Architecture Pattern 2 (CSS shimmer), Standard Stack (CSS animations) |
| PREV-02 | Skeleton panels use the selected theme colors (known at build start) for immediate visual connection | Architecture Pattern 3 (Theme extraction at build start from argumentInput + themeList in workflowStore) |
| PREV-03 | 5-phase state machine: skeleton -> structured (Builder done) -> themed (Theme Builder done) -> validated (Validator done) -> complete | Architecture Pattern 4 (State machine derivation from steps[]), Code Examples (deriveConstructionPhase) |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

- ID naming: `ds_`, `viz_`, `input_` prefixes
- Output naming: `<name>--<theme>--v<N>`
- Glass neumorphism design system: `glass-panel`, `glass-input`, `glass-modal` CSS classes
- Always validate before presenting output as complete: `python3 scripts/validate-dashboard.py <file>`
- No Framer Motion `layout` prop on skeleton panels (STATE.md constraint)
- Phase 34 renamed `apps/` to `projects/` -- all code uses `projects/` paths now

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| React | 19.2.5 | Component rendering | Already installed [VERIFIED: package.json] |
| Zustand | 5.0.12 | State management (workflowStore) | Already installed, all workflow state lives here [VERIFIED: package.json] |
| CSS @keyframes + transitions | N/A | Shimmer animation, state transitions | Constraint: no Framer Motion layout prop; CSS animations are zero-dependency and GPU-accelerated |
| Tailwind CSS | 4.2.2 | Utility classes for layout | Already installed [VERIFIED: package.json] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| Framer Motion | 12.38.0 | Entry/exit animations on the preview container ONLY | Already installed; use `motion.div` for fade-in of the preview container, NOT for individual panel layout transitions [VERIFIED: package.json] |
| Lucide React | 1.8.0 | Validation badge icon (ShieldCheck) | Already used for pipeline node icons [VERIFIED: PipelineDAG.tsx] |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| CSS shimmer | Framer Motion `layout` | Locked out by STATE.md constraint -- layout prop causes reflow thrashing with existing DAG nodes |
| Custom state machine library (XState) | Derived state from steps[] | Overkill -- state is a pure function of 6 existing step statuses, no side effects or guards needed |

**Installation:**
No new packages needed. All dependencies are already installed.

## Architecture Patterns

### Recommended Component Structure
```
src/
  components/
    workflow/
      ConstructionPreview.tsx    # NEW — skeleton preview with state-driven transitions
  index.css                      # ADD — @keyframes for shimmer animation
  views/
    DashboardsView.tsx           # MODIFY — render ConstructionPreview in blurred background layer
```

### Pattern 1: ConstructionPreview Component Placement

**What:** The skeleton preview replaces the static blurred form as the visual background during builds.

**When to use:** When `pageState === 'running'` in DashboardsView.

**Current layout structure** (DashboardsView.tsx lines 345-453):
```
<motion.div key="form">
  {/* Layer 1: blurred form (currently visible as background) */}
  <div className="blur-sm brightness-50 pointer-events-none select-none">
    <FormComponent ... />
  </div>

  {/* Layer 2: running overlay (pipeline DAG, Q&A, abort) */}
  {pageState === 'running' && (
    <motion.div className="absolute inset-0 z-20 ...">
      <PipelineDAG />
      ...
    </motion.div>
  )}
</motion.div>
```

**Proposed change:** Insert `ConstructionPreview` into the blurred layer alongside (or replacing) the form. The preview component renders BEHIND the running overlay (z-20) because it lives in the blurred layer (no z-index, naturally behind).

```tsx
{/* Layer 1: blurred background — skeleton replaces form when running */}
<div className={pageState === 'running' || pageState === 'interviewing'
  ? 'blur-sm brightness-50 pointer-events-none select-none' : ''}>
  {pageState === 'running' ? (
    <ConstructionPreview />
  ) : (
    <FormComponent ... />
  )}
</div>
```

This way the skeleton is visible through the blur as an ambient background, matching the requirement "blurred background behind the workflow overlay shows a live skeleton preview." [VERIFIED: DashboardsView.tsx line 356]

### Pattern 2: CSS-Only Shimmer Animation

**What:** A shimmer gradient animation that sweeps across skeleton panels to indicate loading state.

**Why CSS-only:** STATE.md constraint prohibits Framer Motion `layout` prop. CSS `@keyframes` + `background` shimmer is GPU-composited (runs on compositor thread), avoids React re-renders entirely, and cannot cause reflow thrashing with existing `motion.div` nodes in PipelineDAG.

**Implementation:**
```css
@keyframes skeleton-shimmer {
  0% { background-position: -200% 0; }
  100% { background-position: 200% 0; }
}

.skeleton-shimmer {
  background: linear-gradient(
    90deg,
    transparent 25%,
    rgba(255, 255, 255, 0.06) 50%,
    transparent 75%
  );
  background-size: 200% 100%;
  animation: skeleton-shimmer 2s ease-in-out infinite;
}
```

The shimmer overlays the panel's background color. In SKELETON state, panels have a muted base color + shimmer. In STRUCTURED state, shimmer stops and panels show sharp edges. [ASSUMED]

### Pattern 3: Theme Color Extraction at Build Start

**What:** Parse the selected theme name from `argumentInput` and look up full `ThemeData` from `themeList` in `workflowStore`.

**Available data flow:**
1. User selects theme in CreateForm -> appended as `--theme ocean-glass` to args string [VERIFIED: CreateForm.tsx line 53]
2. `handleRun()` calls `setArguments(args)` -> stored as `argumentInput` in workflowStore [VERIFIED: DashboardsView.tsx lines 181-182]
3. `themeList` is pre-cached in workflowStore via `useThemeList()` hook (called on DashboardsView mount) [VERIFIED: DashboardsView.tsx line 52, useThemeList.ts]
4. `ThemeData` contains `seriesColors`, `backgrounds`, `text`, `status` -- all the colors needed for the skeleton [VERIFIED: workflowStore.ts lines 36-50]

**Extraction pattern:**
```typescript
function extractBuildTheme(argumentInput: string, themeList: ThemeData[]): ThemeData | null {
  const match = argumentInput.match(/--theme\s+(\S+)/)
  if (!match) return null
  return themeList.find((t) => t.name === match[1]) ?? null
}
```

**Fallback:** When no theme is selected (or theme not found), use the glass design system defaults already defined in `MiniDashPreview.tsx`:
- `panelBg = 'rgba(15, 26, 36, 0.65)'` (glass-panel)
- `dashBg = '#0F1A24'`
- `color0 = 'oklch(0.55 0.15 230)'` (primary)
- `color1 = 'oklch(0.62 0.16 235)'` (link blue)
[VERIFIED: MiniDashPreview.tsx lines 22-30]

### Pattern 4: State Machine Derived from Steps Array

**What:** A pure function that maps the existing `steps[]` array (from `workflowStore`) to one of 5 construction phases.

**State machine:**
```
SKELETON -> STRUCTURED -> THEMED -> VALIDATED -> COMPLETE
```

**Trigger mapping (from STATE.md pending todo + success criteria):**

| Construction Phase | Trigger | How Detected |
|-------------------|---------|--------------|
| SKELETON | Build starts (first SSE event) | `phase === 'running'` (default state) |
| STRUCTURED | Builder agent completes | `steps.find(s => s.name === 'Builder')?.status === 'complete'` |
| THEMED | Theme Builder agent completes | `steps.find(s => s.name === 'Theme Builder')?.status === 'complete'` |
| VALIDATED | Validator agent completes | `steps.find(s => s.name === 'Validator')?.status === 'complete'` |
| COMPLETE | Workflow complete event | `phase === 'complete'` (from workflowStore) |

**Critical note on step ordering:** The pipeline runs Builder -> Optimizer -> Viz Tuner -> Theme Builder -> Validator -> Deploy. The construction preview only cares about 3 of these 6 steps (Builder, Theme Builder, Validator). The Optimizer and Viz Tuner completions are intermediate steps that don't change the construction phase -- the preview stays in STRUCTURED until Theme Builder finishes. [VERIFIED: INITIAL_STEPS in workflowStore.ts lines 75-82]

**Forward-only constraint:** The state machine must only advance forward. This is naturally enforced because step statuses in `workflowStore` never revert from 'complete' to 'running'. A step that was 'complete' stays 'complete'. [VERIFIED: updateStep in workflowStore.ts lines 234-252]

**Implementation as pure derived state:**
```typescript
type ConstructionPhase = 'SKELETON' | 'STRUCTURED' | 'THEMED' | 'VALIDATED' | 'COMPLETE'

function deriveConstructionPhase(
  steps: StepState[],
  workflowPhase: WorkflowPhase,
): ConstructionPhase {
  if (workflowPhase === 'complete') return 'COMPLETE'

  const stepStatus = (name: string) =>
    steps.find((s) => s.name === name)?.status

  if (stepStatus('Validator') === 'complete') return 'VALIDATED'
  if (stepStatus('Theme Builder') === 'complete') return 'THEMED'
  if (stepStatus('Builder') === 'complete') return 'STRUCTURED'

  return 'SKELETON'
}
```

### Pattern 5: Visual State Transitions (CSS-only)

**What:** Each construction phase maps to visual changes on the skeleton panels via CSS classes and inline styles.

| Phase | Visual Effect |
|-------|--------------|
| SKELETON | Panels have muted placeholder background + CSS shimmer animation. Panel content shows as grey bars (placeholder text/numbers). Low opacity (0.4). |
| STRUCTURED | Shimmer stops. Panels sharpen (opacity rises to 0.7). Placeholder bars show slightly more defined shapes. Subtle border appears. |
| THEMED | Panel backgrounds switch to actual theme colors (`backgrounds.panel`). Series color bars use `seriesColors[]`. Status text uses `status.healthy`/`status.critical`. Opacity rises to 0.9. |
| VALIDATED | A small validation badge (ShieldCheck icon) fades in at the top-right corner of the preview. Green tint glow on the badge. Full opacity (1.0). |
| COMPLETE | Badge stays. Overall brightness increase. Matches the MiniDashPreview final look. |

**CSS transition pattern:** Use `transition: all 0.6s ease-out` on panel containers so color/opacity changes animate smoothly between phases. No `layout` prop needed -- only `opacity`, `backgroundColor`, `borderColor`, and `filter` are transitioning, all of which are GPU-composited properties. [ASSUMED]

### Anti-Patterns to Avoid

- **Framer Motion `layout` on skeleton panels:** Locked constraint from STATE.md. The PipelineDAG already uses `motion.div` nodes with spring animations -- adding `layout` to skeleton panels would cause layout recalculation cascades across the entire render tree.
- **Per-panel `motion.div` with `animate`:** Even without `layout`, wrapping each of the 5 skeleton panels in `motion.div` creates 5 additional Framer Motion instances competing with the 6 pipeline nodes + chat bubbles. Use CSS transitions instead.
- **Polling step status:** The `steps[]` array is already reactive via Zustand. Subscribing to `useWorkflowStore((s) => s.steps)` triggers re-renders automatically when any step status changes. Do not add a timer or interval.
- **Storing construction phase in workflowStore:** The construction phase is derived state, not source-of-truth state. Compute it inline from `steps[]` and `phase`. Adding it to the store creates synchronization bugs.
- **Dynamic panel count:** Out of scope per REQUIREMENTS.md. Hardcode the 5-panel layout (3 KPIs + 1 chart + 1 table) matching the MiniDashPreview pattern.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Shimmer animation | Custom JS animation loop | CSS `@keyframes` + `background-position` | GPU-composited, no React re-renders, works alongside Framer Motion without conflict |
| State machine | XState or custom reducer | Pure function deriving from existing `steps[]` | Only 5 states, forward-only, no side effects -- a function is sufficient |
| Theme color lookup | Custom fetch/API call | `workflowStore.themeList` + regex parse of `argumentInput` | Theme data is already pre-cached in Zustand store before builds start |
| Mock dashboard layout | Complex grid system | Copy `MiniDashPreview` layout pattern | Already proven component with correct panel proportions and theme color mapping |

**Key insight:** The existing codebase already has 90% of the primitives. `MiniDashPreview` renders the exact visual target. `workflowStore.steps` provides the state machine input. `themeList` provides colors. The only new code is the shimmer CSS, the phase derivation function, and the composition of existing patterns into `ConstructionPreview`.

## Common Pitfalls

### Pitfall 1: Shimmer Visible Through Blur
**What goes wrong:** The CSS shimmer gradient sweep is visible through the `blur-sm` filter, creating a distracting moving pattern behind the overlay.
**Why it happens:** `backdrop-filter: blur(8px)` softens but doesn't eliminate motion -- the gradient sweep is still perceptible.
**How to avoid:** Make the shimmer subtle (use `rgba(255,255,255,0.06)` not `0.15`). The blur actually enhances the effect -- it creates a soft ambient glow rather than a sharp sweep. Test at the actual blur level to calibrate intensity.
**Warning signs:** Shimmer animation parameters tuned on the unblurred component look too aggressive when viewed through the blur layer.

### Pitfall 2: Theme Not Found at Build Start
**What goes wrong:** User types a theme name manually in the prompt (not using the dropdown), or the theme name doesn't exactly match any entry in `themeList`.
**Why it happens:** `argumentInput` is a free-text string. The `--theme` value is whatever the user typed.
**How to avoid:** The `extractBuildTheme` function returns `null` when theme is not found. Use the glass-panel defaults (from MiniDashPreview fallbacks) as the SKELETON/STRUCTURED color scheme. The preview still works -- it just uses neutral colors instead of themed ones.
**Warning signs:** Skeleton panels show completely blank/transparent background instead of the muted glass-panel background.

### Pitfall 3: Steps Array Contains Steps Not in Standard Pipeline
**What goes wrong:** Future commands might have different step definitions, or steps might be added/removed. The `deriveConstructionPhase` function fails silently.
**Why it happens:** `INITIAL_STEPS` is hardcoded in workflowStore but could be extended.
**How to avoid:** Use `.find()` with null-safe checks (already shown in the implementation). If a step isn't found, the phase stays at SKELETON. The preview degrades gracefully -- it just doesn't advance.
**Warning signs:** Preview stays in SKELETON state for the entire build even though agents are completing.

### Pitfall 4: Z-Index Conflict with Interview Overlay
**What goes wrong:** The interview overlay uses `z-50` (`fixed inset-0`). If the ConstructionPreview renders during `pageState === 'interviewing'`, it could conflict.
**Why it happens:** Both overlays use the same blurred background layer.
**How to avoid:** Only render `ConstructionPreview` when `pageState === 'running'`, not during `'interviewing'`. This is already correct in the proposed pattern (Pattern 1).
**Warning signs:** Skeleton preview flickers behind interview modal.

### Pitfall 5: CSS Transition Jank on Mobile/Low-Power Devices
**What goes wrong:** Multiple simultaneous CSS transitions (opacity + backgroundColor + borderColor) on 5 panels cause frame drops.
**Why it happens:** Non-composited properties like `backgroundColor` trigger paint operations.
**How to avoid:** Use CSS `will-change: opacity, background-color` on the preview container (remove after animations complete). Keep transitions to 0.6s duration which is perceptually smooth even at lower frame rates. The blur filter on the parent already acts as a visual buffer that masks minor jank.
**Warning signs:** Visible stutter when transitioning from STRUCTURED to THEMED state.

## Code Examples

### Deriving Construction Phase (pure function)
```typescript
// Source: workflowStore.ts StepState type + INITIAL_STEPS constant
import type { StepState, WorkflowPhase } from '@/stores/workflowStore'

export type ConstructionPhase = 'SKELETON' | 'STRUCTURED' | 'THEMED' | 'VALIDATED' | 'COMPLETE'

export function deriveConstructionPhase(
  steps: StepState[],
  workflowPhase: WorkflowPhase,
): ConstructionPhase {
  if (workflowPhase === 'complete') return 'COMPLETE'

  const stepStatus = (name: string) =>
    steps.find((s) => s.name === name)?.status

  // Check in reverse order (most advanced first) for forward-only guarantee
  if (stepStatus('Validator') === 'complete') return 'VALIDATED'
  if (stepStatus('Theme Builder') === 'complete') return 'THEMED'
  if (stepStatus('Builder') === 'complete') return 'STRUCTURED'

  return 'SKELETON'
}
```

### Theme Extraction from Build Arguments
```typescript
// Source: CreateForm.tsx line 53 (--theme flag pattern)
import type { ThemeData } from '@/stores/workflowStore'

export function extractBuildTheme(
  argumentInput: string,
  themeList: ThemeData[],
): ThemeData | null {
  const match = argumentInput.match(/--theme\s+(\S+)/)
  if (!match) return null
  return themeList.find((t) => t.name === match[1]) ?? null
}
```

### CSS Shimmer Keyframes
```css
/* Source: common skeleton UI pattern (CSS-only, GPU-composited) */
@keyframes skeleton-shimmer {
  0% { background-position: -200% 0; }
  100% { background-position: 200% 0; }
}

.skeleton-shimmer {
  background: linear-gradient(
    90deg,
    transparent 25%,
    rgba(255, 255, 255, 0.06) 50%,
    transparent 75%
  );
  background-size: 200% 100%;
  animation: skeleton-shimmer 2s ease-in-out infinite;
}
```

### Panel Visual State Mapping
```typescript
// Source: MiniDashPreview.tsx fallback colors (lines 22-30) + ThemeData type
const PHASE_STYLES: Record<ConstructionPhase, {
  panelOpacity: number
  shimmer: boolean
  useThemeColors: boolean
  showBadge: boolean
}> = {
  SKELETON:   { panelOpacity: 0.4, shimmer: true,  useThemeColors: false, showBadge: false },
  STRUCTURED: { panelOpacity: 0.7, shimmer: false, useThemeColors: false, showBadge: false },
  THEMED:     { panelOpacity: 0.9, shimmer: false, useThemeColors: true,  showBadge: false },
  VALIDATED:  { panelOpacity: 1.0, shimmer: false, useThemeColors: true,  showBadge: true  },
  COMPLETE:   { panelOpacity: 1.0, shimmer: false, useThemeColors: true,  showBadge: true  },
}
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Skeleton loaders with JS animation | CSS `@keyframes` shimmer on `background-position` | 2022+ | No JS overhead, GPU-composited, works with React concurrent mode |
| Framer Motion `layout` for all transitions | CSS transitions for non-layout changes, Framer only for enter/exit | 2024+ | Avoids layout thrashing, better performance with many animated elements |
| State machines via XState for UI state | Derived state from existing store | Context-dependent | Simpler when state is a pure function of existing data |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Shimmer at 0.06 alpha will be visible but not distracting through blur-sm | Common Pitfalls 1 | Visual tuning needed -- may need adjustment to 0.03 or 0.10 |
| A2 | CSS transitions on backgroundColor are performant enough for 5 panels | Architecture Pattern 5 | Could add `will-change` hint or reduce to opacity-only transitions |
| A3 | The blurred form layer is the right placement for the preview (behind z-20 overlay) | Architecture Pattern 1 | If the blur makes the preview unintelligible, may need to adjust blur level or add the preview inside the overlay instead |

## Open Questions

1. **Shimmer intensity calibration**
   - What we know: The shimmer needs to be visible through `blur-sm brightness-50` but not distracting
   - What's unclear: The exact alpha value for the shimmer gradient
   - Recommendation: Start with `rgba(255,255,255,0.06)`, test visually, adjust. This is a quick CSS tweak during implementation.

2. **Preview sizing relative to the form**
   - What we know: The blurred form container is the full width of the DashboardsView content area
   - What's unclear: Whether the skeleton should fill the same dimensions as the form or be smaller/centered
   - Recommendation: Match the `MiniDashPreview` proportions but scale up to fill the available width. The blur softens edges so exact sizing is less critical.

3. **PREV-02 interpretation: "from the first render"**
   - What we know: Theme name is available in `argumentInput` immediately after `startSession()`. `themeList` is pre-cached.
   - What's unclear: Whether "first render" means the skeleton should use theme colors from SKELETON state (before Builder even starts) or only from THEMED state
   - Recommendation: Use the theme's `backgrounds.dashboard` and `backgrounds.panel` colors from SKELETON state onwards (muted at 0.4 opacity), so the color palette is recognizable immediately. The THEMED state then saturates these to full intensity. This satisfies "the color palette is visually recognizable as the chosen theme before any agent has finished."

## Sources

### Primary (HIGH confidence)
- workflowStore.ts -- StepState type, INITIAL_STEPS, WorkflowPhase type, ThemeData interface
- DashboardsView.tsx -- overlay structure, blur layer placement, form/running state machine
- useWorkflowSSE.ts -- SSE event handling, step auto-complete logic
- MiniDashPreview.tsx -- mock dashboard layout with theme colors (reusable pattern)
- session.py -- PIPELINE_STEPS ordering, SUBAGENT_TO_STEP mapping, step detection logic
- index.css -- existing CSS keyframes (health-pulse, node-pulse, spin-ring)
- glass.css -- glass-panel, glass-modal styling patterns
- CreateForm.tsx -- theme selection and --theme flag assembly

### Secondary (MEDIUM confidence)
- PipelineNode.tsx -- Framer Motion usage patterns (motion.div with variants, spring transitions)
- PipelineDAG.tsx -- animation architecture that the skeleton must coexist with

### Tertiary (LOW confidence)
- None

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - all dependencies already installed and verified in package.json
- Architecture: HIGH - all integration points verified by reading source code of DashboardsView, workflowStore, MiniDashPreview, and useWorkflowSSE
- Pitfalls: HIGH - derived from actual codebase analysis (blur levels, z-index hierarchy, step transition logic)
- State machine: HIGH - step names and ordering verified against INITIAL_STEPS and PIPELINE_STEPS constants

**Research date:** 2026-04-16
**Valid until:** 2026-05-16 (stable -- no external dependencies, all internal codebase patterns)
