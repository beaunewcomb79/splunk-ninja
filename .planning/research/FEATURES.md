# Feature Research

**Domain:** AI-infused guided creation wizard for dashboard generation
**Researched:** 2026-04-13
**Confidence:** HIGH

---

## Context

This research covers the **v1.4 Dashboard Create Wizard** milestone. The goal is to replace
the basic CreateForm (prompt textarea + two dropdowns) with a step-by-step guided wizard
that includes an AI interview phase before the build pipeline runs.

**What exists:** CreateForm with prompt textarea, app dropdown, theme dropdown with 3-color
swatches, and MiniDashPreview on theme selection. QuestionForm with clickable option cards,
carousel for theme questions, multi-select checkboxes, and textarea fallback. PipelineDAG
with ChatBubble. SSE streaming and full Q&A loop. Framer Motion in the stack.

**What is missing:** Step structure and indicator, layout selector, inline app creation,
interview phase that fires before the pipeline, enriched prompt summary before build.

---

## Feature Landscape

### Table Stakes (Users Expect These)

Features users assume exist in any wizard-style UI. Missing these makes the experience feel
incomplete or broken.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Visible step indicator | Users need to know where they are and how many steps remain. Every wizard from Mailchimp to Stripe uses this. Reduces abandonment by making the process feel finite and manageable. | LOW | Numbered horizontal dots. 5 steps: App / Theme / Layout / Prompt / Interview. shadcn ships a pill-segments stepper and an AI onboarding wizard block in the same stack — use as reference, build custom to match glass-panel aesthetic. |
| Back navigation that preserves state | Users explore non-linearly. "Back" that resets prior selections is a rage-quit trigger. | LOW | Keep all wizard selections in local component state. Only dispatch to workflowStore and fire the run on final submission. No store writes mid-wizard except for selectedApp (sticky across sessions per existing FRM-22 pattern). |
| Forward blocked until required field filled | Per-step validation. "Next" or "Build" should be disabled until current step's required fields are valid. Not all-at-once submit-time validation. | LOW | Each step owns its own validation guard. Prompt textarea: non-empty. App: optional (can skip). Theme: optional (can skip). Layout: required (default to Grid). |
| Layout selector (Grid / Absolute) | Build command and Builder agent support both layouts; users must choose before the agent can scaffold the correct structure. Already listed in milestone requirements. | LOW | Two-option button toggle, not a dropdown. Grid = responsive panels, Absolute = pixel-perfect fixed positions. One-line description per option shown below the toggle. Default to Grid. |
| App selector with existing apps | Users target a specific Splunk app. Required for the deploy step to know where to write the output. | LOW | `appList` already in workflowStore, populated from `/ui/context`. Dropdown. "No app selected" is allowed but shows a warning that deployment will require an app later. |
| Theme picker with visual preview | Choosing a theme by name alone is guesswork. Color dots help, but a full MiniDashPreview grid eliminates blind picking. | MEDIUM | MiniDashPreview exists and renders correctly. Compose into a scrollable grid of clickable tiles. Selected tile shows a ring highlight. "None" tile is first in the grid. Reuses themeList from workflowStore (loaded at app startup, no new fetch). |
| Descriptive placeholder and hints on prompt step | The prompt is the highest-impact input. New users don't know what to write; experts need a fast path. | LOW | Placeholder: "Describe the audience, data source, and key metrics — e.g., 'KPI dashboard for the Security team showing failed logins from wineventlog, hourly trend, last 7 days'". Optional 2-3 example bullets collapsible below the textarea. |
| Summary visible before build fires | Users should see a final summary of their choices (app, theme, layout, prompt excerpt) before the pipeline runs. Standard wizard review step pattern. | LOW | Not a blocking modal. A visible summary panel at the bottom of the Interview step, or as a distinct final step. Must be text-only, scannable in under 5 seconds. |

### Differentiators (Competitive Advantage)

