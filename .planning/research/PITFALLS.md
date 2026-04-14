# Pitfalls Research

**Domain:** AI-infused multi-step wizard, inline create-in-dropdown, and theme thumbnail grid in React/SSE/Splunk
**Researched:** 2026-04-13
**Confidence:** HIGH for React state/form patterns (verified against React 19 docs, community post-mortems, and existing codebase behavior); MEDIUM for AI interview timing (conceptual reasoning from the existing Q&A implementation)

---

## Critical Pitfalls

---

### Pitfall 1: Wizard State Lives in Component State — Back Navigation Loses Everything

**What goes wrong:**
Step state is stored in `useState` inside the wizard component. When a user clicks Back from step 3 to step 2 and then forward again, all step-3 entries (theme selection, layout choice) are reset to defaults. Users who explore the wizard non-linearly lose their work silently.

**Why it happens:**
Natural instinct is to use per-step local state. Each step renders its own form fields with `useState`. Navigating "back" unmounts step 3 and mounts it fresh on return.

**How to avoid:**
Hoist all wizard field values into a single object at the wizard root level — or into Zustand if the wizard persists across navigation. Pass values down as controlled props. Each step reads from the shared object and writes via callbacks. On "Back", the values stay in the parent; the step re-mounts with the same values.

The existing `selectedApp` and `selectedDashboard` sticky selections pattern in `workflowStore` (FRM-22) demonstrates the correct model — apply it to all wizard fields: `selectedTheme`, `selectedLayout`, `wizardPrompt`.

**Warning signs:**
- Step components own their form state with `useState` initialized to empty/null
- "Back" button navigates without lifting/saving current step's values
- Returning to a step shows blank fields

**Phase to address:**
Phase 1 (Wizard scaffold) — define the complete `WizardDraft` type and store before building any step component.

---

### Pitfall 2: AI Interview Phase Starts Too Early — Users Bail Before Describing Anything

**What goes wrong:**
The interview agent fires immediately when the user reaches the Interview step, even if their description is two words. The agent asks a flood of clarifying questions. The user, who expected to just "press Run", perceives the experience as broken or overly demanding and abandons the wizard.

**Why it happens:**
Connecting to the interview agent as soon as the step mounts feels technically clean. There is no gate on prompt quality before handing off.

**How to avoid:**
Gate the interview on a minimum-quality prompt. Require the description field to have at least 20 characters or 4 words before the "Start Interview" button activates. Display a "Tell us more first" hint below the textarea if the threshold is not met. Once the interview begins, the agent should ask at most 3 focused questions in a single batch — not send questions one-by-one with a round-trip per question. The existing `QuestionForm` pattern supports multi-question batches (`question.questions` is an array); the agent prompt should explicitly instruct the interview agent to batch all questions into a single `AskUserQuestion` tool call.

**Warning signs:**
- "Start Interview" button enabled for any non-empty string
- Agent `AskUserQuestion` calls arrive one question at a time with separate `tool_use_id` per question
- Users close the wizard without completing the interview

**Phase to address:**
Phase 2 (Interview step) — define the interview agent prompt with explicit batching instruction; add client-side prompt quality gate.

---

### Pitfall 3: Interview Runs Over the Same SSE Stream as the Build — Paused State Confusion

**What goes wrong:**
The build pipeline uses `WorkflowStatus.PAUSED_FOR_QUESTION` to pause when the agent calls `AskUserQuestion`. If the interview phase reuses the same `/ui/run` + `/ui/stream` + `/ui/answer` flow, the wizard's "Interview" step and the build pipeline's "Builder waiting for input" state become indistinguishable. The pipeline DAG may transition into partial states during the interview, confusing users who see "Builder: running" during what is supposed to be a pre-build interview.

**Why it happens:**
Reusing the existing session/stream infrastructure is the path of least resistance. There is no distinction in the SSE event schema between a pre-build interview question and a mid-build clarification question.

**How to avoid:**
Two viable options:

Option A (recommended): Run the interview as a separate pre-session. POST to `/ui/run` with a synthetic `dash:studio:interview` command whose sole job is to ask clarifying questions and return an enriched prompt string. On `complete`, extract the enriched prompt from the output and then start a second `/ui/run` with `dash:studio:create`. The wizard UI stays on the Interview step until the interview session completes, then auto-advances to a "Confirm + Build" step.

