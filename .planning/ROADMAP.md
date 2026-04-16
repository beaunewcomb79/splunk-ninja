# Roadmap: Splunk Ninja UI

## Milestones

- ✅ **v1.0 Splunk Ninja UI** — Phases 1-4 (shipped 2026-04-13)
- ✅ **v1.1 Polish & Refinement** — Phases 5-9 (shipped 2026-04-14)
- ✅ **v1.2 Smart Forms & Live Pipeline** — Phases 10-13 (shipped 2026-04-14)
- ✅ **v1.3 Bug Fixes & UX Polish** — Phases 14-16 (shipped 2026-04-14)
- ✅ **v1.4 Dashboard Create Wizard** — Phases 17-19 (shipped 2026-04-14)
- ✅ **v1.5 Ninja AI Interview** — Phases 20-22 (shipped 2026-04-15)
- ✅ **v2.0 Agent SDK Migration** — Phases 23-26 (shipped 2026-04-15)
- ✅ **v2.1 Agent SDK Integration + Message Quality** — Phases 27-29 (shipped — completed in v2.0 scope)
- ✅ **v2.2 Dashboard Builds & Lifecycle** — Phases 30-33 (shipped 2026-04-16)
- 🚧 **v2.3 Projects, Sync, Live Preview & Polish** — Phases 34-37 (in progress)

## Phases

<details>
<summary>✅ v1.0 Splunk Ninja UI (Phases 1-4) — SHIPPED 2026-04-13</summary>

- [x] Phase 1: Foundation (3/3 plans) — completed 2026-04-13
- [x] Phase 2: Workflow Runner (6/6 plans) — completed 2026-04-13
- [x] Phase 3: Visual Layer (4/4 plans) — completed 2026-04-13
- [x] Phase 4: Observability (2/2 plans) — completed 2026-04-13

</details>

<details>
<summary>✅ v1.1 Polish & Refinement (Phases 5-9) — SHIPPED 2026-04-14</summary>

- [x] Phase 5: Tech Debt & Settings (2/2 plans) — completed 2026-04-14
- [x] Phase 6: Glass Neumorphism Design System (4/4 plans) — completed 2026-04-14
- [x] Phase 7: Dashboards Page Restructure (4/4 plans) — completed 2026-04-14
- [x] Phase 8: Themes Page Restructure (3/3 plans) — completed 2026-04-14
- [x] Phase 9: Activity Dashboard Re-theme (1/1 plans) — completed 2026-04-14

</details>

<details>
<summary>✅ v1.2 Smart Forms & Live Pipeline (Phases 10-13) — SHIPPED 2026-04-14</summary>

- [x] Phase 10: SSE Pipeline Fix (2/2 plans) — completed 2026-04-14
- [x] Phase 11: Audit Log (2/2 plans) — completed 2026-04-14
- [x] Phase 12: Smart Command Forms (3/3 plans) — completed 2026-04-14
- [x] Phase 13: Themes Page Restructure (2/2 plans) — completed 2026-04-14

</details>

<details>
<summary>✅ v1.3 Bug Fixes & UX Polish (Phases 14-16) — SHIPPED 2026-04-14</summary>

- [x] Phase 14: Themes Carousel Fix (1/1 plans) — completed 2026-04-14
- [x] Phase 15: Dashboard Forms Polish (2/2 plans) — completed 2026-04-14
- [x] Phase 16: Settings Persistence Fix (1/1 plans) — completed 2026-04-14

</details>

<details>
<summary>✅ v1.4 Dashboard Create Wizard (Phases 17-19) — SHIPPED 2026-04-14</summary>

- [x] Phase 17: Wizard Scaffold + Core Steps (2/2 plans) — completed 2026-04-14
- [x] Phase 18: App Selector + Theme Picker (2/2 plans) — completed 2026-04-14
- [x] Phase 19: Review Step + Integration (2/2 plans) — completed 2026-04-14

</details>

<details>
<summary>✅ v1.5 Ninja AI Interview (Phases 20-22) — SHIPPED 2026-04-15</summary>

- [x] Phase 20: Gateway Interview Endpoint (1/1 plans) — completed 2026-04-15
- [x] Phase 21: Interview Overlay UI (2/2 plans) — completed 2026-04-15
- [x] Phase 22: Ninja Hero Illustration (1/1 plans) — completed 2026-04-15

</details>

<details>
<summary>✅ v2.0 Agent SDK Migration (Phases 23-26) — SHIPPED 2026-04-15</summary>

- [x] Phase 23: SDK Foundation + Q&A Plumbing (2/2 plans) — completed 2026-04-15
- [x] Phase 24: Multi-Stage Pipeline + Cancellation (1/1 plans) — completed 2026-04-15
- [x] Phase 25: Structured Events + Frontend (2/2 plans) — completed 2026-04-15
- [x] Phase 26: Cleanup + Validation (0/0 plans) — completed 2026-04-15

</details>

### v2.1 Agent SDK Integration + Message Quality (Complete)

**Milestone Goal:** Complete the Agent SDK migration with Python 3.11, format all tool messages as human-readable text server-side, and fix the interview overlay dismissal. Users see clean, readable tool activity in chat bubbles — no raw JSON exposed.

