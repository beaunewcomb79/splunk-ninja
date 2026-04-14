# Stack Research

**Domain:** Multi-step wizard UI with AI interview flow — React app embedded in Splunk
**Researched:** 2026-04-13
**Confidence:** HIGH

---

## Context: Existing Stack (Do Not Change)

This is a subsequent milestone on a working app. The following are already in production and must not be replaced or duplicated:

| Technology | Version | Status |
|------------|---------|--------|
| React | 19.2.5 | Production |
| Vite | 8.0.8 | Production |
| TypeScript | 5.9.3 | Production |
| Tailwind CSS | 4.2.2 | Production |
| framer-motion | 12.38.0 | Production |
| Zustand | 5.0.12 | Production |
| @base-ui/react | 1.3.0 | Production — upgrade to 1.4.0 this milestone |
| react-router-dom | 6.30.3 | Production |
| lucide-react | 1.8.0 | Production |
| clsx / tailwind-merge | in use | Production |
| shadcn/ui components | copied into src/components/ui/ | Production |

**The only net-new addition this milestone requires is `@stepperize/react`.** Everything else — combobox with creatable option, theme thumbnail grid, step transition animations, and the agent interview Q&A — is built from primitives already installed.

---

## New Libraries to Add

### Required

| Library | Version | Purpose | Why |
|---------|---------|---------|-----|
| `@stepperize/react` | ^6.1.0 | Wizard step state machine | Headless (<1kB gzipped), type-safe `defineStepper` API. Handles step navigation, back/forward, `onBeforeTransition` validation hooks. UI-agnostic — you supply all rendering. Integrates cleanly with existing Zustand store for cross-step data. Last published 2026-04-07. |

### Optional (Add Only If Per-Step Validation Complexity Grows)

| Library | Version | Purpose | When to Add |
|---------|---------|---------|-------------|
| `zod` | ^3.x | Schema validation per step | Only if 3+ steps develop repeated validation logic beyond `disabled` button checks |
| `react-hook-form` | ^7.x | Form field state per step | Pair with zod. Only if steps require complex cross-field validation |
| `@hookform/resolvers` | ^3.x | Bridge between RHF and zod | Required only if both zod and RHF are added |

**Recommendation: skip all three for v1.4.** The wizard has 5 steps, each with 1–2 fields. The existing `disabled` CTA button pattern (used in `QuestionForm` and `CreateForm`) handles validation adequately. Add RHF/zod only if build phase reveals repeated per-step validation boilerplate.

---

## No New Libraries Needed For These Features

### Combobox With Inline "Type to Create" App Selector

**Use `@base-ui/react` Combobox (already installed, upgrade to 1.4.0).**

`@base-ui/react` shipped 1.4.0 on 2026-04-13. The Combobox component has received heavy investment across recent releases:
- 1.1.0: `placeholder` prop, loop focus
- 1.2.0: `useFilteredItems` hook for Combobox and Autocomplete
- 1.3.0: `Combobox.Label` parts, improved filtering
- 1.4.0: stability fixes, OTPField preview

The creatable pattern is documented and supported: render a `Dialog` (also from `@base-ui/react`) inside `Combobox.Empty`. When the user types a name that matches no existing app, the empty state renders a "Create this app" button that opens a Dialog to confirm creation. On confirm, the new app name is added to the local list and selected.

```tsx
<Combobox.Root items={appList} onValueChange={onAppSelect}>
  <Combobox.Input />
  <Combobox.Popup>
    <Combobox.List>
      {appList.map(app => <Combobox.Item key={app} value={app}>{app}</Combobox.Item>)}
      <Combobox.Empty>
        <button onClick={openCreateDialog}>Create "{inputValue}"</button>
      </Combobox.Empty>
    </Combobox.List>
  </Combobox.Popup>
</Combobox.Root>
```

The project already pins `^1.3.0` — upgrade to `^1.4.0` resolves to the latest stable release.

