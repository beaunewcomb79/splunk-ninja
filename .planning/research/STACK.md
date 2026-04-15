# Stack Research

**Domain:** AI Interview Overlay — pre-build prompt refinement for a React + FastAPI Splunk dashboard tool
**Researched:** 2026-04-13
**Confidence:** HIGH

---

## Context: What Already Exists

The project is a mature React 19 + Vite 8 + TypeScript + Tailwind CSS v4 + Framer Motion 12 + shadcn/ui + Zustand app. The gateway is FastAPI with a running Anthropic SDK 0.86.0 installation. The existing overlay pattern (blur form → floating overlay) is proven in `DashboardsView.tsx`. This research answers only the delta: what additional stack is needed for (1) a ninja hero illustration, (2) a conversational interview overlay with structured cards, and (3) a lightweight Claude prompt-refinement agent endpoint.

---

## Recommended Stack

### Core Technologies — Zero New Dependencies

All three feature areas can be built with the existing stack. No new `npm install` or `pip install` required.

| Technology | Version (installed) | Purpose | Why |
|------------|---------------------|---------|-----|
| Framer Motion | 12.38.0 | Overlay entrance animation, card stagger, question reveal | Already used for pipeline overlay (`DashboardsView.tsx`) — same pattern applies |
| Tailwind CSS v4 | 4.2.2 | Layout, spacing, glass panel classes | `glass-panel`, `glass-modal` already defined in `glass.css` — overlay uses those |
| shadcn/ui | 4.2.0 | Card, Button, Textarea, Label, Separator | All used in `QuestionForm.tsx` and `CreateWizard.tsx` — no new primitives needed |
| Zustand | 5.0.12 | Interview state (phase, questions, refined prompt) | Pattern matches `workflowStore` — add local state or a small store slice |
| Anthropic SDK | 0.86.0 (Python) | Direct `messages.create` call for the interview agent | Already installed in gateway; avoids subprocess overhead for a fast Q&A call |
| FastAPI | 0.100+ | `/ui/interview` endpoint | Existing `ui_router` in `src/ui/router.py` — add one route |

### Supporting Libraries — No New Installs

| Library | Version | Purpose | Notes |
|---------|---------|---------|-------|
| Lucide React | 1.8.0 | `Sparkles`, `MessageSquare`, `CheckCircle`, `Edit3` icons for the overlay chrome | Already installed; no new icon set |
| `clsx` + `tailwind-merge` | 2.1.1 / 3.5.0 | Conditional class composition in overlay cards | Already used everywhere |

---

## SVG Ninja Hero Illustration

### Decision: Inline SVG component via Vite `?react` import — not an asset file tag, not CSS art

**Why inline SVG wins:**

- Tailwind classes (`className`) can be applied to individual `<path>` elements for theme-aware coloring — e.g., `text-primary fill-current` for the sword, `text-muted-foreground fill-current` for the robe. A static `<img src="ninja.svg">` renders isolated from the page's CSS cascade; the SVG's colors cannot be driven by CSS custom properties.
- Vite 4+ has a built-in `?react` SVG transform that compiles the file to a React component with zero configuration. No plugin installation needed. This is confirmed behavior for Vite 4 through v8 (installed: v8.0.8).
- CSS art (`border-radius` shapes, `::before`/`::after` pseudo-elements) produces brittle, unmaintainable code for a character illustration with a sword/mask. Reject entirely.
- A raw JSX `<svg>` drawn inline in component code is fine for simple icons but hard to iterate on — a designer cannot open and edit a JSX file. The `.svg` file approach separates the asset from the component.

**Implementation pattern:**

```tsx
// File: src/assets/ninja-hero.svg
// (SVG uses currentColor for strokes/fills so Tailwind color utilities work)

// Import as React component — Vite built-in, no vite-plugin-svgr needed
import NinjaHero from '@/assets/ninja-hero.svg?react'

// Usage in NinjaInterviewOverlay.tsx
<div className="text-primary">
  <NinjaHero
    className="w-[120px] h-[120px] shrink-0"
    aria-hidden="true"
  />
</div>
```

The SVG must use `currentColor` for all strokes and fills that should respond to theme colors. Wrap the component in a parent with a Tailwind color class to set `currentColor` context.

---

## Conversational Interview Overlay

### Decision: New `NinjaInterviewOverlay` component using the same overlay pattern as `DashboardsView`'s running overlay

The existing overlay pattern is: blur the form with `blur-sm brightness-50 pointer-events-none select-none`, then float an `absolute inset-0 z-20` div on top with a Framer Motion fade+slide entrance. Apply exactly that pattern.