- [x] **Phase 27: Agent SDK Rewrite** - Rewrite session.py with claude-agent-sdk, Python 3.11, canUseTool Q&A, MCP wiring (completed in v2.0 Phases 23-26)
- [x] **Phase 28: Server-Side Message Formatting** - _format_tool_message(), formatted SSE events, chat bubbles show human-readable text (completed in v2.0 Phases 25-26)
- [x] **Phase 29: Interview Fix** - Interview overlay dismisses on Build click, pageState transitions correctly (completed 2026-04-15)

### v2.2 Dashboard Builds & Lifecycle (Complete)

**Milestone Goal:** Track every dashboard built through Splunk Ninja with metadata, expose a Builds section on the Dashboards page, and provide a lifecycle detail popup with action buttons.

- [x] **Phase 30: Build Tracking Infrastructure** - KV Store collection, transforms.conf, gateway complete event with file paths, hash-based filenames (completed 2026-04-16)
- [x] **Phase 31: Build Completion UX** - Splunk link shown on build completion, auto-save metadata to KV Store (completed 2026-04-16)
- [x] **Phase 32: Builds List** - BuildsSection with filter bar, sortable table, glass styling (completed 2026-04-16)
- [x] **Phase 33: Build Detail Popup** - BuildDetailPopup glass-modal with NinjaHero, metadata grid, View/Update/Fix/Publish buttons (completed 2026-04-16)

### v2.3 Projects, Sync, Live Preview & Polish (In Progress)

**Milestone Goal:** Rename app→project throughout the entire stack as one atomic change, fix build list failures and View in Splunk links, auto-deploy dashboards to Splunk on page load, show an animated themed skeleton preview during builds, upgrade agent messages to hide low-level bash noise.

- [x] **Phase 34: Atomic app→project Rename** - Filesystem mv, gateway code, frontend code, agent .md files, backward compat — one atomic commit (completed 2026-04-16)
- [x] **Phase 35: Build UX Fixes + Sync** - Fix builds list, View link, stats card, deploy→view, final prompt storage, dashboard sync (completed 2026-04-16)
- [x] **Phase 36: Animated Construction Preview** - Skeleton panels with theme colors, 5-phase state machine (completed 2026-04-16)
- [x] **Phase 37: Agent Communication Upgrade** - SDK hooks for structured events, hide low-level bash from chat bubbles (completed 2026-04-16)

## Phase Details

### Phase 10: SSE Pipeline Fix
**Goal**: Pipeline DAG icons animate with correct status transitions during real agent execution, and duplicated SSE logic is consolidated into a single reusable hook
**Depends on**: Phase 9
**Requirements**: PIP-01, PIP-02, PIP-03, PIP-05
**Success Criteria** (what must be TRUE):
  1. During a real dash:studio workflow run, each pipeline DAG node lights up (running/complete/error) as the corresponding agent executes — no nodes remain permanently idle
  2. When a new agent step starts, the previous node automatically transitions to the complete state without manual intervention
  3. The final pipeline node turns green (complete) when the workflow finishes
  4. DashboardsView and ThemesView both source their SSE event handling from a single useWorkflowSSE hook — no duplicated handler code exists in either view file
  5. WorkflowRunner.tsx, InfoBubble.tsx, and useElapsedTimer.ts are absent from the codebase
**Plans**: 2 plans
Plans:
- [x] 10-01-PLAN.md — Gateway SUBAGENT_TO_STEP detection + step field on all SSE events
- [x] 10-02-PLAN.md — Extract useWorkflowSSE hook, wire views, delete dead code
**UI hint**: yes

### Phase 11: Audit Log
**Goal**: A clean, readable per-agent audit log is displayed below the pipeline DAG, showing what each agent did during workflow execution grouped by agent
**Depends on**: Phase 10
**Requirements**: PIP-04
**Success Criteria** (what must be TRUE):
  1. After a workflow run completes, an audit log section appears below the pipeline DAG with one accordion entry per agent that executed
  2. Each accordion section is labeled with the agent name and shows timestamped activity entries in chronological order
  3. Expanding an agent's accordion reveals its specific actions, tool calls, and outputs in a readable format — not raw SSE JSON
**Plans**: 2 plans
Plans:
- [x] 11-01-PLAN.md — Add agentLogs data structure to workflowStore and populate from SSE events
- [x] 11-02-PLAN.md — Build AuditLog accordion component and wire into LogPanel
**UI hint**: yes

### Phase 12: Smart Command Forms
**Goal**: Each dash:studio command opens a tailored form interface specific to that command's inputs, replacing the generic freeform arguments text box
**Depends on**: Phase 10
**Requirements**: FRM-01, FRM-02, FRM-03, FRM-04, FRM-05, FRM-06, FRM-07, FRM-08, FRM-09, FRM-10
**Success Criteria** (what must be TRUE):
  1. Selecting any dash:studio command from the command grid opens a form with fields specific to that command — the generic "ARGUMENTS" textarea no longer appears for any command
  2. Commands that operate on existing dashboard files (update, deploy, optimize, validate, theme, fix, review) show a dropdown populated with actual dashboard JSON files from the gateway rather than a blank text field
  3. The Create form has a prompt textarea, optional app selector, and optional theme selector — running it assembles a valid CLI arguments string and kicks off the workflow
  4. The Deploy form has a file picker, app selector, and dark/light mode toggle — the assembled args match what the deploy command expects
  5. Switching between commands resets the form state cleanly — no stale values from a previously selected command carry over
**Plans**: 3 plans
Plans:
- [x] 12-01-PLAN.md — Gateway /ui/context dashboards extension + DashboardFilePicker component
- [x] 12-02-PLAN.md — Build all 8 per-command smart form components
- [x] 12-03-PLAN.md — Dispatch table + wire DashboardsView to use smart forms
**UI hint**: yes

