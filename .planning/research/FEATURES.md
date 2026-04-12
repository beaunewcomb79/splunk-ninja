# Feature Landscape: Splunk Ninja React UI (Agent Orchestration Control Plane)

**Domain:** Agent workflow orchestration UI embedded in Splunk Enterprise
**Researched:** 2026-04-12
**Overall confidence:** HIGH (well-established patterns from LangSmith, Dagster, Prefect, Flowise, LangGraph, AG-UI protocol)

---

## Table Stakes

Features users expect from any agent workflow UI. Missing these and the UI feels broken or untrustworthy.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| **Run trigger with parameter form** | Every pipeline UI (Dagster Launchpad, Prefect, Retool Agents) provides a pre-run config form. Users need to specify target app, dashboard name, theme, etc. before launching. | Low | Form rendered from agent/command introspection; avoid hardcoding fields |
| **Real-time step-level status** | LangSmith, Dagster, Prefect all stream per-step state (pending → running → done/error). Users abandon UIs that show only a spinner with no indication of progress. | Medium | SSE or WebSocket required; HTTP polling is insufficient for the animated experience |
| **Streaming log output** | Prefect, Dagster, and all modern pipeline UIs stream logs line-by-line as the run executes. A post-hoc log dump is not acceptable for multi-minute agent runs. | Medium | FastAPI SSE + EventSource on the client; batch at ~100ms to avoid 25-35 token/s jank |
| **Run history / past runs list** | Dagster run list, Prefect flow runs view, LangSmith trace list. Users need to see what ran, when, and whether it succeeded. | Low–Med | Persist run records in gateway; surface in UI table with status badge, timestamp, duration |
| **Abort / cancel a running workflow** | All mature pipeline UIs (Dagster, Prefect, Restate) support cancellation. Without it, users cannot recover from stuck or misbehaving agents. | Medium | Gateway must expose a cancel endpoint; agent process must be kill-signalable |
| **Error surfacing with context** | LangSmith traces, Dagster run logs — errors shown inline with the step that failed, not buried in a full-text log dump. | Medium | Parse structured error events from SSE stream; render at the node level, not just in a log panel |
| **Agent/command discovery** | Users need to know what commands are available before running them. Flowise, Retool Agents, and OpenAI Agent Builder all present available capabilities from metadata. | Low | Read `.claude/agents/` and `.claude/commands/` dynamically; no hardcoding |
| **Gateway health / liveness indicator** | Users need to know if the gateway is reachable before attempting a run. A "disconnected" state banner is standard. | Low | Heartbeat ping + visible status indicator (green/amber/red); not just error-on-attempt |
| **Output artifact display** | Dagster materializations, Prefect task outputs. The file path of the produced dashboard (JSON/XML) must be surfaced, copyable, and ideally linkable. | Low | Emit artifact events from agent; render as a card with file path + deploy button |

---

## Differentiators