Features that deliver the "AI-infused" promise and distinguish this from a generic multi-step form.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Pre-build interview phase (agent Q&A before pipeline runs) | Lovable's biggest 2025 improvement was adding clarifying questions before generation. Their stated reason: "Most AI mistakes happen because the AI doesn't fully understand what you want to build." A lightweight 3-5 question interview before the 5-agent pipeline runs produces better first-build output and less wasted LLM spend. | HIGH | QuestionForm component already handles agent Q&A with SSE. The interview phase runs a separate lightweight agent session — a special "interview" command recognized by the gateway — before the main pipeline. Agent asks ≤5 targeted questions (data source, audience, key metrics, time range, panel types). Q&A flows through existing POST /run + SSE + QuestionForm — no new UI components required. Interview command must return a structured enriched prompt string as its output. |
| Enriched prompt summary with user approval | After the interview, the agent synthesizes the conversation into a concrete build spec: "I'll build a KPI dashboard for the Security team showing failed logins and user risk scores using the wineventlog index, ocean-breeze theme, grid layout, last 7 days default." User sees this before the pipeline fires and can approve or go back. | MEDIUM | This is the "prompt rewrite" pattern from Nielsen's prompt augmentation research. It converts vague inputs into concrete specs the Builder acts on, and surfaces the AI's interpretation before committing to the full pipeline. Critical: never silently substitute the AI-enriched version — user must explicitly approve it. Display in a read-only card with subtle fade-in (not streaming animation). |
| Theme step as MiniDashPreview grid (not dropdown) | Color swatches in a dropdown require mental extrapolation. A grid of actual rendered mini-dashboards makes the choice visual and instant. Figma and v0 both show style galleries for this reason. | MEDIUM | MiniDashPreview exists. ThemeScrollStrip exists. Compose into a 2-column grid of selectable tiles. ThemeData already loaded in workflowStore. No new API call. Tile size ~140px wide. Selected state: ring-2 ring-primary. "None" tile uses neutral grays. Keep grid scrollable, max ~4-5 rows visible before scroll. |
| Inline new-app creation in app selector | Rather than leaving the wizard mid-flow to create a Splunk app, users type a new app name in the app field and get a "Create '[name]'" affordance. Removes the biggest workflow interruption for first-time users. | MEDIUM | Combobox pattern: existing app names as dropdown options, but typing a non-matching string shows a "Create '[value]'" option at the bottom of the list. Requires a POST `/ui/apps` gateway endpoint (does not exist yet). Block on this endpoint; show "Contact admin to create apps" tooltip if endpoint is absent, detected via health check. |
| Animated step transitions | Framer Motion is already in the stack (PipelineDAG uses it). Slide-in from right on forward, slide-out to left on back. Makes the wizard feel intentional and spatial rather than a jarring content swap. | LOW | `AnimatePresence` + `motion.div` with `x: [20, 0]` on enter, `x: [0, -20]` on exit. Follow existing PipelineNode animation patterns. 150ms duration, ease-out. |
| Step-specific contextual hints | One-line tip per step explaining what the choice affects, shown below the input field. Reduces decision paralysis without requiring docs. Examples: "Grid layout auto-arranges panels as counts change. Absolute gives pixel-exact positioning for executive presentations." | LOW | Static string per step. Styled as muted text below the field, 12px, no icon. Not a tooltip — always visible. Short enough to scan in 2 seconds. |

