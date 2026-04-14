# Architecture Research

**Domain:** React UI embedded in Splunk — Dashboard Create Wizard (v1.4)
**Researched:** 2026-04-14
**Confidence:** HIGH (all findings from direct code inspection of the existing codebase)

## Standard Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           Browser (Splunk Web)                           │
├─────────────────────────────────────────────────────────────────────────┤
│   DashboardsView  (3-state machine: grid / form / running)               │
│                                                                           │
│  ┌── grid ──────────────┐  ┌── form ─────────────────────────────────┐  │
│  │ CommandGrid          │  │ getCommandForm('dash:studio:create')     │  │
│  │ CommandCard[]        │  │   → CreateWizard  (NEW — replaces       │  │
│  └──────────────────────┘  │              CreateForm)                │  │
│                             │                                         │  │
│                             │  Step machine: app→theme→layout→       │  │
│                             │    prompt→interview→review              │  │
│                             │  WizardStep components per step        │  │
│                             │  Theme picker: ThemeScrollStrip        │  │
│                             │    + MiniDashPreview thumbnails        │  │
│                             │  Interview: QuestionForm embedded       │  │
│                             │    (pre-run, not post-run)             │  │
│                             └─────────────────────────────────────────┘  │
│                                                                           │
│  ┌── running ─────────────────────────────────────────────────────────┐  │
│  │ PipelineDAG (unchanged)                                            │  │
│  │ QuestionForm (unchanged — mid-run Q&A as before)                  │  │
│  │ LogPanel / AbortButton / OutputCard (unchanged)                   │  │
│  └────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────┤
│  workflowStore (Zustand)                                                  │
│  commands / steps[6] / phase / sessionId / logLines /                    │
│  currentQuestion / themeList / appList / dashboardList                   │
│  + wizardState (local to CreateWizard — NOT in global store)            │
├─────────────────────────────────────────────────────────────────────────┤
│  gatewayStore (Zustand): gatewayUrl / authToken / status                │
└─────────────────────────────────────────────────────────────────────────┘
                               │  REST / SSE
┌─────────────────────────────────────────────────────────────────────────┐
│  FastAPI Gateway (port 8443) — UNCHANGED for v1.4                        │
│  /ui/run  /ui/stream/{id}  /ui/answer/{id}  /ui/context                 │
│  WorkflowSessionManager → _run_agent_task → claude CLI subprocess       │
└─────────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities (v1.4 additions)

| Component | Responsibility | Communicates With |
|-----------|----------------|-------------------|
| `CreateWizard` | Multi-step state machine (app→theme→layout→prompt→interview→review), assembles final args string, calls `onRun` | workflowStore (appList, themeList), `onBack`, `onRun` (same SmartFormProps interface) |
| `WizardStep` | Renders one wizard step: header, progress bar, content slot, back/next buttons | CreateWizard |
| `WizardThemePicker` | Horizontal scroll strip of MiniDashPreview thumbnails; "None" card; confirm button | ThemeScrollStrip (reused) or inline strip |
| `WizardAppSelector` | App dropdown + inline "create new" input that appends to appList | workflowStore (appList) |
| `WizardInterviewPanel` | Pre-run interview: calls `/ui/run` with interview command, subscribes to SSE, shows QuestionForm, collects answers, signals completion | DashboardsView's `handleRun`, `useWorkflowSSE` |
| `WizardReviewStep` | Shows assembled prompt + selections; final "Build Dashboard" confirm | CreateWizard local state |

---

## Integration Points

### How CreateWizard Plugs Into the Existing System

The wizard replaces `CreateForm` in the dispatch table. The dispatch table entry in `components/dashboard/forms/index.ts` is a one-line change:

```typescript
// Before (v1.3):
import { CreateForm } from './CreateForm'
export const COMMAND_FORMS = {
  'dash:studio:create': CreateForm,
  // ...
}

// After (v1.4):
import { CreateWizard } from './wizard/CreateWizard'
export const COMMAND_FORMS = {
  'dash:studio:create': CreateWizard,
  // ...
}
```