**Page state machine extension in `DashboardsView`:**

The current state machine is `'grid' | 'form' | 'running'`. Add `'interview'` between `'form'` and `'running'`:

```
grid → form → interview → running
               ↑
          interview overlay floats on the blurred CreateWizard form
          "Build Dashboard" button on the approval card transitions to 'running'
```

**Interview state — use local `useState` in the overlay component, not a Zustand store:**

Interview state is ephemeral (scoped to one overlay instance, no cross-component reads needed, does not persist across navigation). Local state is sufficient and avoids coupling the global store to a transient UI phase.

```typescript
type InterviewPhase =
  | 'idle'       // POST not yet fired
  | 'loading'    // POST /ui/interview in-flight, show spinner
  | 'questions'  // show understanding card + targeted questions
  | 'refined'    // show refined prompt approval card
  | 'error'      // fetch failed, show retry

interface InterviewQuestion {
  header: string
  question: string
  options: string[]   // empty array = free-text answer
}
```

**Animation — Framer Motion, zero new APIs:**

- Overlay entrance: `motion.div` with `initial={{ opacity: 0, y: 20 }}`, `animate={{ opacity: 1, y: 0 }}` — identical to the existing `running-overlay` in `DashboardsView.tsx`
- Question card stagger: wrap each card in `motion.div` with `transition={{ delay: index * 0.06 }}`
- Refined prompt card reveal: separate `AnimatePresence` keyed on `phase === 'refined'`

No new Framer Motion APIs. Import from `'framer-motion'` (not `'framer-motion/react'`) — per the known pitfall documented in CLAUDE.md.

**UI primitives — all already installed:**

The structured cards use `glass-panel` CSS class + shadcn `Button`, `Textarea`, `Label`. The ninja illustration sits in the overlay header row alongside the "Ninja Review" heading. Question cards use the same `glass-panel rounded-md p-[8px]` button pattern from `QuestionForm.tsx` for single-select options.

---

## Gateway Interview Endpoint

### Decision: Direct `AsyncAnthropic.messages.create` call — NOT a `claude` CLI subprocess

The existing build pipeline uses `asyncio.create_subprocess_exec("claude", ...)` with `--output-format stream-json` because it needs tool use, multi-turn agent loops, and slash command routing. The interview agent needs none of that.

**Why direct SDK:**

- Subprocess startup is 1-3 seconds (process spawn + Claude CLI initialization). For an interview that should feel immediate, this is unacceptable.
- The call is single-turn: system prompt + user prompt → structured JSON. No tool loop, no multi-step agent, no slash command.
- `anthropic.AsyncAnthropic` is already installed (0.86.0) and used by `src/agents/data_quality.py` and other ML module agents. The pattern is established.
- `--dangerously-skip-permissions` (required for subprocess) is inappropriate for a lightweight structured call.

**Model selection:** `claude-3-5-haiku-20241022` — fastest, cheapest, fully capable of structured JSON extraction from a prompt description. Do not use Sonnet or Opus; the task does not warrant it.

**Endpoint design:**

```python
# Add to src/ui/router.py

class InterviewRequest(BaseModel):
    prompt: str           # raw user prompt
    app: str | None = None
    theme: str | None = None
    layout: str | None = None  # "grid" | "absolute"

class InterviewQuestion(BaseModel):
    header: str
    question: str
    options: list[str] = []  # empty = free-text

class InterviewResponse(BaseModel):
    understanding: str
    questions: list[InterviewQuestion]  # 1-3 targeted questions
    preliminary_prompt: str             # draft refined prompt for user to edit

@ui_router.post("/interview", dependencies=[Depends(_verify_ui_token)])
async def run_interview(body: InterviewRequest, request: Request) -> InterviewResponse:
    client: AsyncAnthropic = request.app.state.anthropic_client
    # ... call messages.create with haiku, parse JSON, return InterviewResponse
```

The `AsyncAnthropic` client is initialized once in the FastAPI `lifespan` and stored in `app.state.anthropic_client` — same pattern as `SplunkClient` and `HECWriter`. No per-request client construction.

**JSON extraction strategy:** Instruct Claude in the system prompt to return a JSON object matching the schema. Parse the response text with `json.loads` and validate with `InterviewResponse.model_validate`. Wrap in try/except to handle malformed JSON; return a 500 with a clear message if parsing fails. Do not use `response_format` strict mode — it is not universally available across model versions and the system-prompt approach is already the established pattern in this codebase's ML agents.