Option B: Add an `interview_phase: bool` flag to the SSE event schema. The frontend reads this flag to decide whether to show the interview UI or the pipeline DAG. Requires gateway changes on both the session manager and the event emitter.

Option A is less risky because it uses existing session mechanics without schema changes.

**Warning signs:**
- Pipeline DAG shows "Builder: running" while the user is still answering interview questions
- `WorkflowStatus.PAUSED_FOR_QUESTION` used for both interview and mid-build pauses
- `PIPELINE_STEPS` step names appear in SSE events during the interview phase

**Phase to address:**
Phase 2 (Interview step) — define the session lifecycle before writing any gateway code.

---

### Pitfall 4: Inline "Create New App" in a Select Dropdown Breaks shadcn/ui Select

**What goes wrong:**
shadcn/ui `Select` is built on Radix UI Primitive. `SelectItem` children must be string values — they are not designed to contain interactive elements (text inputs, buttons). Embedding a text input inside `SelectContent` causes: focus management breakage (typing in the input closes the dropdown), keyboard navigation hijacking (ArrowDown/Up moves Select focus rather than moving the text cursor), and React controlled-vs-uncontrolled state conflicts.

**Why it happens:**
"Inline create" looks like it should live inside the dropdown because that is where the user is already interacting. The natural solution is to add an input as a `SelectItem`, but Radix's Select primitive does not support embedded interactive children.

**How to avoid:**
Use a Combobox pattern instead of Select. shadcn/ui's Combobox (built on `Popover` + `Command`) supports both search and item creation in the same component. The `Command` input at the top handles both filtering existing apps and typing a new app name. Add a "Create [typed text]" option at the bottom of the results list when the typed value does not match any existing app. On selection of the "Create" option, validate the app name format and add it to the local list.

Alternatively, keep the `Select` for existing apps but add a distinct "+ New app..." item at the top. Selecting it switches the field to an inline text input (state swap, not a nested input). This is simpler to implement but less discoverable.

**Warning signs:**
- Text input nested as a child of `SelectItem` or `SelectContent`
- Typing in the "new app" field closes the dropdown unexpectedly
- `onValueChange` fires on every keystroke in the embedded input

**Phase to address:**
Phase 1 (App selector step) — choose the Combobox pattern at the start; retrofitting later is a full component replacement.

---

### Pitfall 5: Theme Thumbnail Grid Re-renders All 13 MiniDashPreviews on Every State Change

**What goes wrong:**
The theme picker renders a grid of 13 `MiniDashPreview` thumbnails. `MiniDashPreview` is a pure SVG/div rendering component. Without memoization, any parent state change (hovering a theme, typing in the prompt, wizard step counter incrementing) re-renders all 13 thumbnails simultaneously. At 13 themes with ~30 DOM nodes each, this is 390 DOM reconciliation operations per keystroke in an adjacent field. On low-end hardware or inside Splunk Web's embedded iframe, this causes visible input lag.

**Why it happens:**
`MiniDashPreview` is a functional component with no `React.memo`. It is cheap at small scale. The problem emerges when 13 instances render inside a wizard that also has controlled text inputs triggering re-renders on every character.

**How to avoid:**
Wrap `MiniDashPreview` in `React.memo`. Its only prop is `theme: ThemeData`, which is a stable object reference loaded once from the gateway and stored in Zustand. `React.memo` with default shallow comparison will prevent re-renders because the `theme` reference never changes between renders triggered by other form fields.

Additionally, debounce any selection highlight animation (hover state) to avoid a re-render cascade for each `mouseenter` event across 13 cards.

**Warning signs:**
- React DevTools Profiler shows 13 `MiniDashPreview` renders per keystroke in the description field
- Input lag appears when focus is on the description textarea and the theme grid is visible simultaneously
- Performance is fine in dev but noticeable in production build (no React DevTools overhead suppression)

**Phase to address:**
Phase 1 (Theme picker step) — wrap with `React.memo` before integrating into the wizard, not after observing lag.

---

### Pitfall 6: "Confirm & Build" Step Passes Stale Wizard State if SSE Reconnects

