# Feature Research

**Domain:** AI prompt refinement / interview UX — pre-build clarification overlay
**Researched:** 2026-04-13
**Confidence:** HIGH (product examples verified, UI codebase inspected directly)

---

## Context

This research covers the **v1.5 Ninja AI Interview** milestone. The goal is to intercept the
"Create Dashboard" click in `CreateWizard.tsx`, show a Ninja overlay that reviews the prompt,
asks 2-4 targeted questions, synthesizes a refined spec, and hands off to the build pipeline
only after the user approves.

**What exists in v1.4:**
- `CreateWizard.tsx` — single-page form with App, Theme, Layout, Prompt fields
- `QuestionForm.tsx` — SSE-driven Q&A with single-select button cards, multi-select checkboxes,
  textarea fallback, and theme carousel detection
- `ReviewStep.tsx` — a review summary card with edit-link rows (App / Theme / Layout / Prompt)
- `PipelineDAG.tsx` — animated Framer Motion pipeline with chat bubbles
- `useWorkflowSSE` hook — unified SSE event routing
- Gateway: `/ui/run`, `/ui/stream/{id}`, `/ui/answer/{id}` — full Q&A loop infrastructure
- No `/ui/interview` endpoint exists yet

**What is missing for v1.5:**
- The intercept layer between "Create Dashboard" click and `onRun()` invocation
- The Ninja overlay component wrapping the interview experience
- The Ninja hero illustration (upper-left anchor)
- The structured "understanding card" showing the AI's parsed interpretation
- The refined prompt approval card (editable) before pipeline fires
- A lightweight gateway interview endpoint (separate from the full build pipeline)

---

## Feature Landscape

### Table Stakes (Users Expect These)

Features that any "AI reviews your request before acting" experience must have to feel complete.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Visible understanding card ("here's what I heard") | Every agentic AI that intercepts user intent before acting shows its interpretation. Cursor 2.1 shows a plan. Lovable Chat Mode shows a discussion. Perplexity Copilot summarizes before searching. Missing this = the overlay feels like a black box. | LOW | Structured sections: Goal, Data Source, Audience, Layout/Theme, Time Range. Derived from Claude's fast parse of the wizard inputs, not from follow-up Q&A answers yet. Rendered immediately on overlay open — no spinner wait required. |
| 2-4 targeted follow-up questions | Cursor 2.1 asks 3-5 contextual questions. Lovable's agent asks about target audience, features, design preferences. Perplexity sometimes asks just 1. The research consensus: one high-value question is better than five generic ones. Users expect some back-and-forth before a major action. | MEDIUM | Questions must only cover things the Builder agent cannot auto-resolve via MCP field discovery. Must-ask targets: (1) primary data source / Splunk index if not named in prompt, (2) key metrics / KPI names if vague, (3) audience (NOC / exec / SRE), (4) layout intent (operational monitoring vs exec summary). Never ask about theme or layout — user already chose those in the wizard. |
| Editable refined prompt before pipeline fires | Nielsen's prompt augmentation research, Bolt.new's "enhance" icon, and the Smashing Magazine agentic AI article all converge on the same pattern: show the AI's synthesized interpretation and let the user edit it before committing. The Smashing article calls this the "Intent Preview" — a plan the user can approve, edit, or reject. | LOW | Show the refined prompt in a `<textarea>` prefilled with Claude's synthesis. User can edit freely. "Build Dashboard" is gated on this textarea being non-empty. Not a blocking modal — user can click Back to return to the wizard. |
| Explicit approve-and-build action | Users need a clear "this is the final commit" moment. The agentic AI design pattern literature (Smashing 2026, Shape of AI) calls this "intentional friction" — a speed bump before irreversible action. The options must be: (1) Build, (2) Edit (implicit — just edit the textarea), (3) Back (return to wizard). | LOW | Single "Build Dashboard" CTA at the bottom of the overlay. Same styling as `CreateWizard`'s existing primary button. Back button navigates to wizard with all selections preserved. No "Cancel" — back is sufficient. |
| Non-blocking overlay on top of form | The overlay must sit above the blurred CreateWizard, not replace it. This is consistent with v1.4's established pattern: the run overlay appears on top of the blurred form during pipeline execution. Replaces the user's visual context with the Ninja character, which signals a mode shift without discarding context. | LOW | Full-height overlay with `backdrop-blur-sm` on the underlying CreateWizard. Same glass-panel aesthetic as the rest of the UI. Framer Motion fade-in on mount (200ms opacity, existing pattern). Already established in v1.4 for the pipeline overlay. |