Features that separate this UI from generic pipeline tools and align with the unique Splunk Ninja domain.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **Animated pipeline visualization (construction-site metaphor)** | pixel-agents (VS Code) proves that activity-based character animation creates genuine engagement — agents "typing" or "reading" as they run. Dagster/Prefect show status nodes but no narrative. The construction-site theme (Builder = scaffolding, Optimizer = blueprint review, Theme Builder = painting, Validator = inspection) is memorable and contextual. | High | Use React Flow or CSS/SVG for node graph; animate node state changes; icon/scene per agent rather than generic circle nodes |
| **Info bubbles on active pipeline nodes** | LangSmith shows current trace step; Dagster shows running asset. Going further: show the agent's current action ("Running SPL query…", "Testing base search…") inside the node tooltip or sidebar. This reduces anxiety about "is it doing anything?" | Medium | SSE events carry step-level status messages; map to active node in the graph; auto-scroll |
| **Interactive Q&A during workflow (human-in-the-loop)** | LangGraph interrupt(), Microsoft Agent Framework HITL, Mastra workflows all pause for human input. For Splunk Ninja this means: agent asks "Which index should I use?" and the UI presents a form/dropdown mid-run for the user to answer before the workflow continues. This is the core differentiator from pure CLI usage. | High | Gateway must hold workflow state and expose a resume endpoint; UI listens for `question` SSE events and renders an inline answer form; submit resumes the workflow |
| **3D theme carousel with live panel preview** | Theme tools (Storybook, MUI Theme Creator) show static color swatches. A carousel showing actual sample dashboard panels rendered with each theme's colors — sparklines in theme series colors, KPI backgrounds, table headers — is far beyond what any comparator offers. | High | Use CSS 3D transform for carousel (react-responsive-3d-carousel or custom); render mini-panels using theme JSON tokens; no Splunk REST required for preview |
| **One-click deploy from UI** | Prefect and Dagster stop at "job succeeded." Splunk Ninja can go to "deploy to app X" in the same UI: run the deploy script, reload the view endpoint, and surface a direct link to the live dashboard. | Medium | Wire gateway deploy action; call Splunk REST reload; surface `http://splunk:8000/app/<app>/<name>` as a clickable link |
| **Agent introspection panel** | Flowise exposes node properties visually. Splunk Ninja can surface the actual agent markdown definition (purpose, anti-patterns, conventions) inline — useful for understanding what the Builder or Optimizer will/won't do before launching. | Low | Read `.claude/agents/<name>.md` via gateway; render as collapsible markdown panel |
| **System activity dashboard (Splunk-native)** | Because all agent activity is written to HEC, a Splunk Dashboard Studio panel can visualize LLM call rates, error rates, token usage, and agent durations natively. No external observability tool needed. | Medium | Gateway emits structured HEC events; provide a pre-built dashboard JSON for the activity view; embed in the React page via iframe or UDF |
| **Diff view for optimizer/validator output** | LangSmith shows input/output pairs. For the Optimizer and Validator specifically, showing a before/after diff of the dashboard JSON (or a list of what changed/failed) is more actionable than raw logs. | Medium | Emit diff events from agent; render with a lightweight diff library (react-diff-viewer) |
| **Command parameter schema surfacing** | OpenAI Agent Builder lets you observe the typed edges between nodes. For Splunk Ninja: parse the command markdown for its parameter list and render a typed form (text, dropdown, toggle) with descriptions and defaults. | Medium | Parse structured YAML/frontmatter from command files; generate form dynamically; validate before submit |

---

## Anti-Features

Things to explicitly NOT build in v1. Each has a clear reason and a better alternative.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| **Full LLM observability (token costs, model latency, eval scores)** | LangSmith and Langfuse do this well and deeply. Replicating token-level traces, prompt diffs, and eval datasets is months of work that adds no Splunk-specific value. | Log agent events to HEC; surface aggregate counts (runs, errors, durations) in the activity dashboard. Leave token-level debugging to dev tooling. |
| **Drag-and-drop pipeline builder (changing agent order)** | Flowise, Dagster, and Prefect support DAG authoring. The Splunk Ninja pipeline is a fixed linear sequence (Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy) defined in CLAUDE.md — user-reordering breaks the contract. | Visualize the fixed pipeline; allow skip/include per stage (checkbox to skip Optimizer on a re-run), not reorder. |
| **Custom agent creation from UI** | Retool Agents supports custom tool definition from the UI. Agents here are markdown files with complex prompt engineering. A UI editor for agent definitions adds surface area without reliability. | Surface existing agent definitions read-only. Agent creation stays in `.claude/agents/` files. |
| **Multi-user collaboration / shared sessions** | Google Docs-style presence, session sharing, conflict resolution. Claude Code is a single-process agent — concurrent runs from multiple users would race on filesystem state. | Single-user control plane. Gateway should enforce one active workflow at a time (return 409 if busy). |
| **Mobile-responsive layout** | Splunk Enterprise is a desktop-only product. Responsive breakpoints for small screens add complexity with zero user benefit. | Design for 1280px+ desktop only. |
| **OAuth / SSO for gateway auth** | Out of scope per PROJECT.md. Token rotation and expiry add complexity that can wait for v2. | Static bearer token in the Setup page, stored in browser localStorage or Splunk app config. |
| **HTTP polling for real-time status** | Causes thundering herd at scale; creates visible update lag (500ms+) that breaks the animated pipeline illusion; wastes gateway resources. Explicitly called out as unacceptable in PROJECT.md. | SSE via EventSource (one persistent connection per run); WebSocket as fallback if SSE proves insufficient for bidirectional Q&A. |
| **Full Splunk Dashboard Studio editor embedded** | UDF/Dashboard Framework docs confirm that the source editor and PDF/PNG export are only available inside Dashboard Studio — not in custom React apps. Embedding these would require iframing Dashboard Studio, creating double-Splunk overhead. | Show the produced JSON in a read-only code block with a "copy" button. For editing, link to the dashboard file path and instruct users to use the Studio editor directly. |
| **Per-run cost/token accounting** | Requires instrumenting the Claude API calls at the agent level — non-trivial without SDK changes, and misleading (agents call tools, not just LLM). | Emit event counts and durations to HEC. Token accounting deferred to a future LLM gateway integration. |
| **Inline SPL query editor** | Building a usable SPL editor (autocomplete, syntax highlighting, field awareness) is a separate product. Splunk's own Search & Reporting app does this. | Surface the SPL from the data sources in the produced dashboard JSON as read-only. Link to Search & Reporting for testing. |

