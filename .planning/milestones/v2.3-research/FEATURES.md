# Feature Research

**Domain:** Animated Construction Preview & Build Stats Card (v2.3 milestone)
**Researched:** 2026-04-13
**Confidence:** MEDIUM-HIGH (patterns from v0, Bolt.new, Lovable, AG-UI, Vercel, GitHub Actions, LogRocket UX studies)

---

## Context

This research covers two hero features of the v2.3 milestone:

1. **Animated construction preview** — the "dashboard being built" experience during an active
   workflow run. Currently the pipeline DAG shows agents moving through states but there is no
   visual representation of the dashboard taking shape. The goal is to make the construction feel
   alive, not like waiting for a progress bar.

2. **Build completion stats card** — replaces the current "output file list" with a rich summary
   of what was accomplished: panels created, queries validated, theme applied, time taken, tokens
   used, and a direct "View in Splunk" action.

**What exists today (v2.2):**

- Pipeline DAG: 6-node animated DAG, Framer Motion status transitions (idle/running/complete/error)
- Chat bubbles: text extracted from SSE `progress` events shown below running agent nodes
- Audit log: per-agent accordion with tool_use and progress entries
- Builds section: KV Store-backed list of completed builds with detail popup
- The pipeline DAG is the dominant visual during a run. Construction preview must coexist with it.

---

## Study: How AI Builders Do "Building In Progress"

### v0 (Vercel)

v0 uses a two-column layout during generation: a chat/prompt panel on the left, a live preview
panel on the right. The preview panel transitions through three states:

1. **Skeleton state** — the preview area shows the predicted layout as gray shimmer blocks.
   Panel positions are inferred from the prompt ("a three-panel KPI row with a chart below").
   The shimmer uses a left-to-right wave (`background-position` animation, ~1.5s loop).

2. **Streaming code state** — as tokens stream in, the code editor (also visible) updates in
   real time. The preview re-renders on each meaningful chunk (not every token). React's
   `Suspense`/streaming server components enable progressive hydration.

3. **Live preview state** — when a coherent renderable component is assembled, the preview
   replaces the skeleton with the actual rendered UI. The transition is a fade (not a jump).

Key insight: v0's preview feels alive because **the skeleton matches the expected output shape**.
Generic spinners destroy this — they give no structural promise.

### Bolt.new (StackBlitz)

Bolt uses a three-panel layout: chat (left), code editor (center), live preview (right).

During generation:

1. **File tree animation** — as the AI writes files, they appear in the file tree one by one with
   a subtle slide-in. The active file being written is highlighted. This creates a "watching it
   build" feel even before the preview updates.

2. **Streaming code editor** — code appears in the editor as it streams, line by line. Syntax
   highlighting applies immediately. The cursor blinks at the insertion point.

3. **Instant preview via WebContainers** — Bolt runs a real Node.js server in-browser. When the
   generated code reaches a runnable state, the preview hot-reloads automatically. Users see
   the app appear without a manual "run" step.

Key insight: Bolt's "alive" feeling comes from **visible work at multiple simultaneous layers** —
file tree + code + preview all moving at once. No single update carries the whole burden.

### Lovable

Lovable focuses on the live preview panel as the primary feedback surface. During generation:

1. **Full-screen skeleton** — the preview area starts as a full skeleton matching the
   approximate page structure. Lovable agents plan the layout before writing code.

2. **Progressive component reveal** — as each React component is generated and added to the
   project, it appears in the preview. The transition is a staggered fade-in (each component
   appears ~150ms after the previous one settles).

3. **Diff highlighting** — changes between renders are briefly highlighted in blue. This shows
   the user exactly what was added or modified, reducing "did it change?" uncertainty.

4. **Status text** — below the preview, a small status line shows the current operation:
   "Writing Header component...", "Installing shadcn/ui...", "Running type check...".
   This is separate from the preview so it doesn't disrupt the visual rhythm.

Key insight: Lovable's approach is the most relevant to Splunk Ninja. The preview shows the
**semantic structure being built** (component by component), not just streaming text.