### Differentiators (Competitive Advantage)

Features that make this feel smarter and more polished than a generic clarification dialog.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Ninja hero illustration (upper-left anchor) | Duolingo's research and the "Why AI Needs a Face" dev.to article make the case clearly: a character creates presence, personality, and perceived understanding. Without it, the overlay is just another modal. The Ninja brand is established in the product name and CLAUDE.md — the illustration makes it tangible. Clippy failed because it interrupted without adding value; the Ninja adds value first (structured review), then the character reinforces that value. | MEDIUM | Static SVG illustration, not animated Rive. The character should be a confident, lean ninja silhouette in the ocean blue / slate palette that matches the existing glass neumorphism theme. Inline SVG in a React component so it can be styled with Tailwind CSS variables. Upper-left of the overlay header, paired with "Ninja Review" label text. Size: ~48x48px icon, or wider if the illustration includes a speech-bubble element. |
| Instant structured understanding card (no spinner wait) | Lovable still shows a loading state while it processes your prompt. Cursor shows a spinner before the plan appears. The opportunity here: parse the wizard inputs client-side (prompt text + app + theme + layout) into a structured interpretation without any API call, so the card appears instantly on overlay open. The user sees "I heard: KPI dashboard, security team, wineventlog index" before the interview questions even load. | MEDIUM | Client-side parse of the prompt textarea value using simple heuristics: extract quoted index names, keywords like "security team" / "executive" / "NOC", metric-like words (rate, count, average), time references (last 7 days, hourly). No LLM call for this step. The full LLM-refined version appears as the editable textarea after the Q&A phase. This two-phase approach (instant parse → refined synthesis) is novel — no major tool does this. |
| Question cards with pre-selected "Skip" option | Cursor 2.1 explicitly allows skipping individual questions ("with the option to skip individual questions if you want Cursor to use its best judgment"). Lovable's questions feel mandatory. The shape of AI follow-up pattern recommends "light invitations not heavy interrogations." Exposing skip on each question signals respect for expert users who already know what they want. | LOW | Each question card has a "Skip — let Ninja decide" option as the last button in the single-select options list. Skip answers are excluded from the refined prompt synthesis but noted in a lower-confidence signal to the Builder. Reuses the existing `QuestionForm` single-select button card pattern. |
| Refined prompt shown as editable textarea (not read-only) | Nielsen's key principle: "It is much easier to edit existing text than to create text from scratch." The existing `ReviewStep.tsx` shows a read-only prompt excerpt with an "Edit" link that jumps back to the Prompt step. The interview refinement should replace that read-only display with a directly editable textarea, so users can make micro-corrections without a round-trip. This is the pattern Bolt.new uses for its "enhance" feature. | LOW | Prefill the textarea with Claude's synthesized spec string. `onChange` handler tracks user edits. Character count visible. "Build Dashboard" disabled when textarea is empty. The gateway endpoint must return a `refined_prompt: str` field that the frontend uses as the initial textarea value. |
| Graceful skip if interview fails or times out | Shape of AI's pattern guidance: AI suggestions must degrade cleanly. The gateway interview endpoint is a new, less-tested surface. If it times out (>10s), errors, or the user clicks "Skip interview", the wizard proceeds with the original raw prompt unmodified. This ensures the Ninja never becomes a blocker. | LOW | `useEffect` timeout after 10 000ms that closes the interview and passes the raw prompt. "Skip interview" button visible in the overlay header at all times. Same fallback if the gateway endpoint returns a non-200. No error UI — silent fallthrough with a subtle toast: "Proceeding with original prompt." |