### Anti-Features (Commonly Requested, Often Problematic)

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Long interview (10+ questions) | "More info = better output." Feels thorough. | Users abandon long forms. Research across Lovable, v0, and UX studies shows 3-5 questions is the sweet spot before abandonment spikes. The Builder agent already does deep discovery via MCP — the interview supplements, it does not replace. | Cap the interview at 5 questions maximum. Agent must only ask things a human can answer that the Builder cannot resolve automatically via MCP field discovery. |
| Real-time prompt preview while typing | Feels responsive and intelligent — "the AI reads my mind." | At Claude API latency, live previewing on keypress would require a new inference call every 500ms (debounced). Creates a laggy "uncanny valley" experience when the preview is wrong. Not feasible without a fast cheap model in the hot path. | Show the enriched prompt summary after the interview phase, not while typing. That is the correct moment — when the agent has enough context to synthesize a meaningful spec. |
| Drag-to-reorder panels before build | "I want to lay out my dashboard visually before the agent builds it." Feels like Grafana or Metabase. | Pre-arranging panels requires knowing what panels will exist, which is only determined after the Builder agent does SPL discovery. It is premature configuration. Significant implementation complexity for something that precedes the build. | The Builder + Viz Tuner handle layout composition. The wizard captures intent, not visual layout. Post-build editing via `dash:studio:update` is the right surface for layout changes. |
| Streaming animated text for enriched prompt display | "It feels like the AI is thinking — makes the wait feel alive." | SSE streaming for the pipeline already provides that feeling via PipelineDAG. Streaming character-by-character in the summary card requires useRef animation code and makes users wait to read text they need to act on. | Fade-in the complete enriched prompt summary as a block (200ms opacity animation). Fast, readable, actionable. No streaming needed here. |
| Inline prompt autocomplete in the textarea | "Help me write a better prompt as I type, like Copilot." | The interview phase is the prompt-help mechanism. Adding autocomplete to the textarea requires a separate inference call on each pause, adds latency, and creates confusion about what is the user's intent vs the AI's suggestion. | The interview elicits structured intent through targeted questions. The enriched summary shows what the AI understood. This achieves better calibration than autocomplete without the complexity. |
| Mandatory index/data source selector in the wizard | "Force users to pick an index before building." | indexList exists in the store, but SPL data discovery is the Builder agent's core job. Pre-selecting an index means the user must know Splunk index names upfront — exactly the expertise barrier the system removes. Wrong index = failed build. | The interview phase can include an optional "Which Splunk index?" question. Leave it blank to let the Builder auto-discover. Do not make it mandatory in the wizard. |
| Full-page modal for the wizard | "A modal focuses attention on the task." | The existing DashboardsView uses in-page state transitions (fly-out animations from v1.1). A modal would break that pattern, trap keyboard focus away from the pipeline DAG, and create a stacking context conflict with the existing Framer Motion transitions. | Replace the CreateForm in the existing command-selected state of DashboardsView. The wizard occupies the same panel slot. The DAG area to the right remains visible — this reinforces the pipeline metaphor during the interview phase. |

---

## Feature Dependencies

```
Wizard container (new component)
    └──requires──> WizardStep sub-components: AppStep, ThemeStep, LayoutStep, PromptStep, InterviewStep
    └──replaces──> CreateForm.tsx
    └──depends on──> themeList (workflowStore, already loaded)
    └──depends on──> appList (workflowStore, already loaded)

Step indicator
    └──owned by──> Wizard container (manages activeStep index)
    └──depends on──> Framer Motion (exists)

Theme step (MiniDashPreview grid)
    └──depends on──> MiniDashPreview component (exists)
    └──depends on──> themeList in workflowStore (exists, loaded at app startup)

Interview phase
    └──depends on──> QuestionForm component (exists, handles agent Q&A)
    └──depends on──> SSE stream + useSSEStream / useWorkflowSSE hooks (exist)
    └──depends on──> gateway "interview" command (does NOT exist — new gateway work required)
    └──produces──> enriched prompt string

Enriched prompt summary
    └──requires──> Interview phase completion
    └──feeds──> main pipeline run (replaces or augments raw textarea prompt)
    └──must be approved by user before pipeline fires

Inline app creation
    └──requires──> POST /ui/apps gateway endpoint (does NOT exist — new gateway work)
    └──if absent──> app selector degrades to read-only dropdown (acceptable fallback)

Animated step transitions
    └──depends on──> Framer Motion AnimatePresence (exists, used in PipelineDAG)

Interview phase (gateway side)
    └──requires──> a new command recognized by /run endpoint OR a dedicated /ui/interview endpoint
    └──must return structured output: { enriched_prompt: string }
    └──must complete before main pipeline fires (sequential, not parallel)
```

### Dependency Notes