### Phase 13: Themes Page Restructure
**Goal**: The Themes page organizes into Browse and Create tabs — the carousel lives inside Browse and a structured form drives theme creation in the Create tab
**Depends on**: Phase 10
**Requirements**: THM-01, THM-02, THM-03, THM-04
**Success Criteria** (what must be TRUE):
  1. The Themes page shows two tabs (Browse and Create); the theme carousel is visible only when Browse is active
  2. Switching to the Create tab shows a form with a prompt textarea as the primary input and optional style and color fields — no generic CommandGrid or THEME_COMMANDS are present
  3. Typing in the Create form's fields causes the MiniDashPreview to update in real time, reflecting how the generated theme might look
  4. The synthetic THEME_COMMANDS array, CommandGrid usage, and /ui/agents fetch are absent from ThemesView source
**Plans**: 2 plans
Plans:
- [x] 13-01-PLAN.md — Restructure ThemesView to 2-state machine with browseTab pill toggle
- [x] 13-02-PLAN.md — Build ThemeCreateForm with live MiniDashPreview and wire into Create tab
**UI hint**: yes

### Phase 14: Themes Carousel Fix
**Goal**: Scrolling through the theme carousel does not cause the page background to scroll off-screen
**Depends on**: Nothing (independent bug fix)
**Requirements**: THM-10
**Success Criteria** (what must be TRUE):
  1. Scrolling through the carousel on the Themes page — whether by mouse wheel, trackpad, or drag — keeps the page background stationary; no vertical scroll displacement occurs
  2. The carousel interaction feels contained: scroll gestures consumed by the carousel do not propagate to the outer page scroll container
**Plans**: 1 plan
Plans:
- [x] 14-01-PLAN.md — Contain carousel scroll events within carousel container
**UI hint**: yes

### Phase 15: Dashboard Forms Polish
**Goal**: Dashboard command forms correctly load available dashboards, expose app selection on every file-picker, remember selections across command switches, and each per-command form shows only its appropriate fields
**Depends on**: Nothing (independent bug fixes)
**Requirements**: FRM-20, FRM-21, FRM-22, FRM-23, FRM-24, FRM-25, FRM-26
**Success Criteria** (what must be TRUE):
  1. Opening any command form that references dashboard files shows a populated dashboard dropdown — "No Dashboards Found" never appears when dashboard files exist on disk
  2. Every form that includes a dashboard picker also shows an app dropdown; selecting a dashboard without specifying an app is not possible
  3. Switching between commands in the same session preserves the previously selected app and dashboard — the user does not have to re-pick them after switching commands
  4. The Create form includes a "None" option in the theme dropdown and renders a MiniDashPreview of whichever theme is selected; the Theme form shows a Layout Style dropdown defaulting to "Absolute"; the Fix form shows app and dashboard pickers with no theme dropdown
**Plans**: 2 plans
Plans:
- [x] 15-01-PLAN.md — Sticky store state + resilient context fetch (FRM-20, FRM-22)
- [x] 15-02-PLAN.md — FixForm, app dropdowns on all forms, per-form field fixes (FRM-21, FRM-23, FRM-24, FRM-25, FRM-26)
**UI hint**: yes

### Phase 16: Settings Persistence Fix
**Goal**: Gateway settings survive page reloads and the URL field is usefully prefilled when unconfigured
**Depends on**: Nothing (independent bug fix)
**Requirements**: SET-10, SET-11
**Success Criteria** (what must be TRUE):
  1. After saving gateway URL and auth token, a full page reload restores both values from KV Store — the user does not need to re-enter settings on every visit
  2. When no gateway URL has been saved, the URL field shows a prefilled value of http://<server-detected-IP>:8443 rather than being blank; once a URL is saved, that saved value is shown instead
**Plans**: 1 plan
Plans:
- [x] 16-01-PLAN.md — Fix KV Store schema (splunk_user field), add hydration flag, auto-detect gateway URL
**UI hint**: yes

### Phase 17: Wizard Scaffold + Core Steps
**Goal**: The Create command opens a multi-step guided wizard with animated step transitions, persistent state across navigation, a layout picker, a prompt textarea with length gate, and plugs into the existing dispatch table without changing DashboardsView or gateway code
**Depends on**: Phase 16
**Requirements**: WIZ-01, WIZ-02, WIZ-03, WIZ-09, WIZ-10, WIZ-11
**Success Criteria** (what must be TRUE):
  1. Clicking "Create" from the command grid opens a wizard with a visible step indicator showing the full step sequence — the old single-page form is no longer shown
  2. Navigating back from any step shows the previously entered values intact — no field resets on back-navigation
  3. The Layout step presents Grid and Absolute options with visual previews; Absolute is selected by default
  4. The Prompt step shows a large textarea; the "Next" button is disabled until the user has entered at least 20 characters
**Plans**: 2 plans
Plans:
- [x] 17-01-PLAN.md — Install @stepperize/react, build CreateWizard shell + StepIndicator with animated transitions
- [x] 17-02-PLAN.md — Build LayoutPicker + PromptStep, wire dispatch table, placeholder steps for Phase 18/19
**UI hint**: yes