**What goes wrong:**
The wizard collects app, theme, layout, and enriched prompt across several steps. At the final "Confirm & Build" step, the user clicks "Build Dashboard." The frontend calls `POST /ui/run` with the assembled args string. If the SSE stream drops and reconnects between the wizard completing and the build starting, the session reference is stale. The `/ui/answer` endpoint receives answers for the wrong `tool_use_id` (the old session). The build silently hangs.

**Why it happens:**
`useSSEStream` creates an `EventSource` tied to `sessionId`. If `sessionId` changes (new session created for the build), but the old `EventSource` is not yet closed, events from both sessions arrive in the same handler. `currentQuestion.tool_use_id` may refer to the interview session while the active SSE session is the build session.

**How to avoid:**
Keep `sessionId` as the single source of truth in Zustand. When `POST /ui/run` returns a new `session_id`, immediately update the store and close the old `EventSource` before opening the new one. The `useSSEStream` hook already handles this correctly via its `useEffect` dependency on `sessionId` — but only if the store is updated atomically before the next render. Never hold `sessionId` in local component state alongside Zustand — the two will drift.

Validate the `tool_use_id` in `POST /ui/answer` against the currently active session on the gateway side; the gateway already enforces this but the error surface ("Session not found") is opaque in the UI.

**Warning signs:**
- Two concurrent `EventSource` connections visible in browser Network tab after "Start Interview" + "Start Build" sequence
- "Agent is waiting for your answer" persists after the interview session completed
- `/ui/answer` returns 404 or 409 because `session_id` refers to the completed interview session

**Phase to address:**
Phase 3 (Interview → Build transition) — test with real back-to-back sessions before shipping.

---

### Pitfall 7: Wizard Progress Indicator Shows Steps That Don't Apply to All Paths

**What goes wrong:**
A step indicator (e.g., "Step 2 of 5") is displayed at the top. If the user has already been through an AI interview, the "Interview" step is effectively done — but the indicator still counts it as a step. If the user skips the interview (clicks "Skip" or the feature is disabled), the total step count changes. The indicator is off-by-one or shows completed steps as upcoming.

**Why it happens:**
Step indicators are typically computed as `steps.length` where `steps` is a static array. Conditional steps (interview required vs. optional) are not factored into the total.

**How to avoid:**
Compute the active step list dynamically from wizard state: `const activeSteps = BASE_STEPS.filter(step => !step.condition || step.condition(wizardDraft))`. Use `activeSteps.length` for the total and `activeSteps.findIndex` for the current position. Each step definition carries an optional `condition` function that determines if it applies.

**Warning signs:**
- "Step 3 of 5" displayed when only 4 steps are logically active for the current path
- "Skip interview" reduces total step count but the indicator does not update
- Users report feeling lost about how many steps remain

**Phase to address:**
Phase 1 (Wizard scaffold) — define the step configuration structure with optional condition predicates.

---

### Pitfall 8: App Creation via "Inline New App" Skips the app.conf Scaffold

**What goes wrong:**
The inline "Create new app" flow in the App selector step creates an entry in the `appList` in Zustand and passes `--app NewAppName` to the build agent. The build agent runs, generates the dashboard, and the deploy step fails because the Splunk app does not exist on the filesystem. Or the app exists as an empty directory without `app.conf` and `default.meta`, making it invisible in Splunk UI (`is_visible = true` is required).

**Why it happens:**
"Creating an app" in the UI just means adding a name to a dropdown. The actual Splunk app scaffolding (`app.conf`, `default.meta`, `metadata/default.meta`) must be done separately — either before or after the build.

**How to avoid:**
When the user creates a new app name in the wizard, immediately call `POST /ui/run` with `dash:studio:setup` (or a dedicated `sys:apps:setup` command) before the build starts. This runs the app scaffold script on the server. Only after the scaffold completes should the wizard advance to the build step. Display a brief "Creating app..." loading state during this.

Alternatively, document clearly in the wizard that "new app" names must already be scaffolded (i.e., restrict inline creation to the name and defer actual creation to a post-wizard step). This is simpler but degrades UX.

Do not allow the build to proceed with an unscaffolded app name.

**Warning signs:**
- `--app` argument passes a name that is not present in the `apps/` directory
- Validator step shows "Cannot determine app" or deploy step returns 404 from Splunk REST