### Anti-Features (Commonly Requested, Often Problematic)

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| More than 4 questions | "More context = better dashboard." Feels thorough. | Every UX source consulted (Cursor 2.1: 3-5, Lovable: targeted not exhaustive, Nielsen: "smallest intervention that prevents largest mistake", ShapeOfAI: "small set of high-value follow-ups", cognitive load research: 30-60s per exchange multiplies with each question) points to abandonment and frustration above 4 questions. The Builder agent does deep discovery via MCP anyway — the interview supplements, not replaces. | Hard cap at 4 questions in the gateway interview prompt. Prefer 2-3. The gateway agent must decide which questions matter most, not ask everything possible. |
| Streaming character-by-character text in the understanding card | "It feels like the AI is thinking — alive." | SSE streaming for the pipeline already provides that feeling via PipelineDAG chat bubbles. Streaming character-by-character for the review card requires useRef animation code, makes users wait to read text they need to evaluate, and creates an "uncanny valley" delay when the content is wrong. | Fade-in the complete understanding card as a block (200ms opacity, same pattern as existing overlay transitions). The instant client-side parse card appears immediately; the AI-refined version fades in after the Q&A completes. |
| Animated Ninja character (blinking, breathing, reacting to answers) | "Duolingo does this — it feels alive." | Rive animated mascots require a Rive file asset, the @rive-app/react package (~180KB), state machine wiring, and ongoing maintenance as the animation evolves. The UX benefit of blinking vs. static is marginal for a tool used by Splunk professionals, not children learning a language. | A static SVG illustration with a subtle CSS `pulse` keyframe on the border or a gentle drop-shadow animation achieves presence without the dependency and maintenance cost. Rive belongs in a consumer product. |
| Real-time prompt preview while the user edits the wizard form | "Show me what the AI understands as I type." | At Claude API latency, live refinement on keypress requires a debounced inference call every 500ms. Creates a laggy "uncanny valley" experience when the preview is wrong. Not feasible without a fast cheap model in the hot path. Even if it were fast, it defeats the purpose: the interview happens after the user has finished filling the form. | The interview fires once, after the user clicks "Create Dashboard." The understanding card appears instantly via client-side parse. The refined prompt appears after the Q&A. No live typing preview needed. |
| Long structured form replacing the conversational Q&A | "Form fields for index, audience, KPIs, time range would be clearer than open questions." | This recreates what the CreateWizard already provides. The interview's value is targeted AI-driven clarification on ambiguities specific to *this* prompt, not a generic form. A static form asks the same questions every time regardless of whether they're relevant. | The gateway interview agent reads the user's prompt and decides which 2-4 questions matter for *this specific request*. Index is already provided in many prompts — the agent should only ask if it's missing. |
| Saving the refined prompt back to the wizard (persistent) | "Let me review the refined prompt and come back to it later." | Adds a persistence layer (KV Store write) and state complexity (which prompt is canonical — wizard or interview?) for a niche use case. Users who want to iterate on a prompt use the wizard textarea directly. | The refined prompt is ephemeral to the current interview session. If the user clicks Back, the wizard textarea retains its original value. The refined version is not written back unless the user explicitly edits and approves it. |

---

## Feature Dependencies

```
Ninja Interview Overlay (new component: NinjaInterviewOverlay.tsx)
    └──triggered by──> CreateWizard "Create Dashboard" button click
    └──receives──> wizardData (app, theme, layout, prompt) as props
    └──renders──> NinjaHero illustration (new SVG component)
    └──renders──> structured understanding card (client-side parse, instant)
    └──renders──> QuestionForm (existing — reused for interview Q&A)
    └──renders──> refined prompt textarea (approval card)
    └──fires when approved──> onRun(command, refinedArgs) (existing interface)

Gateway interview endpoint (new: POST /ui/interview)
    └──does NOT require──> full WorkflowSessionManager / SSE stream
    └──requires──> a synchronous or async Claude call with structured output
    └──must return──> { questions: QuestionPayload[], refined_prompt: string }
    └──OR can reuse──> /ui/run with a special "ninja:interview" command (simpler)

Client-side instant parse (no new dependency)
    └──pure JS heuristics on wizardData.prompt string
    └──produces──> { goal, dataSource, audience, layout } display fields
    └──requires──> nothing new

Understanding card
    └──phase 1──> instant client-side parse (appears on overlay open, no spinner)
    └──phase 2──> AI-refined interpretation shown in editable textarea after Q&A

Refined prompt textarea
    └──requires──> gateway interview endpoint to return refined_prompt: string
    └──prefilled by──> gateway response OR client-side parse if gateway skipped
    └──feeds──> onRun() args string replacing wizardData.prompt

Ninja hero illustration
    └──requires──> inline SVG component (NinjaHero.tsx)
    └──no new npm packages
    └──styled with──> existing Tailwind CSS variables (ocean blue / slate palette)

Skip flow (graceful degradation)
    └──triggered by──> timeout (10 000ms), gateway error, or user "Skip" click
    └──passes through──> original wizardData.prompt unmodified
    └──requires──> no backend change
```