`DashboardsView` does not change at all. The `SmartFormProps` interface is unchanged:

```typescript
interface SmartFormProps {
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}
```

`CreateWizard` accepts these same props and calls `onRun('dash:studio:create', assembledArgs)` exactly as `CreateForm` did. The running state, SSE stream, PipelineDAG, and QuestionForm all work identically once the build starts.

### Interview Phase: Two Modes Considered

The "interactive agent interview phase" has two possible architectures. The correct one depends on how deeply the interview needs agent intelligence.

**Mode A — Static interview (recommended for v1.4)**

The wizard collects structured inputs (app, theme, layout, prompt) and presents a final review step before calling `onRun`. The "interview" is the wizard steps themselves — no agent involved until Build is clicked. The QuestionForm already handles mid-run agent Q&A via `AskUserQuestion` tool calls during the actual build.

This is the lower-risk path: all existing SSE/Q&A plumbing is untouched, and the wizard is pure client-side state. The build agent can still ask clarifying questions after the run starts using the existing mechanism.

**Mode B — Pre-run agent interview (higher complexity)**

The wizard calls `/ui/run` with a special interview command (e.g., `/dash:studio:interview`) that collects context without building. The SSE stream drives QuestionForm inside the wizard (not in running state), the interview completes with a `complete` event, and then the wizard transitions to the build phase.

Mode B requires: a new `/dash:studio:interview` command, a new gateway session lifecycle that does NOT transition `DashboardsView` to running state (or a sub-session concept), and careful orchestration of the SSE stream lifecycle. This is significant complexity with unclear user value over Mode A's review step.

**Recommendation: Mode A for v1.4, Mode B as future enhancement.** The wizard steps themselves constitute the interview. The review step shows the assembled description and lets users refine before building.

### Theme Picker Integration

`ThemeScrollStrip` is the correct reusable component for the wizard's theme step. It already:
- Accepts `themes: ThemeData[]`, `selectedIndex: number`, `onSelect: (index: number) => void`
- Renders `ThemeCard` which contains `MiniDashPreview` thumbnails
- Supports keyboard navigation and CSS snap scrolling

The wizard wraps `ThemeScrollStrip` with its own `selectedThemeIndex` state. When confirmed, the selected theme name is stored in wizard state and eventually appended to the assembled args string as `--theme <name>`.

A "None (no theme)" option must be added as a leading card in the wizard's theme list display (not in `ThemeScrollStrip` itself — keep that component clean):

```typescript
// In WizardThemePicker:
// Render a special "None" card at index 0 before ThemeScrollStrip's themes
// OR handle index=-1 as "no theme" convention
```

### App Selector with Inline Creation

The existing `Select` dropdown bound to `workflowStore.appList` works for known apps. The "inline new app creation" requirement means users can type an app name that does not exist yet and the wizard accepts it.

The correct pattern: a combobox (input + dropdown) rather than a pure select. When the user types a value not in `appList`, a "Create new app: <typed-value>" option appears. Selecting it uses the typed value as the app name. No gateway call is needed — app creation happens as part of the build pipeline when the agent runs.

This can be implemented with a controlled `Input` + `Select` combination or a single combobox component. The shadcn/ui `Command` component (cmdk under the hood) supports this pattern well.

### Wizard State Machine

The wizard is a local state machine inside `CreateWizard`. It does NOT belong in `workflowStore` because:
1. The wizard is transient — it resets on every `onBack` navigation
2. `workflowStore` stores run session state (steps, logs, questions) — wizard is pre-run configuration
3. Keeping it local avoids polluting the global store with form-phase state

```typescript
type WizardStep = 'app' | 'theme' | 'layout' | 'prompt' | 'review'

interface WizardState {
  step: WizardStep
  selectedApp: string | null        // from appList or user-typed new app name
  isNewApp: boolean                 // true when selectedApp is not in appList
  selectedTheme: string | null      // theme name, null = no theme
  selectedLayout: 'grid' | 'absolute'
  prompt: string
}
```