**Phase to address:**
Phase 1 (App selector step) — define whether "new app" triggers scaffolding inline or defers it.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Store wizard state in local `useState` per step | Simpler initial implementation | Back navigation loses data; state is not inspectable in Zustand DevTools | Never — always hoist to wizard root |
| Use `Select` instead of `Combobox` for app with inline-create | Matches existing form components | Input focus/keyboard conflicts are unfixable without replacing the component | Never if inline create is a requirement |
| Skip `React.memo` on `MiniDashPreview` | No extra code | Input lag on low-end hardware when 13 thumbnails are mounted simultaneously | Only if theme picker is shown after the description field, not alongside it |
| Reuse the same session for interview + build | Avoids adding a new session lifecycle | Indistinguishable paused states; pipeline DAG shows wrong status during interview | Never — separate sessions prevents a class of race conditions |
| Validate prompt quality only on the server | Simpler client code | Round-trip latency before user gets quality feedback; wasted Claude API calls | Only in prototype, not production |

---

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| SSE + two-session flow (interview then build) | Forget to close the interview `EventSource` before opening the build one | Update `sessionId` in Zustand atomically; `useSSEStream`'s `useEffect` cleanup handles `es.close()` automatically when the dep changes |
| Zustand wizard state + form controlled inputs | Mix Zustand reads with uncontrolled inputs (`defaultValue`) | All wizard fields must be fully controlled: `value={store.field}` + `onChange={store.setField}` |
| shadcn/ui `Select` + Radix Popover | Open the Combobox popover while the wizard's scroll container is overflow-hidden | Radix portals content to `document.body` by default; avoid `overflow: hidden` on ancestor elements that would clip the portal |
| Gateway `/ui/run` command validation | New `dash:studio:interview` command not registered in the gateway's command catalog at startup | Ensure introspection cache includes any new `.claude/commands/*.md` files before running |
| Theme thumbnails in wizard vs. standalone Themes page | Copy the thumbnail rendering without the `React.memo` fix | Extract `MiniDashPreview` memoization at the component level, not the call site |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| 13 un-memoized `MiniDashPreview` renders on every keystroke | Input lag in description textarea; React DevTools shows 13 re-renders per character | `React.memo` on `MiniDashPreview` | Noticeable at 8+ thumbnails, severe at 13+ on embedded Splunk Web |
| Synchronous theme JSON loading on wizard mount | Wizard appears to hang for 200-500ms on first open | Themes are already loaded into Zustand at app boot via `GET /ui/themes`; wizard reads from store, never re-fetches | Only if wizard triggers its own `GET /ui/themes` fetch instead of reading store |
| CSS scroll-snap + 13 full-size ThemeCards in wizard | Scroll performance degrades; cards outside viewport still layout/paint | Use `content-visibility: auto` on off-screen cards, or virtualize with a fixed-window approach | Noticeable inside Splunk Web's constrained iframe viewport |
| Interview agent sending one question per round-trip | User waits 2-5s between each question; wizard feels slow | Batch all questions into a single `AskUserQuestion` call; agent prompt must instruct this explicitly | Every interview with a verbose description |

---

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| No "skip interview" option | Users who know exactly what they want are forced through a question flow they don't need | "Skip" button on the Interview step that submits the raw description directly to the build |
| "Build Dashboard" button active before a theme is selected | User completes the build and gets an unthemed dashboard, then has to re-run | Either require theme selection (block progress) or explicitly label "No theme" as a valid choice with a warning |
| Wizard closes/resets when the browser tab is backgrounded | SSE heartbeat keeps the session alive, but if the wizard component unmounts (navigation away), state is lost | Save wizard draft to `sessionStorage` on each step change; restore on mount |
| Inline "create new app" accepts any string including spaces and special characters | Build fails because `--app "My App Name"` is not a valid Splunk app name | Validate app name format immediately on input: lowercase, alphanumeric + underscores only, no spaces |
| Step indicator does not show which step is "interview" vs. "configure" | Users don't know if they're configuring the wizard or talking to an AI | Label each step explicitly in the indicator (not just "Step 2 of 5") |

---

## "Looks Done But Isn't" Checklist

