# Feature Landscape

**Domain:** Smart command forms, live pipeline DAG, prompt-driven theme creation — React control plane embedded in Splunk Enterprise 9.4+
**Researched:** 2026-04-13
**Milestone:** v1.2 Smart Forms & Live Pipeline (supersedes v1.0 initial research)

---

## Context: What Is Already Built

The following are in production and must not be re-implemented:

| Built Feature | Location |
|--------------|----------|
| Generic CommandForm (free-text args + theme/app/index dropdowns) | `CommandForm.tsx` |
| PipelineDAG with 6 hardcoded nodes (Builder, Optimizer, Viz Tuner, Theme Builder, Validator, Deploy) | `PipelineDAG.tsx`, `INITIAL_STEPS` in `workflowStore.ts` |
| Step detection from SSE text scan (keyword match in `_route_stream_json_line`) | `session.py:214` |
| ThemesView `browse / form / running` state machine + ThemeScrollStrip | `ThemesView.tsx` |
| LogPanel (collapsible wrapper over LogTerminal) with flat timestamped log lines | `LogPanel.tsx`, `LogTerminal.tsx` |
| SSE stream with `progress`, `tool_use`, `question`, `complete`, `error`, `heartbeat` types | `useSSEStream.ts` |
| Agent introspection via `/ui/agents` (YAML frontmatter from `.claude/agents/*.md`) | `introspect.py`, used in `ThemesView.tsx` |
| Context endpoint `/ui/context` returning `{ apps, indexes }` | `router.py:165` |
| Theme list endpoint `/ui/themes` serving all `themes/*.json` files | `router.py:143` |
| Human-in-the-loop Q&A via `QuestionForm.tsx` and `/ui/answer/{session_id}` | `QuestionForm.tsx`, `router.py` |
| Abort workflow via `AbortDialog.tsx` and `/ui/cancel/{session_id}` | `AbortDialog.tsx`, `router.py` |

---

## Table Stakes

Features the v1.2 milestone must deliver. Missing any of these means the milestone goal is unmet.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Pipeline DAG icons light up correctly during real agent execution | Currently broken — `event.step` from SSE is free text from Claude's output that sometimes fails to match the 6 canonical `AGENT_ICONS` keys | Low | Root cause documented in detail below; two viable fix approaches |
| Command-specific form fields (replace generic textarea) for the 4 most-used commands | The milestone is named "Smart Forms" — the `create`, `deploy`, `validate`, and `fix` forms all have very different primary inputs that a generic textarea obscures | Medium | One static `COMMAND_FORM_SPEC` registry in code, not dynamic markdown parsing |
| ThemesView restructured: `root → browse OR create`, carousel inside Browse substate | Active requirement from PROJECT.md: "Move carousel into Browse, build prompt-driven Create form" | Low | State machine change from 3 to 4 states; existing ThemeScrollStrip/ThemeMetaPanel move into Browse |
| Prompt-driven Theme Create form with specific structured fields | The existing generic textarea for theme creation is a poor fit — users need palette URL input, hex seeds, style selector, and a name | Medium | Maps exactly to `theme/create.md` argument structure |
| Clean per-agent audit log replacing raw LogTerminal | Active requirement from PROJECT.md: "clean, readable audit log showing what each agent did" | Medium | Requires reliable step tagging (depends on DAG fix) |

---

## Differentiators