State lives in `useState<WizardState>` inside `CreateWizard`. The `setStoreApp` action from `workflowStore` should be called on app selection to maintain sticky selection across sessions (existing FRM-22 behavior).

### Args Assembly

The wizard's final step calls `onRun` with a single assembled string:

```typescript
function buildFinalArgs(state: WizardState): string {
  let args = state.prompt.trim()
  if (state.selectedApp) args += ` --app ${state.selectedApp}`
  if (state.selectedTheme) args += ` --theme ${state.selectedTheme}`
  if (state.selectedLayout !== 'grid') args += ` --layout ${state.selectedLayout}`
  return args
}
```

This is identical to what `CreateForm.buildFinalArgs()` did. The gateway receives `arguments: string` and passes it to the claude CLI unchanged — no gateway modifications needed.

---

## Recommended Project Structure (new files for v1.4)

```
ui-src/src/
├── components/
│   └── dashboard/
│       └── forms/
│           ├── index.ts                  MODIFIED — swap CreateForm → CreateWizard
│           ├── CreateForm.tsx            REPLACED by wizard/ (keep file for reference or delete)
│           └── wizard/                   NEW directory
│               ├── CreateWizard.tsx      NEW — top-level wizard, SmartFormProps interface
│               ├── WizardStep.tsx        NEW — step shell: progress bar + heading + slot
│               ├── WizardAppSelector.tsx NEW — combobox: dropdown + inline new-app creation
│               ├── WizardThemePicker.tsx NEW — wraps ThemeScrollStrip, adds "None" card
│               └── WizardLayoutPicker.tsx NEW — Grid/Absolute radio with descriptions
```

Supporting components that are reused unchanged:
- `components/themes/ThemeScrollStrip.tsx` — reused in WizardThemePicker
- `components/themes/MiniDashPreview.tsx` — reused inside ThemeCard inside ThemeScrollStrip
- `components/workflow/QuestionForm.tsx` — reused unchanged in running state

No gateway changes required for Mode A.

---

## Architectural Patterns

### Pattern 1: Local Wizard State Machine (not global store)

**What:** All wizard step progression, form field values, and selection state lives in `useState` inside `CreateWizard`. The global `workflowStore` is not extended with wizard state.

**When to use:** When state is transient, scoped to a single component's lifetime, and does not need to be read by sibling or parent components.

**Trade-offs:** Wizard state is lost on unmount (acceptable — wizard resets on Back). Avoids store bloat. The only global state written during the wizard is `setSelectedApp` (sticky app FRM-22) — this is an existing store action, not new state.

```typescript
// CreateWizard.tsx
const [wizardState, setWizardState] = useState<WizardState>({
  step: 'app',
  selectedApp: storeApp,     // pre-populate from sticky store value
  isNewApp: false,
  selectedTheme: null,
  selectedLayout: 'grid',
  prompt: '',
})
```

### Pattern 2: Plug-In Form via Dispatch Table (unchanged from v1.2)

**What:** The dispatch table in `forms/index.ts` maps `'dash:studio:create'` to `CreateWizard`. `DashboardsView` is unchanged — it resolves the component via `getCommandForm()` and renders it with the `SmartFormProps` interface.

**When to use:** This pattern is already established. Adding the wizard is a one-line change to the dispatch table.

**Trade-offs:** None. The interface is stable. All other command forms continue working without modification.

### Pattern 3: Step Navigation Without Router

**What:** Wizard step transitions are driven by local state (`setWizardState(s => ({...s, step: 'theme'}))`). No URL routing, no React Router. The wizard lives entirely within the 'form' page state of `DashboardsView`.

**When to use:** When the wizard is a single-page flow inside an existing view that already manages its own state machine.