---

## What NOT to Add

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `vite-plugin-svgr` | Not needed — Vite 4+ has a built-in `?react` SVG transform; adding the plugin creates redundant config and a plugin dependency | Vite's built-in `import NinjaHero from '@/assets/ninja-hero.svg?react'` |
| `react-markdown` or any MD renderer | The refined prompt is plain text; no Markdown needed in the overlay | Plain `<p>` with `whitespace-pre-wrap` |
| WebSocket for the interview | This is request/response (not streaming); REST POST + `fetch` is correct | `fetch()` POST to `/ui/interview` with loading state |
| SSE for the interview | Same reason as WebSocket — single synchronous call; show a spinner while awaiting | `fetch()` with `useState` loading |
| Lottie / Rive / Three.js for the ninja | Heavy runtimes for a static hero illustration | Inline SVG via `?react` import |
| A new Zustand store for interview state | Interview state is ephemeral; scoped to one overlay instance; no cross-component reads | `useState` inside `NinjaInterviewOverlay` |
| `react-query` / TanStack Query | Overkill for one `fetch()` call; existing codebase uses plain `fetch` with `try/catch` | Plain `fetch` matching the existing pattern in `DashboardsView.tsx` |
| Pydantic `response_format` strict JSON mode | Not uniformly available; system-prompt JSON instruction + `model_validate` is the established pattern here | System prompt with JSON schema + `InterviewResponse.model_validate` |
| `anthropic.Anthropic` (sync client) | Gateway is fully async; sync client blocks the event loop | `anthropic.AsyncAnthropic` |

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| Inline SVG via `?react` import | Static `<img src="ninja.svg">` | If colors are fixed and never need to respond to CSS custom properties or Tailwind utilities |
| Inline SVG via `?react` import | CSS art | Only for the simplest geometric logos — never for character illustrations |
| Direct `AsyncAnthropic.messages.create` | `claude` CLI subprocess | Only when the feature needs tool use, multi-turn agent loops, or slash command routing — the build pipeline needs all of these; the interview does not |
| `useState` local state in overlay | New `interviewStore` Zustand slice | If interview state needed to persist across navigation or be read by multiple components |
| `claude-3-5-haiku-20241022` | `claude-sonnet-4-5` | If the interview needed complex multi-step reasoning or tool use — unnecessary for structured JSON extraction from a prompt |

---

## Version Compatibility

| Package | Version | Notes |
|---------|---------|-------|
| `framer-motion` | 12.38.0 | Import from `'framer-motion'`, NOT `'framer-motion/react'` — documented pitfall in CLAUDE.md; applies to the interview overlay |
| `anthropic` (Python) | 0.86.0 | `AsyncAnthropic` is available; `await client.messages.create(model=..., max_tokens=..., system=..., messages=[...])` works |
| Vite | 8.0.8 | Built-in `?react` SVG transform does not require `vite-plugin-svgr` |
| Python | 3.11 (gateway) | `async/await` throughout; no `asyncio.timeout` (Python 3.11 added it but use `asyncio.wait_for` for 3.9 compat — documented in gateway memory) |

---

## Installation

No new dependencies required.

```bash
# Frontend — package.json unchanged
# Verify SVG ?react transform works (no plugin needed):
# Just use: import NinjaHero from '@/assets/ninja-hero.svg?react'

# Gateway — pyproject.toml unchanged
# Verify AsyncAnthropic is available:
python3 -c "from anthropic import AsyncAnthropic; print('ok')"
```

---

## Sources

- Vite official docs (built-in SVG `?react` transform) — HIGH confidence, applies v4 through v8
- Framer Motion 12 changelog — `AnimatePresence`, variant patterns — HIGH confidence (v12.38.0 installed)
- Anthropic Python SDK changelog — `AsyncAnthropic.messages.create` available since 0.5+; confirmed at 0.86.0
- Project: `apps_source/Splunk_Ninja/ui-src/src/components/workflow/QuestionForm.tsx` — existing Q&A card pattern to reuse
- Project: `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — existing overlay pattern to extend
- Project: `agent-gateway/src/ui/session.py` — subprocess approach (used for build pipeline, not interview)
- Project: `agent-gateway/src/agents/data_quality.py` — established `AsyncAnthropic` SDK usage pattern
- Project: `apps_source/Splunk_Ninja/ui-src/package.json` — confirmed installed versions

---
*Stack research for: Ninja AI Interview Overlay (v1.5 milestone)*
*Researched: 2026-04-13*