---

## Pattern Analysis: What Makes Construction Feel Alive vs Static

### The "Alive" Signals

From studying v0, Bolt, Lovable, and AG-UI protocol documentation, "alive" comes from:

| Signal | Why It Works | Implementation Cost |
|--------|-------------|---------------------|
| Structural skeleton that predicts final layout | Users recognize the shape; not a generic spinner | MEDIUM — requires knowing panel count before build |
| Multiple simultaneous motion layers | File tree + code + preview moving together; no single bottleneck | HIGH — requires separate signal sources |
| Progressive reveal with stagger | Each panel appearing with a small delay feels like it's materializing | LOW — pure Framer Motion staggerChildren |
| Status text that names the current operation | "Applying ocean-glass theme" beats "Processing..." | LOW — tool_start SSE events already carry this |
| Transition from skeleton to real content | The moment skeleton dissolves into real output is satisfying | MEDIUM — requires detecting build completion |
| Micro-animations on new arrivals | New panels fade+slide in, not just appear | LOW — Framer Motion AnimatePresence |

### The "Static" Anti-Patterns

| Anti-Pattern | Why It Fails | Observed In |
|-------------|-------------|-------------|
| Generic progress bar with no structure | Gives no sense of what's being built | Legacy tools, most spinners |
| Full-screen block: "Building, please wait" | Removes all context; forces user to stare at nothing | Common in early AI builders |
| Text log dump | Every SSE event as a raw text line; cognitive overload, no visual rhythm | Naive streaming implementations |
| Preview that only appears at the end | No "building" experience; just a long pause then done | Tools without streaming |
| Single spinner for the whole duration | Makes 30 seconds feel like 5 minutes | Any tool that doesn't stream |

---

## Concrete Pattern: Dashboard Construction Preview for Splunk Ninja

### The Core Idea

Splunk Ninja knows its output structure before the build completes: a Dashboard Studio JSON
file with N panels arranged in a grid or absolute layout. The Builder agent's first meaningful
tool calls are `Read` (reading templates) and structured planning steps. By the time the
Theme Builder runs, the panel count and panel types are known.

The construction preview should exploit this: show a skeleton dashboard grid from the first
SSE event, then progressively replace skeleton panels with real panel previews as each agent
completes.

### Phase Breakdown

**Phase 1 — Blueprint (first SSE event to Builder completing)**
- Show a skeleton grid: gray shimmering rectangles in the approximate dashboard layout
- Top row: KPI panel skeletons (narrow, tall, 3-4 across)
- Below: chart panel skeleton (wide) and table panel skeleton
- The skeleton is a reasonable guess, not an exact preview — it's a promise, not a screenshot
- Status text beneath the skeleton: "Builder agent — generating data sources..."

**Phase 2 — Structure Emerges (Optimizer + Viz Tuner running)**
- As the Builder completes, fade the skeleton panels to slightly more defined shapes
- Skeleton panels gain header labels (panel names from the JSON, if parseable from tool events)
- Optimizer runs: a brief "consolidating searches" status line, no visual change
- Viz Tuner runs: sparkline and chart placeholders gain type hints (line icon, table icon)

**Phase 3 — Color Applied (Theme Builder running)**
- This is the most visually satisfying moment
- When the Theme Builder's tool_start events begin, the skeleton panels transition to colored states
- Colors come from the selected theme (already known at workflow start, theme is in the form)
- KPI panels gain the theme's background and text colors
- Chart panels gain the theme's first series color as a placeholder line
- This creates the "it's coming to life" moment without waiting for the real file

**Phase 4 — Validation (Validator running)**
- The preview shows a checkmark overlay that scans panel by panel
- Each panel briefly gets a green check as validation passes
- If validation reports errors, panels with issues get an amber border

**Phase 5 — Complete (deploy or finish)**
- All skeleton elements resolve to their final state
- The preview shows a miniaturized version of what was built
- The completion stats card slides in over the preview

### Framer Motion Implementation