**Trade-offs:** The back button within the wizard steps uses wizard-local state. The "Back to commands" button calls `onBack()` which resets to the grid. There are two levels of "back": within the wizard (step navigation) and out of the wizard (page state machine). These must not be conflated.

The wizard's internal back button must decrement the step, not call `onBack`. `onBack` is only called from step 0 (first step, app selector) when the user wants to go back to the command grid.

### Pattern 4: Theme Picker Reuse Without Modification

**What:** `ThemeScrollStrip` is used as-is inside `WizardThemePicker`. The wizard does not fork or copy the carousel component.

**When to use:** When an existing component's props interface exactly matches the need.

**Trade-offs:** `ThemeScrollStrip` takes `themes: ThemeData[]`, `selectedIndex: number`, `onSelect: (index: number) => void`. The wizard maintains its own `selectedThemeIndex` state and maps index back to `themeList[index].name` when confirming. The "None" option is handled by the wrapper, not the strip itself.

---

## Data Flow

### Wizard to Run Workflow

```
User navigates wizard steps (local state only)
    ↓
App selected → WizardState.selectedApp
    setStoreApp(app) to maintain FRM-22 sticky selection
Theme selected → WizardState.selectedTheme
Layout selected → WizardState.selectedLayout
Prompt entered → WizardState.prompt
    ↓
Review step: user sees assembled description + all selections
    ↓
User clicks "Build Dashboard"
    ↓
CreateWizard.buildFinalArgs() → argsString
    ↓
onRun('dash:studio:create', argsString)
    ↓
DashboardsView.handleRun() (unchanged)
    ↓
POST /ui/run { command, arguments, splunk_user }
    ↓
Gateway spawns claude CLI subprocess (unchanged)
    ↓
SSE stream → useWorkflowSSE → workflowStore
    ↓
DashboardsView transitions to 'running' state
PipelineDAG activates
```

### Mid-Run Agent Questions (unchanged)

```
claude CLI emits AskUserQuestion tool_use
    ↓
Gateway: _route_stream_json_line → question event
    ↓
SSE: { type: 'question', tool_use_id, questions }
    ↓
useWorkflowSSE: setQuestion(payload)
    ↓
workflowStore.currentQuestion set, phase → 'paused'
    ↓
DashboardsView renders QuestionForm (unchanged)
    ↓
User answers → POST /ui/answer/{sessionId}
    ↓
Gateway: inject_answer → session.qa_event.set()
    ↓
claude CLI resumes
```

### Theme Preview in Wizard

```
workflowStore.themeList already loaded by useThemeList()
    ↓
WizardThemePicker receives themeList prop (from CreateWizard)
    ↓
ThemeScrollStrip renders ThemeCard[] with MiniDashPreview
    ↓
User browses (index changes, no network calls)
    ↓
User selects → selectedThemeIndex stored in WizardState
    ↓
Review step shows selected theme name + MiniDashPreview
    ↓
Build: theme name appended as --theme flag
```

---

## New vs Modified: Explicit File Inventory

| File | Status | Change |
|------|--------|--------|
| `components/dashboard/forms/wizard/CreateWizard.tsx` | NEW | Top-level wizard component, SmartFormProps interface, assembles args |
| `components/dashboard/forms/wizard/WizardStep.tsx` | NEW | Step shell: progress indicator, heading, content slot, back/next buttons |
| `components/dashboard/forms/wizard/WizardAppSelector.tsx` | NEW | Combobox: app dropdown + inline new-app creation |
| `components/dashboard/forms/wizard/WizardThemePicker.tsx` | NEW | Wraps ThemeScrollStrip, handles "None" card, confirms selection |
| `components/dashboard/forms/wizard/WizardLayoutPicker.tsx` | NEW | Grid/Absolute radio cards with description text |
| `components/dashboard/forms/index.ts` | MODIFIED | Swap `CreateForm` import for `CreateWizard`; one line change |
| `components/dashboard/forms/CreateForm.tsx` | REPLACED | Keep for reference or delete; CreateWizard supersedes it |
| `views/DashboardsView.tsx` | UNCHANGED | No changes — wizard plugs in via dispatch table |
| `hooks/useWorkflowSSE.ts` | UNCHANGED | No changes |
| `stores/workflowStore.ts` | UNCHANGED | No new state needed (wizard state is local) |
| `stores/gatewayStore.ts` | UNCHANGED | |
| `agent-gateway/src/ui/router.py` | UNCHANGED | No new endpoints needed |
| `agent-gateway/src/ui/session.py` | UNCHANGED | |
| `components/themes/ThemeScrollStrip.tsx` | UNCHANGED | Reused as-is in WizardThemePicker |
| `components/themes/MiniDashPreview.tsx` | UNCHANGED | Reused as-is inside ThemeCard |
| `components/workflow/QuestionForm.tsx` | UNCHANGED | Still handles mid-run agent questions in running state |