### Dependency Notes

- **Gateway interview endpoint is the only new backend surface required.** The simplest
  implementation is a dedicated `/ui/interview` POST endpoint that makes one Claude call with
  a structured output schema (`questions`, `refined_prompt`). This avoids SSE and keeps the
  round-trip under 5 seconds. Alternatively, reuse `/ui/run` with a `ninja:interview` command
  and read the `result` event from SSE — but this adds complexity without benefit.

- **QuestionForm is reused as-is.** The existing SSE Q&A infrastructure (QuestionForm,
  useWorkflowSSE, `/ui/answer/{id}`) works for the interview Q&A phase if the gateway
  interview runs as a session. But for a lightweight interview (2-4 questions returned as a
  batch), it's simpler to return all questions in one response and handle answers in the
  overlay's local state rather than over SSE. Evaluate: batch-return-then-local-state is
  lower latency and simpler; SSE reuse preserves existing patterns.

- **Overlay must not break the existing running-state overlay.** DashboardsView already has
  a `running` phase that renders the pipeline overlay (PipelineDAG + QuestionForm) on top of
  the blurred form. The interview overlay is a *pre-run* state — it appears before `onRun()`
  is called, so it never competes with the running-state overlay.

- **NinjaHero illustration is a net-new asset.** No existing SVG or icon matches the brand.
  Use a clean, flat ninja silhouette: masked face, katana or shuriken visual element, in the
  existing `var(--color-link-blue)` / white palette. Build as an inline React SVG component
  so Tailwind classes can control dimensions.

---

## MVP Definition

### Launch With (v1.5)

Minimum viable Ninja interview that delivers the pre-build clarification experience.

- [ ] `NinjaInterviewOverlay.tsx` — full-height overlay that intercepts the "Create Dashboard"
  click, wraps NinjaHero + understanding card + Q&A + approval textarea + Build CTA
- [ ] `NinjaHero.tsx` — static inline SVG ninja illustration, ocean blue palette, ~48px icon
- [ ] Client-side instant understanding card — parses wizardData.prompt for index name,
  audience, metric keywords, time references; renders immediately on overlay open
- [ ] Gateway `/ui/interview` endpoint — POST accepts wizard inputs, returns
  `{ questions: [{header, question, options}], refined_prompt: str }` with max 4 questions
- [ ] Interview Q&A using existing QuestionForm component OR local-state batch approach
  (decision for implementation phase — evaluate latency vs. code reuse)
- [ ] Editable refined prompt textarea prefilled from gateway response
- [ ] "Build Dashboard" CTA on approval card calls `onRun(command, refinedArgs)` with the
  (possibly edited) refined prompt merged back into the wizard args string
- [ ] "Skip interview" button visible at all times — passes raw prompt directly to `onRun()`
- [ ] Graceful timeout fallback (10 000ms) — falls through to raw prompt silently
- [ ] Back navigation from overlay → wizard with all selections preserved

### Add After Validation (v1.5.x)

- [ ] Per-question Skip option ("let Ninja decide") — add once base Q&A is confirmed working
- [ ] Subtle CSS pulse animation on the NinjaHero SVG border — after static version is deployed
  and personality effect is confirmed desirable
- [ ] Understanding card AI-refined version (phase 2) — currently the understanding card uses
  only client-side parse; add the AI-derived interpretation display if user testing shows
  the heuristic parse is confusing

### Future Consideration (v2+)

- [ ] Animated Ninja character (Rive state machine) — only if the product evolves toward a
  more consumer-facing audience where character animation creates meaningful engagement