The skeleton-to-real transition relies on:

```
containerVariants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.12 } }
}

panelVariants = {
  hidden: { opacity: 0, y: 8 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.25, ease: "easeOut" } }
}
```

Each panel component uses `AnimatePresence` to handle the skeleton → real content swap:
- Skeleton exits with `opacity: 0, scale: 0.98`
- Real content enters with `opacity: 0` → `opacity: 1` fade

The shimmer effect on skeleton panels uses Tailwind's `animate-pulse` class (or a custom
`animate-shimmer` with a sweeping gradient). `animate-pulse` is sufficient and zero-dependency.

---

## Feature Landscape

### Table Stakes (Users Expect These)

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Skeleton dashboard visible from first SSE event | Without any preview, the run is just a progress bar. Users of v0/Lovable expect to see something take shape. | MEDIUM | Skeleton grid hardcoded to reasonable default layout (3 KPIs + 1 chart + 1 table). Theme colors come from the selected theme, available at workflow start. No real data needed. |
| Status text naming the current operation | "Applying theme ocean-glass" is infinitely more informative than "Processing...". AG-UI pattern: every step has a named description. | LOW | Already have `tool_start` SSE events from Agent SDK. Map `ToolUseBlock.name` + key input field to a human-readable label. `Read(file)` → "Reading dashboard file", `Bash(python3 validate)` → "Running validator". |
| Smooth skeleton → real transition | The "reveal" moment is the payoff. A hard swap (skeleton disappears, content appears instantly) wastes the best UX moment. | LOW | `AnimatePresence` on each panel slot. Skeleton fades out as real panel content fades in. Cross-fade duration ~300ms. |
| Theme colors visible during build | The selected theme is known before the build starts. Showing the theme palette early creates the "coming to life" impression. | LOW | Read the theme JSON at workflow start (theme name is in the form submission). Apply background + card colors to skeleton panels immediately. |
| Build completes with a non-empty result signal | Users need to know it worked, not just that the spinner stopped. | LOW | `complete` SSE event already exists. Trigger the stats card reveal on this event. |