---

## Anti-Patterns

### Anti-Pattern 1: Adding wizard state to workflowStore

**What people do:** Add `wizardStep`, `wizardApp`, `wizardTheme`, `wizardLayout`, `wizardPrompt` to the global Zustand store to make them shareable.

**Why it's wrong:** Wizard state is transient and scoped to the form phase. The store is reset on `reset()` calls and when navigating back to grid. Adding pre-run configuration to the same store that manages active run sessions creates coupling between unrelated concerns. If the user navigates away and back, stale wizard state in the store produces confusing pre-fills.

**Do this instead:** Keep wizard state in `useState` inside `CreateWizard`. The only store interaction is `setSelectedApp` (FRM-22 sticky selection) — this is an existing action, not a new concern.

### Anti-Pattern 2: Calling onRun multiple times (for the interview)

**What people do:** Call `onRun` once for the interview phase (to get agent questions), then call it again with the refined prompt for the actual build — believing this creates a two-phase conversation.

**Why it's wrong:** `onRun` triggers `DashboardsView.handleRun` which calls `/ui/run`, starts a gateway session, and immediately transitions `DashboardsView` to `'running'` state. The wizard is unmounted. There is no mechanism to "stay in wizard mode" while an SSE session is active. The second `onRun` call would fail with HTTP 409 (session already active).

**Do this instead:** The wizard itself is the interview. Use the review step to let users refine their prompt before building. The build agent uses `AskUserQuestion` after the run starts for any remaining clarifications — this mechanism already exists and works.

### Anti-Pattern 3: Forking ThemeScrollStrip for the wizard

**What people do:** Copy `ThemeScrollStrip` into a new `WizardThemeStrip` component with slightly different styling or behavior.

**Why it's wrong:** Two copies of carousel logic diverge. Bug fixes and style changes must be applied twice.

**Do this instead:** Wrap `ThemeScrollStrip` in `WizardThemePicker`. Add the "None" card logic in the wrapper. Style differences belong in the wrapper's container, not inside the strip.

### Anti-Pattern 4: Making the "new app" combobox create the app immediately

**What people do:** When the user types a new app name in the wizard, trigger a `/ui/run` call or gateway API call to scaffold the Splunk app immediately.

**Why it's wrong:** App creation has dependencies (Splunk must be reachable, the app scaffold may fail). Doing it eagerly in the wizard creates error handling complexity before the user has even confirmed they want to build a dashboard. If the build fails later, the app may already exist in a half-created state.

**Do this instead:** The wizard accepts any string as the app name (including names not in `appList`). The `--app` flag is passed to the build agent, which handles app creation as part of the build pipeline using the existing scaffolding logic. The gateway already handles "create app if not exists" in the deploy agent.

### Anti-Pattern 5: Step navigation using DashboardsView's pageState

**What people do:** Add a `'wizard-app'`, `'wizard-theme'`, etc. to DashboardsView's `pageState` union to track wizard steps as top-level page states.