### Phase 18: App Selector + Theme Picker
**Goal**: The App step provides a combobox that lists available apps and lets the user type a new app name inline, and the Theme step shows a selectable thumbnail grid of all themes using MiniDashPreview with a "None" option and visual selection highlight
**Depends on**: Phase 17
**Requirements**: WIZ-04, WIZ-05, WIZ-06, WIZ-07, WIZ-08
**Success Criteria** (what must be TRUE):
  1. The App step's combobox is pre-populated with apps from /ui/context; typing a name not in the list treats it as a new app to scaffold — the typed name flows into the assembled CLI args
  2. The Theme step displays each available theme as a thumbnail card rendered by MiniDashPreview using that theme's actual colors
  3. A "None" thumbnail card is present as the first option and is selectable; selecting it means no theme argument is passed to the build command
  4. Clicking a theme card (or None) applies a visible accent ring/border to indicate selection; only one card is selected at a time
**Plans**: 2 plans
Plans:
- [x] 18-01-PLAN.md — AppCombobox with @base-ui/react Combobox primitive + React.memo on MiniDashPreview
- [x] 18-02-PLAN.md — ThemePicker CSS Grid with MiniDashPreview thumbnails, None option, accent ring selection
**UI hint**: yes

### Phase 19: Review Step + Integration
**Goal**: The Review step presents a summary of all wizard selections with edit links back to each step, and the Build CTA assembles a valid CLI arguments string and triggers the workflow via onRun — completing the end-to-end wizard flow
**Depends on**: Phase 18
**Requirements**: WIZ-12, WIZ-13
**Success Criteria** (what must be TRUE):
  1. The Review step displays app, theme, layout, and prompt as a readable summary card — no field is missing or shown as undefined
  2. Each selection in the summary card has an edit link that jumps back to the corresponding wizard step without clearing other field values
  3. Clicking "Build Dashboard" assembles a CLI-compatible arguments string from all wizard state and calls onRun — the workflow pipeline starts and the wizard view transitions to the running state
**Plans**: 2 plans
Plans:
- [x] 19-01-PLAN.md — Wire App combobox + Theme picker into wizard (Phase 18 completion + React.memo)
- [x] 19-02-PLAN.md — Build ReviewStep with summary card, edit links, Build CTA, production build
**UI hint**: yes

### Phase 20: Gateway Interview Endpoint
**Goal**: The gateway exposes a fast, structured interview endpoint that accepts a user prompt with context and returns a parsed understanding summary plus 2-4 targeted clarifying questions — all in a single synchronous response
**Depends on**: Phase 19
**Requirements**: INT-01, INT-02, INT-03
**Success Criteria** (what must be TRUE):
  1. POST /ui/interview with a prompt, app, theme, and layout returns a JSON body containing a structured understanding object (with data sources, visualizations, layout, and filters sections) and an array of 2-4 clarifying questions — never more than 4
  2. The endpoint responds in under 5 seconds for typical prompts — AsyncAnthropic direct call (not CLI subprocess) ensures low latency
  3. The response structure is consistent enough that the frontend can reliably render it without fallback handling for missing fields
**Plans**: 1 plan
Plans:
- [x] 20-01-PLAN.md — Interview module with Pydantic models, system prompt, AsyncAnthropic wiring, and tests
**UI hint**: yes

### Phase 21: Interview Overlay UI
**Goal**: Clicking "Create Dashboard" opens a Ninja interview overlay over the blurred wizard, walks the user through an understanding card and Q&A, and delivers a refined editable prompt that feeds directly into the build pipeline
**Depends on**: Phase 20
**Requirements**: INT-04, INT-05, INT-06, INT-07, INT-08, INT-09, INT-10
**Success Criteria** (what must be TRUE):
  1. Clicking "Create Dashboard" shows the interview overlay with the wizard form blurred behind it — the overlay presents the structured understanding card before any Q&A begins
  2. Clarifying questions render as clickable option buttons and a free-text fallback; submitting answers triggers the refined prompt to appear in an editable textarea
  3. Clicking "Build Dashboard" on the approval card sends the refined prompt into the existing build pipeline — the workflow runner starts as if the user had submitted from the wizard
  4. "Skip Interview" is always visible and immediately bypasses the overlay, sending the original prompt to the pipeline without modification
**Plans**: 2 plans
Plans:
- [x] 21-01-PLAN.md — interviewStore Zustand store + DashboardsView 'interviewing' pageState + CreateWizard onInterview prop
- [x] 21-02-PLAN.md — NinjaInterviewOverlay container, UnderstandingCard, ClarifyingQuestionPanel, RefinedPromptCard, full wiring
**UI hint**: yes

### Phase 22: Ninja Hero Illustration
**Goal**: A ninja hero SVG illustration appears in the upper left of the interview overlay, embedded inline so no external image requests are made — fully compliant with Splunk's Content Security Policy
**Depends on**: Phase 20
**Requirements**: INT-11, INT-12
**Success Criteria** (what must be TRUE):
  1. The interview overlay displays a ninja hero illustration in its upper-left region — the illustration is visible on first render with no loading state or broken image placeholder
  2. Inspecting the deployed page source shows the SVG content inline in the React component tree — no `<img src>` or external URL references exist for the illustration
**Plans**: 2 plans
Plans:
- [x] 37-01-PLAN.md — Bash subprocess filtering (hide python3 -c, bash -c, curl from chat bubbles)
- [x] 37-02-PLAN.md — SDK SubagentStart/SubagentStop hooks + frontend terminal cleanup
**UI hint**: yes