Features that make v1.2 stand out within its scope — not just "working" but genuinely useful.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Inline theme color swatches next to theme name in command forms | Every form that has a theme dropdown currently shows only a name; 3 dominant hex colors from `themeList.seriesColors[0..2]` eliminates blind picking | Low | `themeList` already loaded in `workflowStore` — no new data fetch |
| DAG node stays in "running" state until the next agent starts (not just during text emission) | Claude CLI emits text in bursts; a node that flashes on/off during each text block looks broken | Low | Frontend-only change: transition a node from `running` to `complete` only when a different step name arrives in SSE, not on silence |
| Per-agent sections in audit log (icon, name, elapsed time, collapsible entries) | LangSmith and Dagster both group trace steps by agent — a flat timestamp monolog provides no navigational structure for multi-agent runs | Medium | Requires `workflowStore.agentLogs: Record<string, LogEntry[]>` instead of flat `logLines: string[]` |
| Command-specific CTA labels ("Build Dashboard" not "Run Workflow") | Generic labels reduce the user's confidence that they selected the right command; contextual labels confirm intent | Low | One label string per command in the form spec registry |
| Form-level context highlighting: file selector pre-filtered by command type | The `validate`, `deploy`, `optimize`, `update`, and `fix` commands all operate on existing dashboard files — a dropdown pre-filtered to `.json` files in `apps/*/dashboards/` is faster than typing a path | Low | `/ui/context` already returns app list; lazy-load file list per app on selection |
| Palette preview card in Theme Create flow | The `theme/create.md` pipeline runs `color-engine.py --preview` before building — surfacing those color swatches in the UI before the full pipeline runs reduces abandoned creates | Medium | Requires a new `/ui/preview-palette` endpoint that runs the color-engine preview step |

---

## Anti-Features