**Do not add:** `react-select` (60KB+, fights Tailwind v4 CSS variables), `cmdk` direct (already an indirect dep via shadcn Command; cmdk v1.x has known breaking combobox issues per GitHub issue #3605), headless-ui Combobox (another library for something @base-ui already does).

### Theme Thumbnail Grid Picker

**Build with existing `MiniDashPreview` + CSS Grid + framer-motion.**

`MiniDashPreview` already renders an accurate miniature dashboard using actual `ThemeData` colors. A thumbnail grid is a CSS Grid wrapper with `grid-cols-2` or `grid-cols-3` over multiple `MiniDashPreview` instances, plus a selected-ring highlight.

Keyboard accessibility: `role="radiogroup"` on the grid container, `role="radio"` + `aria-checked` on each thumbnail, arrow key navigation via `onKeyDown`. This satisfies WCAG 2.1 AA without a library.

Selected-ring animation: wrap the ring `<span>` in `<motion.span layoutId="theme-selection-ring">` — framer-motion layout animations automatically interpolate position when the selected theme changes.

**No image or gallery library needed.** Library-based thumbnail pickers cannot render theme-specific dashboard previews — they show placeholder images. Custom renders are required here, making a library actively unhelpful.

### Step Transition Animations

**Use existing framer-motion `AnimatePresence` + `motion.div` keyed by step index.**

The canonical wizard step transition pattern:

```tsx
<AnimatePresence mode="wait">
  <motion.div
    key={currentStep}
    initial={{ opacity: 0, x: 20 }}
    animate={{ opacity: 1, x: 0 }}
    exit={{ opacity: 0, x: -20 }}
    transition={{ duration: 0.18 }}
  >
    {renderStepContent(currentStep)}
  </motion.div>
</AnimatePresence>
```

`mode="wait"` (the updated name for `exitBeforeEnter`) ensures the exiting step completes before the entering step appears. This eliminates flicker and is well-supported in framer-motion 12.

The step progress indicator (numbered dots or breadcrumb) uses `layoutId="active-step"` on the active indicator span — framer-motion interpolates its position across steps automatically.

**framer-motion import note:** Continue importing from `'framer-motion'`, not `'motion/react'`. The package was renamed upstream but `framer-motion` v12 remains maintained and the project-level CLAUDE.md explicitly notes this convention. Migration is not needed this milestone.

### Step Progress Indicator

**Build with Tailwind + framer-motion `layoutId` on the active indicator.**

Five numbered circles (`1–5`) in a flex row. The selected circle gets a `<motion.span layoutId="active-indicator">` overlay that moves across items as the step changes. This is the same pattern used in shadcn's official form-wizard block and requires no additional dependency.

### Agent Interview Q&A Flow

**Use existing `QuestionForm` + `useWorkflowSSE` without modification.**

The agent interview phase is architecturally identical to the existing `paused` workflow phase:
1. Gateway emits a `question` SSE event with a `QuestionPayload`
2. `useWorkflowStore.setQuestion()` stores it and transitions `phase` to `'paused'`
3. The UI renders `QuestionForm` — which already handles button-option cards, multi-select checkboxes, free-text textarea, and the theme carousel picker
4. User answers; frontend POSTs to `/ui/answer/{session_id}`
5. Gateway resumes the Claude subprocess

For the wizard, the "Interview" step shows the wizard container but switches its body to render the active `QuestionForm` when `phase === 'paused'`. No new component. No new hook. No new gateway endpoint.

**The key decision:** does the wizard launch a separate "interview" session before the build, or does the existing `dash:studio:create` command handle interview natively via its own `AskUserQuestion` calls?

Both are valid. The simpler path: `dash:studio:create` already pauses to ask clarifying questions before building. The wizard's "Interview" step is the visual framing of the `paused` phase — not a separate session. This requires zero gateway changes.

**Do not add:** `assistant-ui`, `@ai-sdk/react`, or any streaming chat library. These assume token-by-token text streaming (GPT-style). The interview flow uses structured JSON SSE events with typed `QuestionPayload` objects. The data model is incompatible, and `QuestionForm` already handles the exact shape.

---

## Recommended Installation

```bash
# In apps_source/Splunk_Ninja/ui-src/

# New library
npm install @stepperize/react

# Upgrade existing (^1.3.0 resolves to 1.4.0 automatically — verify after install)
npm install @base-ui/react@^1.4.0
```

No gateway pip changes needed for v1.4.

---

## Alternatives Considered

| Recommended | Alternative | Why Not |
|-------------|-------------|---------|
| `@stepperize/react` for wizard nav | Custom step reducer in Zustand | Stepperize is <1kB, ships typed navigation primitives and `onBeforeTransition` hooks. Writing this manually adds ~120 lines and requires independent testing. No bundle cost tradeoff. |
| `@stepperize/react` | `react-form-stepper` | Not updated since 2022. Opinionated about MUI-style UI. Cannot work with glass design system. |
| `@base-ui/react` Combobox for app selector | `react-select` CreatableSelect | react-select is 60KB+ gzipped. Has its own styling system that fights Tailwind v4 CSS variable tokens. Known accessibility regressions in recent versions. |
| `@base-ui/react` Combobox | shadcn `Command` + `cmdk` | cmdk v1.x broke the shadcn combobox example (GitHub issue #3605). `@base-ui/react` Combobox is actively maintained and already installed. |
| Custom CSS Grid thumbnail picker | Any image gallery library | Libraries render image files. `MiniDashPreview` renders live theme colors. No library can replicate this. |
| `AnimatePresence` for step transitions | CSS transitions only | framer-motion is already bundled (no cost). CSS-only cannot animate exit (requires mount/unmount lifecycle control). `AnimatePresence` is purpose-built for this. |
| Existing `QuestionForm` for interview | `assistant-ui` chat library | Data model mismatch: chat libraries expect streamed text tokens, not structured `QuestionPayload` JSON. `QuestionForm` handles button options, multi-select, and carousel out of the box. |

---

## What NOT to Add

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `react-select` | 60KB gzipped; owns its style layer; `CreatableSelect` TypeScript types are poorly maintained; fights CSS variables | `@base-ui/react` Combobox with custom `Empty` + Dialog |
| `cmdk` (direct install) | Already indirect dep via shadcn. v1.x has breaking combobox issues. Two combobox primitives in one app creates maintenance confusion. | `@base-ui/react` Combobox |
| `react-hook-form` + `zod` (upfront) | 5-step wizard with 1–2 fields per step does not need a form library. Adds ~40KB and validation boilerplate where `disabled` buttons suffice. | Add only if repeated per-step validation logic emerges |
| `assistant-ui` or `@ai-sdk/react` | Assumes GPT-style token streaming. Incompatible with the existing structured SSE + `QuestionPayload` data model. Adds 80KB+ for a use case already handled. | Existing `QuestionForm` + `useWorkflowSSE` |
| Three.js or WebGL for thumbnails | CSP policy in Splunk Web restricts certain WebGL contexts. `MiniDashPreview` is CSS-only and proven. | CSS Grid + `MiniDashPreview` |
| A second state management library | Zustand is already in use and adequate for wizard step data. | Add a `wizardData` slice to existing Zustand store |
| `immer` | Not needed. Existing store mutations use simple object spread. | Direct spread in Zustand `set()` |

---

## Zustand Store Changes (No New Library)

The wizard needs one new slice in `workflowStore.ts` to hold in-progress selections across steps:

```typescript
// Wizard selections — persist across forward/back navigation
wizardData: {
  app: string | null
  theme: string | null
  layout: 'grid' | 'absolute' | null
  prompt: string
} | null
setWizardData: (data: Partial<WizardData>) => void
clearWizardData: () => void
```

On wizard completion, `buildFinalArgs()` reads `wizardData` and assembles the same CLI args string that `CreateForm.handleRun()` currently produces. All downstream infrastructure — gateway `RunRequest`, SSE stream, `QuestionForm`, `PipelineDAG` — is unchanged.

---

## Version Compatibility Notes

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| `@base-ui/react@^1.4.0` | React 19 | Fully compatible. 1.4.0 released 2026-04-13. |
| `@stepperize/react@^6.1.0` | React 19, TypeScript 5.x | Headless — no peer dep conflicts. Published 2026-04-07. |
| `framer-motion@^12.38.0` | React 19 concurrent rendering | v12 explicitly supports React 19. Keep importing from `'framer-motion'` not `'motion/react'` — migration not needed. |
| Tailwind CSS v4 | No config file | Uses `@theme inline { }` block in `index.css`. Do not create `tailwind.config.js`. |
| shadcn components | Copied source in `src/components/ui/` | Not runtime imports. `npx shadcn add` copies source. Check existing list before running. |

---

## Sources

- Direct inspection: `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/package.json` — all installed versions confirmed (HIGH)
- Direct inspection: `src/components/ui/` directory — existing shadcn components confirmed (HIGH)
- Direct inspection: `src/components/dashboard/forms/CreateForm.tsx` — current form pattern confirmed (HIGH)
- Direct inspection: `src/components/workflow/QuestionForm.tsx` — Q&A architecture confirmed (HIGH)
- Direct inspection: `src/components/themes/MiniDashPreview.tsx` — ThemeData rendering confirmed (HIGH)
- Direct inspection: `src/stores/workflowStore.ts` — store shape and phase model confirmed (HIGH)
- Direct inspection: `agent-gateway/src/ui/router.py` + `session.py` — SSE + answer endpoint architecture confirmed (HIGH)
- `@base-ui/react` releases page (base-ui.com/react/overview/releases) — v1.4.0 confirmed, Combobox changelog confirmed (HIGH)
- `@base-ui/react` Combobox docs (base-ui.com/react/components/combobox) — creatable pattern confirmed (HIGH)
- `@stepperize/react` npm + docs (stepperize.vercel.app/docs/react) — v6.1.0, API confirmed (HIGH)
- GitHub issue shadcn-ui/ui#3605 — cmdk v1.x combobox breakage confirmed (MEDIUM)
- motion.dev AnimatePresence docs — `mode="wait"` pattern confirmed (HIGH)
- `.planning/PROJECT.md` — v1.4 milestone scope confirmed (HIGH)

---

*Stack research for: Splunk Ninja UI — v1.4 Dashboard Create Wizard*
*Researched: 2026-04-13*