- [ ] Interview questions driven by live MCP data discovery — agent sees actual indexes/fields
  before asking clarifying questions; adds latency but eliminates "which index?" asks
  entirely; v2+ complexity
- [ ] Multi-turn interview conversation (more than one round of Q&A) — current design is
  single round (batch questions → answers → refined prompt); multi-turn adds latency and
  complexity for marginal quality gain given the MCP-capable Builder downstream

---

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| NinjaInterviewOverlay (container + flow) | HIGH | MEDIUM | P1 |
| Gateway /ui/interview endpoint | HIGH | MEDIUM | P1 |
| Client-side instant understanding card | HIGH | LOW | P1 |
| Editable refined prompt textarea | HIGH | LOW | P1 |
| Build CTA wired to refined prompt | HIGH | LOW | P1 |
| Skip interview / graceful timeout | HIGH | LOW | P1 |
| NinjaHero SVG illustration | MEDIUM | MEDIUM | P1 |
| Per-question Skip option | MEDIUM | LOW | P2 |
| CSS pulse on NinjaHero | LOW | LOW | P2 |
| AI-refined understanding card (phase 2 display) | MEDIUM | MEDIUM | P2 |
| Rive animated Ninja character | LOW | HIGH | P3 |
| Interview with live MCP data discovery | HIGH | HIGH | P3 |

**Priority key:**
- P1: Required for v1.5 — milestone fails without these
- P2: Add after v1.5 is validated
- P3: Defer to v2+

---

## Competitor Pattern Analysis

| Pattern | Lovable (2025) | Cursor 2.1 (Nov 2025) | Perplexity Copilot | Splunk Ninja v1.5 Approach |
|---------|---------------|----------------------|-------------------|---------------------------|
| Pre-generation clarification | Chat Mode: opt-in conversational planning before code gen. Clarifying questions about audience, features, design prefs. Default still jumps straight to build. | Plan Mode with 3-5 clarifying questions before implementation plan. Auto-activates on ambiguous requests. Skip-per-question allowed. | Asks 1-3 questions before fanning out to 20+ sources. Sometimes just 1. | Mandatory interview overlay (2-4 questions). Not opt-in. Justified because dashboard builds are expensive (5-agent pipeline, minutes of LLM time) — the pre-build cost is worth it. |
| Understanding confirmation | No explicit "here's what I understand" card. Chat thread is the implicit log. | Interactive plan as a to-do checklist. Shows what it will do, not what it understood. | No structured understanding card. | Structured understanding card (Goal / Data Source / Audience / Layout) appears instantly via client-side parse. AI-refined version after Q&A. Novel: no major tool does instant + AI-refined. |
| Refined prompt / plan display | Chat thread serves as implicit plan. No explicit refinement display. | Interactive to-do checklist (Markdown, stored in `.cursor/plans/`). Command+F searchable. | Not applicable — it's a search tool. | Editable textarea prefilled with Claude's synthesis. Short (1-3 sentences), actionable, user-editable. No checklist — dashboard creation is one atomic action not a multi-step plan. |
| Character / mascot | None — text-only chat interface. | None. | None — abstract search UI. | Ninja hero illustration anchors the overlay as a distinct mode. Duolingo's Lily research shows character presence increases engagement and perceived understanding. Differentiated in the dev tools category where no tool uses a character. |
| Question quantity | Unlimited in Chat Mode but targeted per Lovable's agent judgment. | 3-5 per Cursor 2.1 documentation. | 1-3, context-dependent. | Hard cap 4, targeting 2-3. Hard cap enforced in gateway prompt so the agent cannot exceed it even if it wants to. |
| Skip / escape | Chat Mode is opt-in, so skipping the mode skips all questions. No per-question skip. | Per-question skip explicitly supported ("use best judgment"). | No skip concept — questions are part of the search. | Always-visible "Skip interview" button + per-question Skip option. Expert users who know exactly what they want should not be penalized by the interview. |

**Key insight from Cursor 2.1:** The questions appear as "a streamlined interface" with text
input or multiple-choice, and users can skip individual questions. Cursor reports 34% reduction
in errors and 42% fewer back-and-forth cycles after adding clarifying questions. These numbers
validate the interview as a P1 feature with measurable impact — not a UX nicety.