### Phase 23: SDK Foundation + Q&A Plumbing
**Goal**: Agent execution uses the Anthropic Agent SDK instead of the Claude CLI subprocess — `_run_agent_task` rewritten, agent markdown files loaded as system prompts, MCP servers wired in, and Q&A interactions routed through the `canUseTool` callback gate
**Depends on**: Phase 22
**Requirements**: SDK-01, SDK-02, SDK-03, SDK-04, SDK-05
**Success Criteria** (what must be TRUE):
  1. Starting a workflow run invokes the Agent SDK `ClaudeSDKClient` — no `subprocess.Popen` or CLI process is spawned; the gateway log shows SDK session start messages instead of subprocess launch
  2. The system prompt for each agent run contains the full text of the corresponding `.claude/agents/*.md` file — the self-learning loop is preserved without any subprocess CLI context loading
  3. When an agent asks a clarifying question, the `canUseTool` callback pauses execution and the Q&A flow completes via the existing `POST /ui/answer` endpoint — the agent resumes with the user's answer without process restart
  4. MCP tool calls (Splunk queries, metadata lookups) succeed during SDK-driven runs — the same tools available to CLI subprocess runs are available to the SDK session
**Plans**: 2 plans
Plans:
- [x] 23-01-PLAN.md — Install SDK, rewrite _run_agent_task with query(), agent markdown loading, MCP wiring, _route_sdk_message
- [x] 23-02-PLAN.md — canUseTool Q&A gate with asyncio.Future, PreToolUse dummy hook, inject_answer rewrite, AnswerRequest update

### Phase 24: Multi-Stage Pipeline + Cancellation
**Goal**: The full six-stage dashboard pipeline (Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy) runs as sequential SDK `client.query()` calls within a single session context, with per-stage timeouts and clean interrupt+drain cancellation
**Depends on**: Phase 23
**Requirements**: SDK-06, SDK-07, SDK-08
**Success Criteria** (what must be TRUE):
  1. A full `dash:studio:create` run completes all six pipeline stages via sequential SDK calls — each stage's output is visible in the SSE stream and the final stage produces a deployable dashboard artifact
  2. If a single pipeline stage exceeds its configured timeout, that stage fails with a timeout error and the session aborts cleanly — no stage runs indefinitely
  3. Clicking "Abort" from the UI triggers `client.interrupt()` and the session drains without hanging — the gateway returns to idle state within 5 seconds of the abort request
**Plans**: 1 plan
Plans:
- [x] 24-01-PLAN.md — ClaudeSDKClient lifecycle, session+stage timeouts, interrupt+drain cancellation

### Phase 25: Structured Events + Frontend
**Goal**: The gateway emits typed `agent_start`, `agent_complete`, `tool_start`, and `tool_end` SSE events derived from SDK message types — the React frontend consumes these to drive accurate pipeline DAG transitions, tool-level ChatBubble detail, and per-tool AuditLog durations
**Depends on**: Phase 24
**Requirements**: SDK-09, SDK-10, SDK-11, SDK-12, SDK-13, SDK-14, SDK-15
**Success Criteria** (what must be TRUE):
  1. The SSE stream during a pipeline run contains `agent_start` and `agent_complete` events that directly correspond to each of the six pipeline stages — no keyword heuristics are needed to infer which stage is active
  2. The PipelineDAG transitions each node to running on `agent_start` and to complete on `agent_complete` — the old `SUBAGENT_TO_STEP` and `SCRIPT_TO_STEP` heuristic maps are absent from `session.py`
  3. ChatBubble entries for tool calls show the specific file path, SPL query, or command being executed — not just the tool name
  4. The AuditLog for each agent section shows elapsed milliseconds per tool call, derived from `tool_start`/`tool_end` event timestamps
**Plans**: 2 plans
Plans:
- [x] 25-01-PLAN.md — Emit agent_start/agent_complete/tool_start/tool_end from _route_sdk_message, remove heuristic dicts
- [x] 25-02-PLAN.md — Update useWorkflowSSE, ChatBubble, AuditLog, QuestionForm, production build
**UI hint**: yes

### Phase 26: Cleanup + Validation
**Goal**: Deprecated model IDs are replaced with current values, all dead subprocess code is removed from `session.py`, and the full v2.0 pipeline is validated end-to-end with a real `dash:studio:create` run
**Depends on**: Phase 25
**Requirements**: SDK-16, SDK-17
**Success Criteria** (what must be TRUE):
  1. The gateway codebase contains no references to deprecated model ID strings — all calls use `claude-opus-4-6` or `claude-sonnet-4-6` as appropriate
  2. `session.py` contains no stream-json parser, watchdog loop, or stdin pipe code — the only execution path is the Agent SDK client
  3. A complete `dash:studio:create` run from the browser UI produces a validated dashboard JSON file, all six pipeline stages turn green in the DAG, and no errors appear in the gateway log
**Plans**: TBD