- **Interview phase is the only new backend surface area required.** All frontend patterns (QuestionForm, SSE, Framer Motion) exist. The gateway needs one new "interview" command or endpoint.
- **Interview must degrade gracefully.** If the interview agent fails, times out, or the user skips it, the original raw prompt passes through unchanged. Wizard must never block on interview failure.
- **Enriched prompt requires explicit user approval.** Never silently substitute the AI-generated version. The user sees the enriched summary, confirms or goes back. This is the "show the plan before you act" principle from the Shape of AI stream-of-thought pattern.
- **Inline app creation is a P2 feature.** It blocks on a new gateway endpoint. If that endpoint is not ready for v1.4, the app selector remains a read-only dropdown with a note. Do not build client-side scaffolding without the backend.
- **MiniDashPreview grid has no new dependencies.** Entirely frontend composition of existing components. Lowest-risk differentiator.

---

## MVP Definition

### Launch With (v1.4)

Minimum viable wizard that delivers the AI-infused creation experience.

- [ ] Wizard container component replacing CreateForm, managing 5-step state with Framer Motion transitions
- [ ] Horizontal step indicator (numbered dots, named steps: App / Theme / Layout / Prompt / Interview)
- [ ] App step: existing app dropdown, sticky selection, "None / skip" option
- [ ] Theme step: MiniDashPreview tile grid (replaces dropdown), selectable with ring highlight, "None" tile
- [ ] Layout step: Grid / Absolute button toggle with one-line description per option, defaults to Grid
- [ ] Prompt step: prompt textarea with improved placeholder and 2-3 example hints, Next gated on non-empty
- [ ] Interview phase: fires a gateway "interview" command via existing SSE + QuestionForm, max 5 questions, produces enriched prompt string
- [ ] Enriched prompt summary displayed to user as a read-only approval card before pipeline fires
- [ ] Back navigation that preserves all step state without resetting prior selections
- [ ] Graceful degradation: skip interview if it fails, pass raw prompt to pipeline

### Add After Validation (v1.4.x)

- [ ] Inline app creation combobox ("Create '[name]'"option) — once `/ui/apps POST` gateway endpoint lands
- [ ] Step-specific contextual hint text per step — add if user feedback shows confusion about Grid vs Absolute or other choices
- [ ] Distinct review/confirm step before interview fires — add if analytics show premature "Build" clicks

### Future Consideration (v2+)

- [ ] Interview questions driven by live MCP data discovery (agent sees actual indexes/fields before asking) — requires interview agent to have MCP access, adds latency, v2+ complexity
- [ ] Saved wizard presets ("use last settings") — deferred until run history confirms users return to same config repeatedly
- [ ] Theme creation inline in wizard — conflates two concerns; keep wizard focused on dashboard creation intent, Themes page for theme management

---

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Wizard container + step indicator | HIGH | LOW | P1 |
| Theme step with MiniDashPreview grid | HIGH | LOW | P1 |
| Layout selector (Grid / Absolute) | HIGH | LOW | P1 |
| Back navigation with state preservation | HIGH | LOW | P1 |
| Improved prompt textarea with hints | MEDIUM | LOW | P1 |
| Interview phase (agent Q&A pre-build) | HIGH | HIGH | P1 |
| Enriched prompt summary + user approval | HIGH | MEDIUM | P1 |
| Animated step transitions (Framer Motion) | MEDIUM | LOW | P1 |
| Inline app creation combobox | MEDIUM | MEDIUM | P2 |
| Step-specific contextual hints | MEDIUM | LOW | P2 |
| Review/confirm summary step | MEDIUM | LOW | P2 |
| Interview with live MCP data discovery | HIGH | HIGH | P3 |
| Saved wizard presets | LOW | MEDIUM | P3 |

**Priority key:**
- P1: Must have for v1.4 launch
- P2: Add once core wizard is validated
- P3: Defer to v2+

---

## Competitor Pattern Analysis