**Key insight from Nielsen / ShapeOfAI:** "The best clarifying question is the smallest
intervention that prevents the largest mistake." For dashboard generation, the largest mistakes
are: wrong data source (Builder searches the wrong index, all panels empty), wrong audience
(KPI-heavy exec dashboard vs. operational drill-down for NOC), and missing key metrics (user
lists 2 of 5 metrics they actually need). These three failure modes correspond to three
targetable questions — keeping the interview below the abandonment threshold.

**Key insight from Smashing Magazine (2026) on agentic AI:** The "Intent Preview" pattern
(show the plan before executing, with Proceed / Edit / Back options) is the agentic design
standard. The refined prompt approval card is the Splunk Ninja's implementation of this
standard. The three-option structure maps directly: "Build Dashboard" = Proceed, textarea
editing = Edit, "Back" button = Back.

**Key insight on the Ninja illustration:** The dev.to article on Duolingo-inspired AI
characters identifies breathing motion, random blinking, and emotional triggers as
the animation primitives. For v1.5, none of these are needed — a *static* character already
achieves the "presence" and "personality" goals. Animation should be added only if the
static character tests flat with users. The character's value is in branding (this is the
Ninja, not a generic AI modal), not in animation quality.

---

## Sources

- [Lovable — Chat Mode and Follow-up Questions](https://lovable.dev/blog/chat-mode-and-questions)
  — Pre-build clarification rationale; "vague prompts lead to assumptions" framing; opt-in
  vs. mandatory interview design decision
- [Cursor 2.1 Clarifying Questions Feature](https://www.digitalapplied.com/blog/cursor-2-1-clarifying-questions-plans)
  — 3-5 questions, per-question skip, multiple-choice + text input, 34% error reduction,
  plan stored as interactive to-do checklist; concrete implementation reference
- [Jakob Nielsen — Intent by Discovery](https://jakobnielsenphd.substack.com/p/intent-ux)
  — "Best clarifying question is the smallest intervention that prevents the largest mistake";
  Socratic Scaffolding pattern; Visual Counterfactuals as alternative to questions
- [Smashing Magazine 2026 — Designing Agentic AI](https://www.smashingmagazine.com/2026/02/designing-agentic-ai-practical-ux-patterns/)
  — Intent Preview pattern (show plan before acting); Proceed / Edit / Back option structure;
  "intentional friction" as a feature not a bug in agentic workflows
- [Shape of AI — Follow-Up Patterns](https://www.shapeof.ai/patterns/follow-up)
  — "Small set of high-value follow-ups"; zoom-in vs. zoom-out balance; context-anchored
  questions; "light invitations not heavy interrogations"
- [Perplexity Copilot Clarifying Questions](https://opentools.ai/news/perplexity-ais-copilot-the-future-of-intelligent-search-in-2025)
  — Sometimes 1 question, sometimes multiple; context-dependent count; validates variable
  count approach over fixed count
- [Why AI Needs a Face — DEV Community](https://dev.to/uianimation/why-ai-needs-a-face-building-dew-my-duolingo-inspired-ai-character-43go)
  — Character presence creates engagement and perceived understanding; breathing + blinking
  animation states for v2+; imperfect timing mimics organic behavior
- [Bolt.new "Enhance" Pattern](https://trickle.so/blog/bolt-new-review)
  — Enhance icon refines prompt before submission; editable result before sending; validates
  the "show refinement, let user edit" approach as established pattern in the AI tool category
- [Smashing Magazine 2025 — AI Interface Design Patterns](https://www.smashingmagazine.com/2025/07/design-patterns-ai-interfaces/)
  — Conversational AI is "a very slow way of helping users express intent"; forced ranking
  to reduce choice paralysis; structured UI controls over open conversation for refinement
- Direct codebase inspection: `CreateWizard.tsx`, `ReviewStep.tsx`, `QuestionForm.tsx`,
  `DashboardsView.tsx`, `router.py` — confirmed what exists, what the intercept point is,
  and what can be reused vs. built new

---

*Feature research for: Ninja AI Interview Overlay (Splunk Ninja v1.5)*
*Researched: 2026-04-13*