### Phase 27: Agent SDK Rewrite
**Goal**: `session.py` is rewritten to use `claude-agent-sdk` with Python 3.11, agent markdown files loaded as system prompts, MCP servers wired from `.mcp.json`, and the Q&A mechanism uses the `canUseTool` callback instead of stdin injection
**Depends on**: Phase 26
**Requirements**: SDK-20, SDK-21, SDK-22, SDK-23, SDK-24
**Success Criteria** (what must be TRUE):
  1. Running a workflow invokes `claude-agent-sdk` ClaudeSDKClient — no `subprocess.Popen` or `subprocess.run` calls remain in `session.py` for agent execution
  2. Each agent's `.claude/agents/*.md` file is read via `read_text()` and passed as the system prompt — agent capability descriptions and anti-patterns are preserved in every run
  3. MCP tools (Splunk queries, file I/O, Bash) succeed during SDK-driven runs, wired from the same `.mcp.json` configuration the CLI used
  4. When an agent asks a clarifying question, execution pauses via `canUseTool`, the Q&A completes through `POST /ui/answer`, and the agent resumes — no process restart or stub injection required
  5. The gateway process starts with `python3.11` — the startup script or `Dockerfile` references `python3.11` explicitly
**Plans**: 0/0 (completed in v2.0 scope — Phases 23-26 shipped identical functionality)
**Note**: All SDK-20 through SDK-24 requirements were satisfied by v2.0 phases. No additional plans needed.

### Phase 28: Server-Side Message Formatting
**Goal**: All tool call activity is formatted into human-readable text on the server before being sent to the browser — chat bubbles show file paths, truncated commands, subagent names, and SPL queries; users never see raw JSON tool input
**Depends on**: Phase 27
**Requirements**: MSG-01, MSG-02, MSG-03
**Success Criteria** (what must be TRUE):
  1. A `_format_tool_message()` function in `session.py` produces a readable single-line description for every tool call type: Read/Write show the file path, Bash shows the first 80 characters of the command, Agent shows the subagent name, Splunk MCP shows the SPL query
  2. `tool_use` SSE events include a `message` field containing the formatted string alongside the existing `tool` and `input` fields
  3. Chat bubbles in the browser display the formatted `message` text — no raw JSON object or `tool_input` key-value dump is visible to users during any workflow run
**Plans**: TBD

### Phase 29: Interview Fix
**Goal**: The interview overlay dismisses correctly when the user clicks "Build Dashboard", transitioning `pageState` from `'interviewing'` to `'running'` so the workflow pipeline starts without leaving a stale overlay on screen
**Depends on**: Nothing (independent bug fix)
**Requirements**: INT-20
**Success Criteria** (what must be TRUE):
  1. Clicking "Build Dashboard" inside the interview overlay causes the overlay to disappear and the pipeline runner to appear — the user is not left looking at a frozen interview card
  2. The `pageState` in `DashboardsView` transitions from `'interviewing'` to `'running'` on Build click — inspecting React DevTools confirms no intermediate stuck state
  3. "Skip Interview" and "Build Dashboard" both reach the running state — neither path leaves the overlay visible after the workflow has started
**Plans**: TBD
**UI hint**: yes

### Phase 30: Build Tracking Infrastructure
**Goal**: Every dashboard build produces a hash-suffixed output file saved into the Splunk_Ninja app, a complete event carries the file paths to the frontend over SSE, and a KV Store collection backed by transforms.conf holds the build metadata
**Depends on**: Phase 29
**Requirements**: BLD-01, BLD-02, BLD-03, BLD-04
**Success Criteria** (what must be TRUE):
  1. A completed build produces dashboard files with names in the format `<name>--<theme>--v<N>--<hash>.json` and `.xml` inside the Splunk_Ninja app directory — the hash ensures filename uniqueness across builds
  2. The SSE `complete` event payload includes an `output_files` field listing the JSON and XML file paths — the frontend can read these paths without any additional API call
  3. The `ninja_dashboard_builds` KV Store collection exists in Splunk, backed by entries in `collections.conf` and `transforms.conf` with the correct field schema (hash_id, dashboard_name, version, theme, timestamp, project, prompt_summary, file_path, splunk_app_target)
  4. Writing a test record to the KV Store via the REST API and reading it back returns all defined fields with their correct types
**Plans**: 2 plans
Plans:
- [x] 30-01-PLAN.md — Hash generation utility + _FILE_PATH_RE regex update for hash-suffixed filenames
- [x] 30-02-PLAN.md — KV Store collection definition + gateway GET/POST /ui/builds endpoints
**UI hint**: no

### Phase 31: Build Completion UX
**Goal**: When a workflow run finishes, the user sees a clickable Splunk link to the deployed dashboard in the UI, and the build metadata is automatically persisted to the KV Store without any manual action
**Depends on**: Phase 30
**Requirements**: BLD-05, BLD-06
**Success Criteria** (what must be TRUE):
  1. After a build completes, the workflow runner panel shows a "View Dashboard" link that opens the deployed Splunk dashboard in the same browser tab — the link is correctly constructed from the app target and dashboard name received in the complete event
  2. Immediately after a successful build, a corresponding record appears in the `ninja_dashboard_builds` KV Store collection — no user action is required to trigger the save
  3. The auto-saved KV Store record contains the correct dashboard_name, version, theme, timestamp, and file_path as received from the complete event — no fields are blank or undefined
**Plans:** 1/1 plans complete
Plans:
- [x] 31-01-PLAN.md — View in Splunk link + auto-save build metadata to KV Store
**UI hint**: yes

### Phase 32: Builds List
**Goal**: A "Builds" section appears below the command grid on the Dashboards page, showing all dashboards built through Splunk Ninja in a filterable, sortable list — with no internal hash IDs exposed to the user
**Depends on**: Phase 31
**Requirements**: BLD-07, BLD-08, BLD-09, BLD-10
**Success Criteria** (what must be TRUE):
  1. Scrolling down on the Dashboards page reveals a "Builds" section containing a list of past builds — the section is present even when no filters are applied and at least one build exists in the KV Store
  2. Filter controls for project, theme, and date range are present above the list; applying any filter reduces the visible rows to only matching builds — clearing filters restores the full list
  3. Clicking column headers for name, version, theme, or date re-sorts the list in ascending then descending order on successive clicks
  4. Every row displays dashboard name, version, theme, date, and project — no hash ID, file path, or internal identifier is visible in the row