| Pattern | Lovable | Vercel v0 | Splunk Ninja v1.4 Approach |
|---------|---------|-----------|---------------------------|
| Pre-generation clarification | Chat Mode + explicit Q&A before build. "From instant generation to collaborative creation." Clarifying questions ask about target audience, features, design preferences. | Iterative chat-based refinement post-generation. No pre-generation interview. | Pre-build interview phase embedded in wizard step 5. Fires before the pipeline using existing Q&A infrastructure. |
| Prompt guidance | Prompting Bible doc (external). No in-UI structured guidance. | Prompt examples in sidebar. Accepts screenshots/Figma as input. | Step-specific hint text + interview questions are the in-UI guidance mechanism. No docs required. |
| Style/theme selection | Visual style gallery during generation when style keywords appear. | Accepts image/Figma reference as style input. | MiniDashPreview grid — most concrete option in this domain. Users see exact colors before committing, not mood boards. |
| Layout type | Responsive-first, no explicit layout type selector. | Component-focused UI, no dashboard layout type. | Grid vs Absolute explicit choice — unique to Splunk Studio, must be surfaced. Dashboard structure changes fundamentally between the two. |
| Progress visibility | Chat thread as implicit progress log. No named steps. | Single-view chat. No step indicator. | Horizontal stepper with named steps. Matches power-user audience who understand the agent pipeline stages. |
| App / deployment target | Supabase deeply integrated. Always has a backend target. | No backend targeting (frontend components only). | App selector in step 1. High-stakes choice — wrong app = wrong deployment, hard to fix after. |

**Key insight from Lovable:** Their most impactful 2025 product improvement was adding clarifying questions *before* generation. Stated rationale: "Most AI mistakes happen because the AI doesn't fully understand what you want to build. A vague prompt leads to assumptions, and assumptions lead to apps that miss the mark." This directly validates the interview phase as a P1 feature, not a nice-to-have.

**Key insight from Nielsen's prompt augmentation research:** "It is much easier to edit existing text than to create text from scratch." Displaying the enriched prompt summary for approval leverages this principle — users refine a synthesized spec rather than composing one from zero.

---

## Sources

- [Lovable — Chat Mode and Follow-up Questions](https://lovable.dev/blog/chat-mode-and-questions) — PRIMARY. Validates pre-build interview; confirms 2025 shift toward collaborative pre-generation planning
- [Jakob Nielsen — Prompt Augmentation UX Patterns](https://jakobnielsenphd.substack.com/p/prompt-augmentation) — Prompt rewrite pattern; enriched summary rationale; anti-pattern of inline autocomplete; "easier to edit than create from scratch"
- [Shape of AI — Follow-Up Patterns](https://www.shapeof.ai/patterns/follow-up) — Context-anchored follow-ups, "zoom in vs zoom out" balance, scannable option sets
- [Shape of AI — Stream of Thought](https://www.shapeof.ai/patterns/stream-of-thought) — "Show the plan before you act" principle; step visibility; progressive disclosure
- [Eleken — Wizard UI Pattern](https://www.eleken.co/blog-posts/wizard-ui-pattern-explained) — Step indicator best practices; progressive disclosure; pitfalls (no progress indicators, forced linear flow, state loss on back)
- [PatternFly Wizard Design Guidelines](https://www.patternfly.org/components/wizard/design-guidelines/) — Review step pattern; optional steps; skip-to-finish; step state types
- [shadcn AI Onboarding Wizard Block](https://www.shadcn.io/blocks/ai-onboarding-wizard) — Reference implementation in identical stack (shadcn/ui, motion/react, Tailwind). 5-step structure, persona cards, capability toggles, deployment summary
- [Vercel — How to Prompt v0](https://vercel.com/blog/how-to-prompt-v0) — Specificity as quality multiplier; iterative refinement; component/feature/data decomposition
- [Intent by Discovery — UX Tigers](https://www.uxtigers.com/post/intent-ux) — "Best clarifying question is the smallest intervention that prevents the largest mistake." Clarifying questions must be asked upfront; AI should never guess intent.
- [Breadcrumb Digital — Progress Indicators](https://www.breadcrumbdigital.com.au/multi-step-form-design-part-1-progress-indicators-and-field-labels/) — Progress dots vs bars vs breadcrumbs; numbered step dots win for 5-step flows; breadcrumbs cause cognitive overload when mixed with progress indicators

---

*Feature research for: AI-infused Dashboard Create Wizard (Splunk Ninja v1.4)*
*Researched: 2026-04-13*