- [ ] **Wizard Back navigation:** Returning to an earlier step shows the previously entered values — verify by filling step 3, clicking Back twice, then going Forward to step 3 again.
- [ ] **Inline App Create:** A new app name created in the wizard actually exists as a scaffolded Splunk app (with `app.conf`) before the build agent runs — verify by deploying to a freshly named app.
- [ ] **Interview → Build transition:** Closing the interview SSE session and opening the build SSE session results in exactly one active `EventSource` in the browser — verify via Network tab.
- [ ] **Theme thumbnails:** Typing in the description textarea causes zero `MiniDashPreview` re-renders — verify via React DevTools Profiler with theme picker visible.
- [ ] **Interview batching:** The interview agent sends all clarifying questions in a single `AskUserQuestion` call — verify by inspecting the SSE event stream (one `question` event, multiple items in `questions` array).
- [ ] **App name validation:** Entering "My Dashboard App" (spaces) in the inline-create field shows a validation error immediately — verify before the user can advance to the next step.
- [ ] **Conditional step count:** Clicking "Skip interview" updates the step indicator total immediately — verify that the indicator shows "Step 3 of 4" not "Step 3 of 5" after skipping.

---

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Wizard state in local `useState` — Back loses data | HIGH (component refactor) | Extract all step state into a `WizardDraft` object; lift to wizard root; pass as controlled props to all step components |
| `Select` instead of `Combobox` for app-with-create | HIGH (full component replacement) | Replace `Select` + embedded input with shadcn/ui `Combobox` pattern; reuse existing `Command` component already in the shadcn suite |
| Interview + build sharing one session | MEDIUM (new session lifecycle + gateway endpoint) | Add `dash:studio:interview` as a distinct command; update wizard to call `/ui/run` twice sequentially |
| Un-memoized `MiniDashPreview` causing lag | LOW (one-line fix) | Add `export const MiniDashPreview = React.memo(function MiniDashPreview(...) { ... })` |
| App creation without scaffold | MEDIUM (new gateway call before build) | Insert scaffold step between "Confirm app name" and "Start build"; call existing `sys:apps:setup` command |

---

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Wizard state loss on Back navigation | Phase 1 (Wizard scaffold) | Navigate forward and backward through all steps; all fields retain values |
| AI interview starts on empty prompt | Phase 2 (Interview step) | "Start Interview" button disabled with fewer than 20 characters in description |
| Interview + build session confusion | Phase 2 (Interview step) | Only one `EventSource` active at any time; pipeline DAG does not update during interview |
| Select + inline-create keyboard conflict | Phase 1 (App selector step) | Typing in Combobox input does not close the dropdown; ArrowDown navigates list not text cursor |
| Theme thumbnail re-render lag | Phase 1 (Theme picker step) | React Profiler shows 0 `MiniDashPreview` re-renders on description keystroke |
| SSE session stale reference after interview→build | Phase 3 (Interview→Build transition) | Network tab shows old EventSource closed before new one opens |
| Conditional step indicator miscounting | Phase 1 (Wizard scaffold) | Step count updates correctly when interview is skipped |
| New app not scaffolded before build | Phase 1 (App selector step) | Deploy to new app name succeeds; app visible in Splunk UI |

---

## Sources

- React 19 docs — controlled components, `useMemo`, `React.memo` patterns
- Radix UI docs — `Select` primitive limitations re: nested interactive elements
- shadcn/ui `Combobox` examples — `Command` + `Popover` for search-and-create patterns
- Existing codebase: `QuestionForm.tsx` (multi-question batch pattern), `useSSEStream.ts` (EventSource lifecycle), `workflowStore.ts` (sticky selection pattern FRM-22), `router.py` (session validation, WorkflowStatus enum)
- Existing codebase: `CLAUDE.md` — "Never use custom token handlers in defaults" / `|s$` in where clause — analogous lesson: never mix Radix primitives with embedded interactive children
- `.planning/PROJECT.md` — Known tech debt: TH-08 (dynamic form field generation deferred), FRM-22 (sticky selections pattern established)

---
*Pitfalls research for: v1.4 Dashboard Create Wizard — AI interview, multi-step form, inline app create, theme thumbnail grid*
*Researched: 2026-04-13*