---

## Feature Dependencies

```
Gateway API (health + run endpoint)
  └── Run trigger form (needs command schema)
      └── Real-time status (SSE channel from gateway)
          └── Animated pipeline visualization (consumes status events)
              └── Info bubbles on nodes (consumes step-level messages)
          └── Streaming log panel (consumes log events)
          └── Human-in-the-loop Q&A (consumes question events → resume endpoint)
  └── Abort / cancel (needs run ID from gateway)
  └── Output artifact display (needs artifact events from gateway)
  └── One-click deploy (needs deploy endpoint on gateway)

Agent/command discovery
  └── Run trigger form (parameter schema)
  └── Agent introspection panel (agent definition markdown)
  └── Animated pipeline visualization (agent names / ordering)

Run history
  └── Past artifact display (link to prior outputs)
  └── Retry from history (pre-fill form with prior params)

Theme carousel
  └── Theme preview panels (render with selected theme tokens)
  └── Run trigger form (theme selection input)

System activity dashboard
  └── HEC logging pipeline (gateway emits events)
  └── Splunk Studio dashboard (pre-built JSON deployed to app)
```

---

## MVP Recommendation

Prioritize in this order:

1. **Gateway API** — nothing else works without it
2. **Run trigger form** with command/parameter discovery — core value
3. **Real-time SSE status + streaming logs** — animated pipeline depends on this
4. **Pipeline visualization** (static nodes, status-driven state changes) — visual identity
5. **Human-in-the-loop Q&A** — critical differentiator; agents ask questions, users answer in-browser
6. **Abort/cancel** — safety valve for v1
7. **Run history** — basic UX hygiene

**Defer to later phases:**
- 3D theme carousel (complex, visual polish; workflows must work first)
- Animated character scenes (pixel-art metaphor; requires significant CSS/canvas work)
- Diff view (nice-to-have; plain logs sufficient for MVP)
- System activity dashboard (requires HEC pipeline + Splunk dashboard authoring; separate from UI milestone)
- One-click deploy (gateway plumbing; add after basic run loop is stable)

---

## Sources

- LangSmith observability features: https://www.langchain.com/langsmith/observability
- LangSmith trace concepts: https://docs.langchain.com/langsmith/observability-concepts
- Dagster UI and webserver: https://dagster.io/ and https://docs.dagster.io/guides/operate/webserver
- Dagster Launchpad: https://docs.dagster.io/guides/operate/configuration/run-configuration
- Prefect flow runs: https://docs.prefect.io/2.9.0/ui/flow-runs/
- Flowise AI agent builder: https://flowiseai.com/
- pixel-agents (VS Code animated agent visualization): https://github.com/pablodelucca/pixel-agents
- Human-in-the-loop patterns: https://www.permit.io/blog/human-in-the-loop-for-ai-agents-best-practices-frameworks-use-cases-and-demo
- LangGraph interrupt HITL: https://useworkflow.dev/docs/ai/human-in-the-loop
- AG-UI agent-user interaction protocol: https://docs.ag-ui.com/drafts/interrupts
- Microsoft Agent Framework HITL: https://learn.microsoft.com/en-us/agent-framework/workflows/human-in-the-loop
- Retool Agents 2025: https://retool.com/blog/how-agents-in-retool-solves-hard-parts-of-agent-development
- SSE streaming for AI agents: https://akanuragkumar.medium.com/streaming-ai-agents-responses-with-server-sent-events-sse-a-technical-case-study-f3ac855d0755
- React Flow pipeline visualization: https://reactflow.dev/
- Jenkins pipeline visualization rebuild (React/Vite): https://www.jenkins.io/blog/2025/05/02/pipeline-graph-view/
- Langfuse vs LangSmith comparison: https://www.zenml.io/blog/langfuse-vs-langsmith
- Splunk UI toolkit and UDF: https://dev.splunk.com/enterprise/docs/developapps/createapps/buildapps/
- Restate agent execution control: https://www.restate.dev/blog/a-remote-control-for-your-agents
- OpenAI Agent Builder: https://developers.openai.com/api/docs/guides/agent-builder
- LLM observability anti-patterns: https://medium.com/marvelous-mlops/patterns-and-anti-patterns-for-building-with-llms-42ea9c2ddc90