**Plans**: 1 plan
Plans:
- [ ] 32-01-PLAN.md — BuildsSection component with fetch, filter, sort, table; wired into DashboardsView
**UI hint**: yes

### Phase 33: Build Detail Popup
**Goal**: Clicking any build row opens a glass-modal popup featuring the Ninja hero illustration alongside full build metadata and four lifecycle action buttons — with View active and the rest grayed for future milestones
**Depends on**: Phase 32
**Requirements**: BLD-11, BLD-12
**Success Criteria** (what must be TRUE):
  1. Clicking a row in the Builds list opens a modal overlay with glass styling — the Ninja hero illustration is visible in the modal alongside the build's name, version, theme, project, prompt summary, file path, date, and Splunk link
  2. The modal contains four buttons: View, Update, Fix, and Publish — View is active and opens the dashboard URL in the browser; Update, Fix, and Publish are visually grayed and non-interactive
  3. The modal is dismissible by clicking outside it or pressing Escape — dismissing returns the user to the Builds list without any state change
**Plans**: TBD
**UI hint**: yes

### Phase 34: Atomic app→project Rename
**Goal**: The word "app" is replaced by "project" everywhere it is load-bearing — filesystem directory, gateway regex and path guards, frontend store fields and form labels, agent instruction markdown files — in one atomic commit so the system is never in a partial-rename state
**Depends on**: Phase 33
**Requirements**: REN-01, REN-02, REN-03, REN-04, REN-05
**Success Criteria** (what must be TRUE):
  1. The `apps/` directory on the filesystem has been renamed to `projects/` — any existing dashboard JSON and XML files are accessible at `projects/<app>/dashboards/`
  2. Gateway endpoints that previously rejected paths not starting with `apps/` now accept `projects/` paths — a POST to `/ui/deploy` with a `projects/`-prefixed file path returns 200, not 400
  3. The frontend form label "App" reads "Project", the Zustand store field `appList` is `projectList`, and the `--app` CLI flag argument is assembled as `--project` in the run args string
  4. Agent command `.md` files (dash:studio/*) reference `projects/` paths in their examples — no agent instruction file still shows `apps/` in path examples
  5. A KV Store build record written before the rename (containing an `apps/`-prefixed file path) still renders a working View in Splunk link — `parseDashboardPath` handles both `apps/` and `projects/` prefixes without throwing
**Plans:** 3/3 plans complete
Plans:
- [x] 34-01-PLAN.md — Gateway Python + core TypeScript contracts (store, path parsers, backward compat)
- [x] 34-02-PLAN.md — Frontend form components (10 forms, views, CommandForm, labels, --project flag)
- [x] 34-03-PLAN.md — Agent/command .md files, CLAUDE.md, .gitignore, scripts, git mv, atomic commit

### Phase 35: Build UX Fixes + Sync
**Goal**: Dashboard builds reliably appear in the builds list after creation, the View in Splunk link works with the correct URL, the post-build stats card replaces the raw file list, the final prompt is stored and displayable, and every built dashboard is auto-deployed to the Splunk_Ninja app so links are always valid
**Depends on**: Phase 34
**Requirements**: SYNC-01, SYNC-02, UX-01, UX-02, UX-03, UX-04, UX-05
**Success Criteria** (what must be TRUE):
  1. Completing a build causes a new row to appear in the Builds section within 2 seconds — the row is present on the next page load as well as immediately after the run completes
  2. The post-build panel shows a stats card with duration, token count, estimated cost, theme name, panel count, and a validation pass/fail badge — the raw output file list is no longer shown
  3. "View in Splunk" opens the dashboard at `/en-US/app/Splunk_Ninja/<name>` in the same tab — the URL contains the `/en-US/` prefix and the link is never broken for freshly built dashboards
  4. The full prompt text (not truncated) is stored in the KV Store build record and is visible in the build detail popup
  5. On Dashboards page load, any built dashboard not yet deployed to Splunk_Ninja is automatically pushed — "View in Splunk" links in the builds list are always valid without manual deploy steps
**Plans**: 3 plans
Plans:
- [x] 35-01-PLAN.md — Gateway auto-deploy, upsert fix, sync endpoint, BuildRecord final_prompt
- [x] 35-02-PLAN.md — Frontend state fixes: workflowStore, useWorkflowSSE, BuildsSection re-fetch
- [x] 35-03-PLAN.md — BuildStatsCard UI, BuildDetailPopup prompt, page-load sync wiring
**UI hint**: yes

### Phase 36: Animated Construction Preview
**Goal**: While a dashboard build is running, the blurred background behind the workflow overlay shows a live skeleton preview that transitions through visual phases as agents complete — skeleton shimmer gives way to structured panels, then themed colors, then a validation badge, giving the user a real-time sense of progress
**Depends on**: Phase 35
**Requirements**: PREV-01, PREV-02, PREV-03
**Success Criteria** (what must be TRUE):
  1. From the moment the first SSE event arrives, the running overlay background shows a skeleton dashboard (3 KPI panels, 1 chart, 1 table) with a CSS shimmer animation — the user sees this immediately, not after a delay
  2. The skeleton panels use the theme colors selected in the build form from the first render — the color palette is visually recognizable as the chosen theme before any agent has finished
  3. As agents complete (Builder done → STRUCTURED, Theme Builder done → THEMED, Validator done → VALIDATED, workflow complete → COMPLETE), the skeleton visually progresses through each state: panels sharpen, colors saturate, a validation badge appears — the state machine has exactly 5 states and advances only forward
**Plans**: 2 plans
Plans:
- [x] 36-01-PLAN.md — Construction phase utilities (state machine, theme extraction, CSS shimmer)
- [x] 36-02-PLAN.md — ConstructionPreview component + DashboardsView wiring
**UI hint**: yes

### Phase 37: Agent Communication Upgrade
**Goal**: Chat bubbles in the pipeline runner show meaningful, human-readable agent actions — bash subprocess invocations and raw tool inputs are hidden, replaced by structured lifecycle events from SDK hooks that name the actual operation being performed
**Depends on**: Phase 36
**Requirements**: COM-01, COM-02
**Success Criteria** (what must be TRUE):
  1. During a build run, no chat bubble contains text starting with "Running: python3 -c", "bash -c", or similar low-level subprocess invocation strings — only tool names, file paths, SPL queries, and agent action descriptions appear in bubbles
  2. SubagentStart and SubagentStop SDK hook events drive pipeline DAG node transitions for nested agent invocations — the DAG node for a subagent lights up when SubagentStart fires and turns complete when SubagentStop fires, without relying on text-pattern matching
**Plans**: TBD
**UI hint**: yes

## Progress

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 1. Foundation | v1.0 | 3/3 | Complete | 2026-04-13 |
| 2. Workflow Runner | v1.0 | 6/6 | Complete | 2026-04-13 |
| 3. Visual Layer | v1.0 | 4/4 | Complete | 2026-04-13 |
| 4. Observability | v1.0 | 2/2 | Complete | 2026-04-13 |
| 5. Tech Debt & Settings | v1.1 | 2/2 | Complete | 2026-04-14 |
| 6. Glass Neumorphism Design System | v1.1 | 4/4 | Complete | 2026-04-14 |
| 7. Dashboards Page Restructure | v1.1 | 4/4 | Complete | 2026-04-14 |
| 8. Themes Page Restructure | v1.1 | 3/3 | Complete | 2026-04-14 |
| 9. Activity Dashboard Re-theme | v1.1 | 1/1 | Complete | 2026-04-14 |
| 10. SSE Pipeline Fix | v1.2 | 2/2 | Complete | 2026-04-14 |
| 11. Audit Log | v1.2 | 2/2 | Complete | 2026-04-14 |
| 12. Smart Command Forms | v1.2 | 3/3 | Complete | 2026-04-14 |
| 13. Themes Page Restructure | v1.2 | 2/2 | Complete | 2026-04-14 |
| 14. Themes Carousel Fix | v1.3 | 1/1 | Complete | 2026-04-14 |
| 15. Dashboard Forms Polish | v1.3 | 2/2 | Complete | 2026-04-14 |
| 16. Settings Persistence Fix | v1.3 | 1/1 | Complete | 2026-04-14 |
| 17. Wizard Scaffold + Core Steps | v1.4 | 2/2 | Complete | 2026-04-14 |
| 18. App Selector + Theme Picker | v1.4 | 2/2 | Complete | 2026-04-14 |
| 19. Review Step + Integration | v1.4 | 2/2 | Complete | 2026-04-14 |
| 20. Gateway Interview Endpoint | v1.5 | 1/1 | Complete | 2026-04-15 |
| 21. Interview Overlay UI | v1.5 | 2/2 | Complete | 2026-04-15 |
| 22. Ninja Hero Illustration | v1.5 | 0/0 | Complete | 2026-04-15 |
| 23. SDK Foundation + Q&A Plumbing | v2.0 | 2/2 | Complete | 2026-04-15 |
| 24. Multi-Stage Pipeline + Cancellation | v2.0 | 1/1 | Complete | 2026-04-15 |
| 25. Structured Events + Frontend | v2.0 | 2/2 | Complete | 2026-04-15 |
| 26. Cleanup + Validation | v2.0 | 0/0 | Complete | 2026-04-15 |
| 27. Agent SDK Rewrite | v2.1 | 0/0 | Complete | 2026-04-15 |
| 28. Server-Side Message Formatting | v2.1 | 0/0 | Complete | 2026-04-15 |
| 29. Interview Fix | v2.1 | 0/0 | Complete | 2026-04-15 |
| 30. Build Tracking Infrastructure | v2.2 | 2/2 | Complete | 2026-04-16 |
| 31. Build Completion UX | v2.2 | 1/1 | Complete | 2026-04-16 |
| 32. Builds List | v2.2 | 0/0 | Complete | 2026-04-16 |
| 33. Build Detail Popup | v2.2 | 0/0 | Complete | 2026-04-16 |
| 34. Atomic app→project Rename | v2.3 | 3/3 | Complete    | 2026-04-16 |
| 35. Build UX Fixes + Sync | v2.3 | 3/3 | Complete    | 2026-04-16 |
| 36. Animated Construction Preview | v2.3 | 2/2 | Complete    | 2026-04-16 |
| 37. Agent Communication Upgrade | v2.3 | 2/2 | Complete    | 2026-04-16 |