### Differentiators (Competitive Advantage)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Panel-level skeleton that reflects planned layout | v0 does this for web components. No Splunk tool does this for dashboards. The skeleton shows "3 KPI cards + timeseries + table" before the JSON exists. | MEDIUM | Builder agent's first tool read (template selection) reveals the layout type. SSE `tool_start` events from `Read` on a template file → decode template name → lookup panel count/types from the 7 known templates. |
| Per-agent phase visualization on skeleton | As each agent completes, the skeleton visually transitions: skeleton → structured → colored → validated → complete. Five distinct visual states, each tied to a real pipeline event. | MEDIUM | State machine: `SKELETON` → `STRUCTURED` → `THEMED` → `VALIDATED` → `COMPLETE`. SSE `agent_complete` events drive transitions. Phase boundary = satisfying micro-moment. |
| Completion stats card replacing output file list | The current "output: foo--ocean-glass--v1.json" is meaningless to users. A stats card showing "12 panels · 8 data sources · 3 tabs · 47s · $0.03" is immediately useful. | MEDIUM | Extract counts from completed build metadata (panel array length from JSON, data source count, tab count, duration_ms from ResultMessage, cost from session). Build a StatsCard component, shown after complete event. |
| Panel names revealed during build | As the Builder agent writes the JSON, panel titles are extractable from `ToolUseBlock.input` (the Write tool's content arg). Surface these as labels on skeleton panels as they're discovered. | HIGH | Requires parsing JSON fragments from Write tool inputs as they stream. Fragile — JSON may be incomplete mid-write. Use only if a complete Write tool call is detected. Low-priority differentiator. |

### Anti-Features (Commonly Requested, Often Problematic)

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Live actual-screenshot preview during build | "Show me the real Splunk dashboard rendering in an iframe as it builds." | Requires deploying and loading the dashboard on every save — too slow (2-5s per reload). Splunk Web would need to be open, authenticated, and auto-refreshing. Creates race conditions if the JSON is partially written. | Show a theme-colored structural skeleton. The real screenshot is available immediately after Deploy — that's the right time for a live preview, not during the build. |
| Real-time streaming JSON viewer | "Show me the JSON being written so I can see what's being generated." | Raw JSON (even pretty-printed) is unreadable to non-developers. The Splunk Ninja audience is dashboard builders, not JSON editors. A 600-line JSON stream in a sidebar creates cognitive overload. | Show panel count and panel type badges as they're discovered. Keep the audit log (accessible via accordion) for users who want raw details. |
| Video recording of the build | "I want to share the build animation as a screen recording." | Out of scope for v2.3. Requires a completely separate capture pipeline. | The completed build detail popup already has the Ninja hero + metadata. That's the shareable artifact. |
| Animated "typing" effect for status text | "The status line types out letter-by-letter like a terminal." | Typewriter animations add 500-1000ms of artificial delay per status message. With fast tool calls (some take <200ms), the typewriter would still be typing when the next status arrives, creating a backlog of staggered text. | Instant text replacement with a subtle fade-in (100ms opacity transition). Fast and clean. |

---

## Build Completion Stats Card

### What Matters to Dashboard Builders

Dashboard builders care about:

| Metric | Why It Matters | Source |
|--------|---------------|--------|
| Panel count | Confirms "did it build the right number of panels?" | `dashboard.visualizations` array length |
| Data source count | Confirms search architecture (base+chain pattern) | `dashboard.dataSources` array length |
| Tab count | Confirms multi-tab structure was created correctly | `dashboard.layout.tabs` count (or 1 if no tabs) |
| Theme applied | Confirms the right color palette was used | From workflow form submission + theme name in filename |
| Build duration | "That was fast" or "why did it take 90 seconds?" — sets expectation for next time | `ResultMessage.duration_ms` from Agent SDK |
| LLM cost | Transparency about token spend. Dashboard builders running multiple iterations want to track cost. | `ResultMessage.total_cost_usd` |
| Token count | Power-user metric. Validates that context was efficient. | `ResultMessage.usage.input_tokens + output_tokens` |
| Validation result | "Did it pass?" — the most important single bit. | Validator agent result (pass/fail/warning count) |

### Reference: Vercel Deployment Summary

Vercel's deployment summary shows: **build time, framework detected, functions count, routes,
regions, and a direct URL**. The card appears in the Vercel dashboard after a deploy and in
PR comments via the Deploy Summary integration. Key design choices:

- Numbers first, labels second (not "Build Time: 45s" but "45s build")
- Grouped into categories: output, performance, coverage
- Each group has an icon and a headline number
- Direct link to the result is the primary CTA

### Reference: GitHub Actions Job Summaries

GitHub teams use `$GITHUB_STEP_SUMMARY` to generate rich completion summaries in Markdown
(tables, badges, emoji indicators). Common patterns:

- Pass/fail table with test names, counts, durations
- A headline "N tests passed, M failed" with color-coded badge
- Collapsible sections for failure details
- Links to artifacts, logs, and PRs

Key insight: summaries that **aggregate scattered information into one place** are most valued.
The current Splunk Ninja build popup shows a file list — that's scattered. A stats card
aggregates into a single glanceable card.

### Reference: LogRocket Async Workflow UX Patterns

From the LogRocket study on async workflow completion states:

> "Success summaries should include what changed (created, updated, or deleted items), count
> of processed results, reasons items were skipped, and links to view results or next steps."

> "For partial failures, provide an itemized receipt breakdown showing successes, failures, and
> skipped items — never oversimplify mixed outcomes as total success or failure."

For Splunk Ninja's build stats card: **show counts with icons, not just text labels**. The
validator result should be a badge (green checkmark / amber warning / red X), not a text line.

### Stats Card Layout Design

```
┌─────────────────────────────────────────────────┐
│  [✓] Build Complete   ocean-glass · v1          │
│  splunk-soc-overview                             │
├────────────┬───────────┬────────────┬───────────┤
│ 12 panels  │ 8 sources │  3 tabs    │  47s      │
│ [grid icon]│ [ds icon] │ [tab icon] │ [clock]   │
├────────────┴───────────┴────────────┴───────────┤
│ [✓] Validation passed  ·  $0.03  ·  4.2K tokens│
├─────────────────────────────────────────────────┤
│  [View in Splunk]   [Update]   [Share]          │
└─────────────────────────────────────────────────┘
```

Key design decisions:
- Headline: status badge + dashboard name + theme + version on one line
- Metrics grid: 4 numbers in a 2x2 or 1x4 grid, each with icon and label
- Validation badge: single most-important quality signal
- Cost + tokens: secondary row, smaller text — transparency without prominence
- Actions: 3 buttons, left-aligned, primary action (View in Splunk) is first

---

## Feature Dependencies

```
Construction Preview (skeleton)
    └──requires──> Theme selection (form submission carries theme name)
    └──requires──> SSE tool_start/tool_end events (Agent SDK v2.1 feature)
    └──requires──> template-to-panel-count mapping (new, low complexity)

Construction Preview (progressive reveal)
    └──requires──> agent_complete events (Agent SDK v2.1 feature)
    └──requires──> Construction Preview (skeleton) [must exist before reveal]

Build Stats Card
    └──requires──> ResultMessage.duration_ms (Agent SDK v2.1 feature)
    └──requires──> Dashboard JSON (built file, read after complete event)
    └──requires──> Builds KV Store entry (v2.2 feature — already exists)

Stats Card "View in Splunk" link
    └──requires──> Fix View in Splunk link (separate v2.3 task)

Stats Card validation badge
    └──requires──> Validator result in SSE complete event or KV Store build entry
```

### Dependency Notes

- **Preview requires theme at start:** The theme is already submitted in the workflow form. The
  gateway receives it in the POST body. It must be passed through to the SSE session so the
  React preview component can apply theme colors to the skeleton immediately.

- **Progressive reveal requires per-agent events:** The `agent_complete` SSE event (from
  `SubagentStop` hook, introduced in Agent SDK migration) is the trigger for each preview
  phase transition. This is a hard dependency on the v2.1 work.

- **Stats card requires JSON parsing:** After the `complete` event, the gateway (or React)
  needs to read the output JSON to count panels, data sources, and tabs. The simplest approach:
  the gateway emits a `build_metadata` SSE event after `complete` with these pre-computed counts,
  avoiding client-side JSON fetching.

---

## MVP Definition

### Launch With (v2.3)

- [ ] Skeleton dashboard preview visible from first SSE event — hardcoded default layout
      (3 KPI + 1 chart + 1 table), shimmer animation, theme colors applied from form submission
- [ ] Status text line below preview naming the current operation from tool_start events
- [ ] Agent phase transitions: skeleton → structured → themed → validated → complete
      driven by `agent_complete` SSE events
- [ ] Build completion stats card: panel count, data source count, duration, validation badge,
      theme name, View in Splunk button
- [ ] Framer Motion stagger on preview panels (each panel enters with 120ms delay)

### Add After Validation (v2.3.x)

- [ ] Template-aware skeleton (builder's first Read tool call reveals template → use real
      panel count/types for skeleton instead of hardcoded default)
- [ ] LLM cost and token count in stats card (requires ResultMessage parsing from Agent SDK)
- [ ] Tab count in stats card (requires JSON parsing after complete)

### Future Consideration (v2.4+)

- [ ] Panel names on skeleton panels (requires parsing JSON fragments mid-stream)
- [ ] Post-deploy screenshot in stats card (requires Playwright + deploy trigger)
- [ ] Animation of "app → project" rename across all UI surfaces

---

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Skeleton dashboard preview (default layout) | HIGH — the hero feature; transforms waiting from passive to engaging | MEDIUM | P1 |
| Status text line (tool_start events) | HIGH — "what is it doing right now?" is the #1 user question during a run | LOW | P1 |
| Build stats card (panel/source count, duration) | HIGH — replaces meaningless file list with useful numbers | MEDIUM | P1 |
| Agent phase transitions on skeleton | MEDIUM — feels polished; each phase is a satisfying micro-moment | MEDIUM | P1 |
| Framer Motion stagger on panel entrance | MEDIUM — low effort, high perceived quality | LOW | P1 |
| Template-aware skeleton (real panel count) | MEDIUM — skeleton accuracy improves; less jarring if final layout differs | HIGH | P2 |
| LLM cost/tokens in stats card | LOW-MEDIUM — appreciated by power users, invisible to casual users | LOW | P2 |
| Tab count in stats card | LOW — only relevant for multi-tab dashboards | LOW | P2 |
| Panel names revealed mid-build | LOW — requires fragile JSON parsing; high risk for moderate gain | HIGH | P3 |

---

## Competitor Feature Analysis

| Feature | v0 (Vercel) | Bolt.new | Splunk Ninja approach |
|---------|------------|----------|----------------------|
| Preview during build | Live React preview, re-renders on each coherent chunk | Live app preview via WebContainers hot-reload | Themed skeleton grid, phase transitions on agent completion — no live render needed |
| Status text | None visible (code editor is the status signal) | File tree + active file highlight | Dedicated status line below preview, named from tool_start events |
| Build completion | Preview just stabilizes; no explicit "done" card | Preview + optional deploy button | Stats card slides in: counts, duration, validation, View in Splunk |
| Multiple motion layers | Code editor + preview | File tree + code + preview | Pipeline DAG (existing) + construction preview (new) |
| Skeleton fidelity | High — matches actual component structure | N/A — WebContainer shows real output | Medium — template-inferred or default layout skeleton |
| Cost/token visibility | None | None | Shown in stats card (secondary row) — Splunk audience cares about LLM spend |

---

## Sources

- v0.dev interaction patterns: [Vercel v0 review](https://skywork.ai/blog/vercel-v0-dev-review-2025-ai-ui-react-tailwind/) and [Trickle blog](https://trickle.so/blog/vercel-v0-review)
- Bolt.new architecture: [PostHog newsletter](https://newsletter.posthog.com/p/from-0-to-40m-arr-inside-the-tech) and [Codrops feature](https://tympanus.net/codrops/2025/05/22/bolt-new-web-creation-at-the-speed-of-thought/)
- Lovable patterns: [UIBakery comparison](https://uibakery.io/blog/lovable-vs-bolt-vs-v0) and [Lovable review](https://skywork.ai/skypage/en/Lovable-AI-Review-2025-Build-Full-Stack-Apps-with-a-Single-Prompt/1973913599103135744)
- AG-UI event schema: [docs.ag-ui.com/concepts/events](https://docs.ag-ui.com/concepts/events)
- Agent status monitoring patterns: [AI UX Design Guide](https://www.aiuxdesign.guide/patterns/agent-status-monitoring)
- Async workflow UI patterns: [LogRocket UX blog](https://blog.logrocket.com/ux-design/ui-patterns-for-async-workflows-background-jobs-and-data-pipelines/)
- Vercel deployment summary: [changelog entry](https://vercel.com/changelog/detailed-deployment-summaries)
- GitHub Actions job summaries: [GitHub blog](https://github.blog/news-insights/product-news/supercharging-github-actions-with-job-summaries/)
- Real-time dashboard UX: [Smashing Magazine](https://www.smashingmagazine.com/2025/09/ux-strategies-real-time-dashboards/)
- Skeleton loading best practices: [LogRocket skeleton UX](https://blog.logrocket.com/ux-design/skeleton-loading-screen-design/)
- Framer Motion stagger: [motion.dev stagger docs](https://www.framer.com/motion/stagger/) and [staggered animations guide](https://medium.com/@onifkay/creating-staggered-animations-with-framer-motion-0e7dc90eae33)

---

*Feature research for: Animated Construction Preview & Build Stats Card (Splunk Ninja v2.3)*
*Researched: 2026-04-13*