**Why it's wrong:** `pageState` drives the outer Framer Motion `AnimatePresence` with three branches (grid/form/running). Adding wizard-specific substates to this union means DashboardsView must know about the wizard's internal structure — a clear violation of the dispatch table's abstraction.

**Do this instead:** Wizard steps are internal state of `CreateWizard`. `pageState === 'form'` means "a command form is visible" — which form and which step within it is the form component's concern.

---

## Build Order

Steps are sequenced to deliver a testable increment at each stage and to respect component dependencies.

**Step 1 — WizardStep shell and step machine (no dependencies on theme/app data)**

Build `WizardStep.tsx` (progress bar, heading, back/next buttons, content slot) and the `CreateWizard.tsx` outer component with the step machine driving `WizardStep`. Wire into `forms/index.ts` dispatch table. At this point the wizard renders with empty steps but integrates correctly into DashboardsView — `onBack` and `onRun` work. Test that navigating forward/back through empty steps, then clicking Build, dispatches correctly to the running state.

**Step 2 — WizardLayoutPicker (no external dependencies)**

Build `WizardLayoutPicker.tsx`. This step has no async data requirements — just radio cards with static content. Wire into `CreateWizard` at the layout step. Test that layout selection is reflected in assembled args string (`--layout absolute` or absent for grid).

**Step 3 — WizardAppSelector (depends on workflowStore.appList which loads on mount)**

Build `WizardAppSelector.tsx`. The app list is already loaded by `DashboardsView`'s `useEffect` on mount and stored in `workflowStore.appList`. The combobox reads from this list. Build the inline new-app creation: when typed value is not in appList, show "Create: <value>" option. Wire into `CreateWizard` at the app step. Test with empty appList (shows empty dropdown), non-empty list (shows options), and new app typing (shows create option).

**Step 4 — WizardThemePicker (depends on workflowStore.themeList and ThemeScrollStrip)**

Build `WizardThemePicker.tsx` wrapping `ThemeScrollStrip`. Add the "None" first-card. The `themeList` is pre-cached by `useThemeList()` in `DashboardsView`. Wire into `CreateWizard` at the theme step. Test that theme thumbnails render, selecting a theme updates wizard state, and "None" maps to `selectedTheme: null`. Verify `--theme` flag is absent in assembled args when None is selected.

**Step 5 — Prompt textarea step**

Simple `Textarea` step inside `CreateWizard` — no new component needed (use existing shadcn `Textarea`). This is the same textarea from `CreateForm`, just relocated to a dedicated step.

**Step 6 — Review step**

The final step before Build. Shows: App (with "New" badge if `isNewApp`), Theme (with `MiniDashPreview` thumbnail or "None"), Layout, and the full prompt text. Has an "Edit" link per section to jump back to that step. The primary CTA is "Build Dashboard" which calls `buildFinalArgs()` then `onRun`.

**Step 7 — Integration testing**

Verify the full wizard flow: navigate all steps, go back from step 3 to step 2, confirm selections persist when returning to a step, reach review, click Build, confirm transition to running state, confirm PipelineDAG activates, confirm mid-run `AskUserQuestion` (if agent asks) shows in `QuestionForm`.

---

## Scaling Considerations

This is a single-user control plane. Scaling is not a concern. The only relevant "scale" dimension is theme list size — `themeList` currently holds 13 themes. `ThemeScrollStrip` renders all cards in the DOM (no virtualization). At 13 items this is fine; at 50+ items virtualization should be added to `ThemeScrollStrip`. This is not needed for v1.4.

---

## Sources

All findings from direct code inspection — HIGH confidence, no external sources needed.

- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/CreateForm.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/index.ts`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/workflow/QuestionForm.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeScrollStrip.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCarousel.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/themes/CarouselInline.tsx`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/gatewayStore.ts`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts`
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts`
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/router.py`
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py`
- `/opt/projects/splunk-ninja/.planning/PROJECT.md`

---
*Architecture research for: Splunk Ninja UI v1.4 — Dashboard Create Wizard*
*Researched: 2026-04-14*