Do not build these in v1.2. Each would increase scope without proportional user value.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| Dynamic form field generation from agent markdown parsing | Agent `.md` files are unstructured prose — parsing them for form fields is fragile, creates coupling, and has already been ruled out (PROJECT.md decision D-15). Even the "TH-08 interpretation B" mentioned in known tech debt was intentionally not implemented | Define a static `COMMAND_FORM_SPEC` map in TypeScript, keyed by command slug. Maintained like a registry. One spec file. |
| File system browser or file upload widget | Splunk apps run behind a web proxy; arbitrary filesystem browsing from the browser is infeasible and unnecessary | Populate file path dropdowns from `/ui/context` apps list, then lazy-load dashboard file lists per app |
| Real-time color preview while typing in Theme Create form | Generating OKLCH palettes requires a Python subprocess via `color-engine.py`; not viable on keypress events | Show preview only after form submission starts the pipeline — output appears in the running state as an early progress event |
| Free-form hex color parsing (accept any CSS color format) | Input validation complexity, inconsistent results across formats, larger XSS surface area | Accept only 6-char hex codes (#RRGGBB, no alpha, no shorthand), coolors.co / lospec URLs, or style keywords. Three controlled input modes. |
| Separate navigation item for "Audit Log" | The audit log is contextual — it only exists during or after a run. A top-level nav entry would be empty 95% of the time | Render the audit log below the DAG in the running state, replacing the current LogPanel |
| Progress percentage on pipeline nodes | Claude CLI does not emit percentage metrics; any percentage would be fabricated from heuristics and create false expectations | Use the four reliable states: `idle → running → complete → error`. Elapsed timer on each node is sufficient for temporal context. |
| Auto-deploy checkbox on Create/Update forms | One-click deploy after build skips the validation review step that catches structural errors | Keep Deploy as an explicit separate action. The OutputCard after a completed run already surfaces the Deploy button. |
| Re-implementing LangSmith-style token-level trace inspection | LangSmith and Langfuse handle this deeply; adding it here would take weeks and adds no Splunk-specific value | HEC already captures token usage from `result` events (`session.py:262`). Surface aggregate counts in the activity dashboard. |
| Drag-and-drop pipeline reordering | The Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy sequence is contractual — out-of-order execution breaks agent assumptions | The DAG is a fixed visualization. Allow skip-step flags in forms (future feature), not reordering. |

---

## Per-Command Form Specifications

### dash:studio:create

**Primary input:** Natural language description (multi-line textarea, required)
**Secondary fields:** App selector (from `/ui/context`), Theme selector (with swatches), Layout toggle (Grid / Absolute, default: Absolute), Dashboard name override (optional text)
**Run label:** "Build Dashboard"
**Placeholder:** "A KPI dashboard showing error rates and latency for the web tier..."

### dash:studio:update

**Primary input:** Dashboard file selector (dropdown, required)
**Secondary fields:** Change description (multi-line textarea), Theme override (optional, with swatches)
**Run label:** "Apply Updates"

### dash:studio:deploy

**Primary input:** Dashboard file selector (dropdown, required — `.json` files only)
**No free-text field.** App is inferred from file path.
**Run label:** "Deploy to Splunk"

### dash:studio:validate

**Primary input:** Dashboard file selector (dropdown, required)
**Toggle:** Offline only / Also validate against live Splunk (default: offline)
**Run label:** "Validate"

### dash:studio:optimize

**Primary input:** Dashboard file selector (dropdown, required)
**Toggle:** Save as new file / In-place overwrite (default: new file)
**Run label:** "Optimize"

### dash:studio:pull

**Primary fields:** App selector (dropdown), Dashboard name (text input)
**Run label:** "Pull from Splunk"

### dash:studio:review

**Primary input:** Dashboard file selector (dropdown, required)
**Secondary:** Depth toggle (Quick / Standard / Deep, default: Standard)
**Run label:** "Start Review"

### dash:studio:fix

**Primary input:** Problem description (multi-line textarea, required)
**Secondary:** Dashboard file selector (optional, pre-populated from context if unambiguous)
**Run label:** "Fix Dashboard"

### theme:create (prompt-driven, new form)

**Primary input:** Natural language prompt (multi-line textarea)
**Secondary fields:** Palette URL (optional text, labeled "Coolors / Lospec URL"), Hex seeds (optional text, labeled "Hex colors, comma-separated"), Style dropdown (Default / Glassmorphic / Neumorphic / Aurora / Neon / Corporate / Terminal / Organic), Theme name (optional text, auto-derived from prompt)
**Run label:** "Generate Theme"

---

## Pipeline DAG Fix: Root Cause

The core problem is in `session.py:213`:

```python
for step in PIPELINE_STEPS:
    if step in text_content:
        session.current_step = step
        break
```

This matches the FIRST PIPELINE_STEPS keyword found anywhere in the text. Claude's output frequently contains phrases like "The Builder agent will now..." or "Passing to the Theme Builder..." which set `current_step` to the wrong step or too early.

The `event.step` field that arrives in SSE is therefore unreliable as a direct key for `AGENT_ICONS`.

**Fix approach A — gateway side (higher confidence):**
Emit an explicit `step_start` event when a canonical keyword appears at the **start** of a line (regex `r"^(Builder|Optimizer|Viz Tuner|Theme Builder|Validator|Deploy)[\s:—]"`). Frontend transitions node on `step_start`, marks previous node `complete` on the same event. No implicit scanning of narrative text.

**Fix approach B — frontend side (no gateway change):**
In `DashboardsView.tsx`'s `handleSSEEvent`, when `event.type === 'progress'` and `event.step` is set, normalize `event.step` with a case-insensitive substring match against `PIPELINE_STEPS` before calling `updateStep`. The node stays in `running` state until a *different* normalized step name arrives. Acceptable if gateway changes are higher cost.

**DAG node persistence:** In both approaches, add frontend logic: when a new `step_start` arrives for step N, transition step N-1 to `complete` (if it was `running`). This prevents the flash-on-flash-off behavior during quiet periods.

---

## Audit Log: Content and Structure

**Problem with current LogTerminal:** It renders a flat `logLines: string[]` array with lines like `[14:23:01] [Theme Builder] Building color palette...`. There is no grouping, no navigation, and no per-agent timing. For a 5-agent run, the log is a wall of text.

**Target structure:**

| Surface | Content | Format |
|---------|---------|--------|
| Chat bubble (below DAG node) | Last `progress` or `tool_use` message for the currently running agent | 1 line, truncated to 60 chars, updates live |
| Audit log (below DAG, replaces LogPanel) | All agent activity, grouped by agent | One collapsible accordion section per agent, in pipeline order |

**Per-agent section:**
- Header: `[AgentIcon] Agent Name — elapsed time (e.g., "2.4s")`
- Body: timestamped entries: progress messages (narrative text) and tool_use calls (tool name + truncated input)
- Status indicator: spinner while running, checkmark when complete, X on error

**workflowStore change required:**
Replace `logLines: string[]` with `agentLogs: Record<string, LogEntry[]>` where `LogEntry = { ts: number; type: 'progress' | 'tool_use'; message: string }`. The flat `logLines` array can remain as a backward-compat alias if needed for the existing LogTerminal.

**Dependency:** Reliable `event.step` tagging (from the DAG fix) is required for correct grouping. Without the DAG fix, entries would all fall into `[system]` or the wrong agent section.

---

## ThemesView Restructure

**Current state machine:** `browse | form | running`
- `browse` = ThemeScrollStrip + ThemeMetaPanel + CommandGrid (both Browse and Create visible)
- `form` = generic CommandForm (same component as DashboardsView)
- `running` = DAG + LogPanel + Q&A

**Problem:** The carousel is shown immediately on page load with no "entry point" choice. Users who want to Create a theme must scroll past the full carousel to find the Create button. The Create form is indistinguishable from any other command form.

**Target state machine:** `root | browse | create | running`
- `root` = two large action cards: "Browse Themes" (left) and "Create Theme" (right). Minimal chrome.
- `browse` = ThemeScrollStrip + ThemeMetaPanel + "Apply to Dashboard" CTA (existing components, no layout change)
- `create` = the new prompt-driven Theme Create form (specific fields, not generic CommandForm)
- `running` = DAG + AuditLog + Q&A (shared with DashboardsView pattern)

**Browse card CTA:** "Apply to Dashboard" button opens the existing `dash:studio:theme` form (generic CommandForm is acceptable here since the primary input is a dashboard file path).

**Dependencies:** `themeList` loaded (already in `workflowStore`), apps list from `/ui/context` (already loaded), style options list (static constant in new `ThemeCreateForm.tsx`).

---

## Feature Dependencies

```
DAG step fix
  └── Audit log per-agent sections (reliable event.step required for grouping)
  └── Chat bubble accuracy (step name must match AGENT_ICONS for icon display)

Command-specific forms
  └── Theme Create form (same form spec pattern, Theme Create is one command)
  └── ThemesView restructure (Create state needs the new ThemeCreateForm component)

/ui/context endpoint (existing)
  └── All file-picker forms (apps + dashboard file lazy-load)

themeList (existing, in workflowStore)
  └── Theme selector with color swatches (all forms that have a theme field)
  └── ThemesView Browse state (no change)

workflowStore.agentLogs (new)
  └── Audit log accordion component
  └── Chat bubble (derives "current agent" message from agentLogs instead of flat logLines)
```

---

## MVP for v1.2

**Must have — milestone fails without these:**
1. Pipeline DAG step mapping fix (approach A or B — either works, A is preferred)
2. Command-specific forms for `create`, `deploy`, `validate`, `fix` (the 4 highest-frequency commands)
3. ThemesView restructured to `root / browse / create / running`
4. Theme Create form with structured fields (prompt, URL, hex, style, name)

**Should have — high value, realistic within milestone:**
5. Audit log with per-agent accordion sections (replaces LogTerminal)
6. Command-specific forms for remaining 6 commands (`update`, `optimize`, `pull`, `review` + both theme commands)
7. Inline theme color swatches in theme dropdown fields

**Defer — diminishing returns for this milestone:**
8. Palette preview card (requires new gateway endpoint; low user impact vs. effort)
9. DAG node animation polish beyond status-state transitions
10. File list lazy-load per app in file selector (apps dropdown alone is sufficient for MVP)

---

## Sources

- `/opt/projects/splunk-ninja/.planning/PROJECT.md` — milestone requirements, active features, out-of-scope list
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx` — existing generic form
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx` — existing DAG, AGENT_ICONS map
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — step state model, logLines
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py` — PIPELINE_STEPS constant, step detection logic (line 213)
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx` — ThemesView state machine
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — SSE event handling pattern
- `/opt/projects/splunk-ninja/.claude/commands/dash/studio/theme/create.md` — theme create argument spec
- `/opt/projects/splunk-ninja/.claude/commands/dash/studio/create.md` — dashboard create argument spec
- `/opt/projects/splunk-ninja/.claude/commands/dash/studio/deploy.md` — deploy argument spec
- `/opt/projects/splunk-ninja/.claude/commands/dash/studio/fix.md` — fix argument spec
