---
phase: 52-create-form-ui-polish
verified: 2026-04-23T05:00:00Z
status: human_needed
score: 8/8 must-haves verified (automated); 6 visual/keyboard items require human testing
gaps: []
human_verification:
  - test: "Portal modal theme cascade + DOM escape"
    expected: "Mid-build QuestionForm modal renders in dark Splunk Ninja theme (CSS vars --color-*, glass-modal, bg-black/60 all resolve); modal is NOT clipped by any ancestor overflow-hidden OR by motion.div's transform-created containing block; modal is viewport-centered with backdrop covering the full viewport"
    why_human: "Theme cascade requires running Splunk app in a browser — only visual inspection confirms the portal escapes motion.div transform containment and inherits Splunk Ninja CSS variables correctly. PITFALLS.md §Pitfall 10 is a documented trap; code-reading cannot detect runtime containing-block issues."
  - test: "Simultaneous pipeline + modal + blurred preview visibility screenshot"
    expected: "During a real mid-build question, all three layers visible simultaneously: (a) PipelineDAG with chat bubbles at the top, (b) QuestionForm modal centered in viewport via portal, (c) blurred ConstructionPreview BELOW the pipeline in document flow (not as an absolute inset-0 overlay). Screenshot saved to .playwright-mcp/phase-52-mid-build-question.png (currently absent — deferred UAT per Plan 03 Task 4)."
    why_human: "Requires triggering an agent mid-build question which needs a live Splunk + gateway + agent run. Involves visual layer-order verification that grep cannot perform. Plan 03 explicitly marked this as deferred UAT when auto-approve was set."
  - test: "AppCombobox keyboard-only close-on-select (PROJ-05)"
    expected: "Tab to project dropdown trigger → Enter/Space opens popup → ArrowDown navigates items → Enter commits selection → popup closes IMMEDIATELY without mouse interaction. Re-opening via keyboard works cleanly. Typing never closes the popup mid-letter (this is a Select, not a Combobox — there's no typeahead — but the behavior must still be verified)."
    why_human: "Keyboard accessibility + base-ui Select.Root internal behavior cannot be tested via grep. The Pitfall 9 comment documents the expected behavior, but only live keyboard testing confirms base-ui's accessibility contract holds after the actionsRef + onOpenChange wiring."
  - test: "Escape + backdrop click are no-ops during agent questions (UI-03)"
    expected: "Pressing Escape while the mid-build QuestionForm is open does NOT dismiss the modal (agent owns Q&A lifecycle). Clicking the backdrop behind the modal also does NOT dismiss it. The only way to close is via the form (answer) or the Abort button (visible behind the modal's backdrop)."
    why_human: "Escape/backdrop behavior is documented in the portal JSX comment but requires an actual in-browser test with a real question flow. Users must not accidentally discard their Q&A turn."
  - test: "POST /ui/projects end-to-end with filesystem verification"
    expected: "Open Create form → click project dropdown → New Project → type a kebab-case name like 'smoke-test-52' → submit → dialog shows submitting spinner, then closes → new project auto-selected in dropdown → `ls projects/smoke-test-52/` on the gateway host shows all 4 subdirectories (dashboards, themes, lookups, plans) exist BEFORE the dialog closed. Invalid names (uppercase, spaces, etc.) surface the backend 400 detail.message inline without closing the dialog. Duplicate names return 409 inline."
    why_human: "Verifies the full cross-process chain (browser → gateway → filesystem) including timing (filesystem state created BEFORE UI state). PITFALLS.md §Pitfall 8 (path-traversal defense) is exercised by adversarial inputs. Automated unit tests exist for the backend but the end-to-end user flow through the dialog submitting spinner + error surfacing + auto-select timing requires live verification."
  - test: "Splunk Web cache bump reflected in browser"
    expected: "After the bundle rebuild + `_bump` (version 11 → 12), a hard-refresh of http://splunk:8000/app/Splunk_Ninja/ loads the new bundle.js (DevTools Network tab shows the cache-busted URL or the new mtime). Users may need one hard-refresh (Ctrl+Shift+R) to pick up the new bundle."
    why_human: "Only a live browser check confirms the Splunk static-cache version bump propagated correctly. Plan 03 Task 3 reported version increment but the in-browser cache behavior requires human verification."
---

# Phase 52: Create Form + UI Polish Verification Report

**Phase Goal:** Create form is complete (name input + `--theme none`), project management feels native (auto-refresh + auto-select + close-on-select), and build-time agent questions never get buried behind pipeline layers.

**Verified:** 2026-04-23T05:00:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

All 8 ROADMAP success criteria are verified as implemented at the code/bundle level. Six visual/keyboard behaviors require human testing to confirm the live user experience matches the code contract.

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Create form shows dashboard name input at top, right of project dropdown; name flows through `buildFinalArgs()` → CLI args → agent | VERIFIED | CreateWizard.tsx:86 (`dashboardName: ''` default), 92-103 (`buildFinalArgs()` emits `--name ${trimmedName}` when non-empty), 131-178 (3-col grid with AppCombobox + name input + LayoutPicker), `md:grid-cols-3` at line 132. Bundle contains `dashboardName` 3× and `--name` emission. |
| 2 | Selecting "No Theme" → `--theme none` in CLI args; agent does NOT re-ask for theme mid-run | VERIFIED | ThemePicker.tsx:42 (null OR 'none' handling), 54 (`onChange(theme === NONE_THEME ? 'none' : theme.name)`), CreateWizard.tsx:100 (truthy `--theme` emission — 'none' passes); `.claude/commands/dash/studio/create.md` preserves 'NEVER ask the user to pick a theme' directive (section 2c). |
| 3 | Creating new project calls POST /ui/projects first, resolves dialog only on 200, refetches /ui/context, auto-selects — UI never leads filesystem | VERIFIED | AppCombobox.tsx:215-267 (`handleCreateApp` async: POST → await onProjectCreated(refetchContext) → setDialogOpen(false) + onChange(name, true)). Gateway `create_project` handler in agent-gateway/src/ui/router.py:1184+ creates 4 subdirs atomically. Error handling extracts backend `detail.message` for 400/409. |
| 4 | Selecting existing project closes dropdown IMMEDIATELY via `onOpenChange` (not `onValueChange`); typing never closes popup mid-letter | PARTIAL (code path verified, live test deferred) | AppCombobox.tsx:200-208 (handleValueChange with Pitfall 9 comment), 296-308 (Select.Root with onOpenChange as authoritative close handler), `actionsRef.unmount()` in microtask. base-ui Select (not Combobox) has no typeahead, so typing-closes-mid-letter is structurally impossible — but confirmed live keyboard test deferred to human verification. |
| 5 | Create page refetches project list on every mount — projects from another tab/CLI show up without hard refresh | VERIFIED | DashboardsView.tsx:107-126 (`refetchContext` as useCallback), 155-159 (new useEffect fires `void refetchContext()` on every `pageState === 'form'` transition). 2 occurrences of `pageState === 'form'` gate (existing render + new refetch effect). |
| 6 | Blurred construction preview renders BELOW pipeline + question stack in normal document flow (not `absolute inset-0 z-20`) | VERIFIED | DashboardsView.tsx:478-481 (`<div className="blur-sm brightness-50 pointer-events-none select-none mt-[24px]"><ConstructionPreview /></div>` — normal flow with margin-top). 5lq-B guard: `grep -c 'absolute inset-0 z-20'` = 0 in both source and bundle. |
| 7 | QuestionForm renders via portal, viewport-centered, top-z-index, backdrop, theme-inherited, keyboard-operable | VERIFIED (code) / human-verification needed (visual) | DashboardsView.tsx:502-526 (createPortal to `document.getElementById('ninja-root') ?? document.body`, `fixed inset-0 z-[100]`, `role="dialog"`, `aria-modal="true"`, `aria-label="Agent question"`, backdrop + motion.div panel with glass-modal). Body scroll-lock useEffect at lines 338-345 mirrors BuildDetailPopup pattern. Escape/backdrop intentionally no-op per agent-owns-lifecycle contract. |
| 8 | Chat bubbles collision-avoided via enforced max-width + line-clamp (no text clipped during normal build) | VERIFIED | ChatBubble.tsx:69 (maxWidth 220/280px preserved), 125 (`className="block whitespace-pre-wrap line-clamp-3"`), 131 (`title={message}` hover tooltip surfaces full text), 118 documentation of BUBBLE_HEIGHT=48 stagger in PipelineDAG. Bundle CSS includes `-webkit-line-clamp:3`. PipelineDAG.tsx:59-67 BUBBLE_HEIGHT stagger preserved unchanged. |

**Score:** 8/8 truths verified at code/bundle level; 6 human-verification items pending.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx` | Dashboard name input + buildFinalArgs emits `--name` and `--theme none` | VERIFIED | `dashboardName` state (5 occurrences), `--name` emission (2 occurrences), 3-col grid layout, refetchContext prop plumbing (6 occurrences), Zustand fallback for gatewayUrl/authToken. tsc --noEmit clean. |
| `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/ThemePicker.tsx` | 'No Theme' emits `'none'` string (not null) | VERIFIED | `'none'` appears 5 times; `value === null || value === 'none'` selectedIndex check at line 42; `onChange(theme === NONE_THEME ? 'none' : theme.name)` at line 54. |
| `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx` | POST /ui/projects integration + onProjectCreated + Pitfall 9 comments | VERIFIED | 5 occurrences each of `/ui/projects` and `onProjectCreated`; PROJECT_NAME_REGEX tightened to `^[a-z][a-z0-9-]{0,99}$` matching backend exactly; 2 Pitfall 9 citations; 2 PROJ-05 breadcrumbs; async `handleCreateApp` throws with backend detail.message; NewAppDialog has submitting + backendError state. |
| `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` | refetchContext + portal QuestionForm + regression guards preserved | VERIFIED | `createPortal` imported; `refetchContext` useCallback at lines 107-126; 2 `pageState === 'form'` gates (existing + new refetch effect); portal at lines 502-526 with z-[100], document.getElementById('ninja-root'), aria-modal; body scroll lock useEffect at 338-345; 4hx-A (`phase === 'complete'` auto-return) preserved; 3yz (`min-h-[calc(100vh-96px)]`) preserved. |
| `apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx` | line-clamp-3 + title tooltip | VERIFIED | `line-clamp-3` 3×, `title={message}` 2× (span + JSDoc), UI-02 citation 2×. JSDoc updated with width+height-bound contract. |
| `.claude/commands/dash/studio/create.md` | `NEVER ask the user to pick a theme` directive preserved | VERIFIED | 5lq-C guard: grep = 1. Full directive context preserved at section 2c ("Theme selection is handled by the UI form... NEVER ask the user to pick a theme"). |
| `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` | Rebuilt bundle containing all Phase 52 updates | VERIFIED | Size 690056 bytes, mtime 2026-04-23T04:19:36Z (post-source-changes). Bundle contains: `createPortal` (3×), `dashboardName` (3×), `/ui/projects` (1×), `onProjectCreated` (1×), `refetchContext` (2×). 5lq-B bundle guard: `absolute inset-0 z-20` = 0. |
| `apps_source/Splunk_Ninja/appserver/static/css/bundle.css` | Rebuilt CSS with line-clamp-3 class | VERIFIED | Size 73837 bytes; contains `-webkit-line-clamp:3` (1×); mtime matches bundle.js. |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| CreateWizard.buildFinalArgs() | POST /ui/run `arguments` field | handleRun(command.name, buildFinalArgs()) in DashboardsView | VERIFIED | CreateWizard.tsx:231 passes `buildFinalArgs()` to onInterview/onRun; DashboardsView.tsx:168-193 `handleRun` POSTs to `/ui/run` with `arguments: args`. |
| ThemePicker None selection | CreateWizard wizardData.selectedTheme | onChange('none') callback at ThemePicker.tsx:54 | VERIFIED | CreateWizard.tsx:184 `onChange={(themeName) => setWizardData(prev => ({ ...prev, selectedTheme: themeName }))}`. String 'none' is truthy so flows through line 100 `--theme` check. |
| AppCombobox NewAppDialog submit | POST /ui/projects (gateway) | `fetch(`${gatewayUrl}/ui/projects`, { method: 'POST', ... })` at AppCombobox.tsx:221 | VERIFIED | Bearer auth header, JSON body `{ name }`, 15s AbortSignal.timeout. Gateway handler at agent-gateway/src/ui/router.py:1184 `create_project` validates name against same regex. |
| POST /ui/projects 200 response | setProjectList + setSelectedProject(newName) | refetchContext() → Zustand setProjectList → AppCombobox.onChange(name, true) | VERIFIED | AppCombobox.tsx:258 `await onProjectCreated(name)` awaits refetchContext (CreateWizard.tsx:148), then line 266 `onChange(name, true)` fires — UI never leads server state. CreateWizard.tsx:137-140 onChange callback sets both wizardData.selectedProject AND Zustand setSelectedProject. |
| AppCombobox existing-project selection | Popup close | Select.Root onOpenChange at AppCombobox.tsx:300-307 | VERIFIED (code) | `setSelectOpen(nextOpen)` + `queueMicrotask(() => selectActionsRef.current?.unmount())` on close. Pitfall 9 comments document why base-ui Select's imperative close is safe (no typeahead). |
| DashboardsView running-branch `{currentQuestion && ...}` | ReactDOM.createPortal → document.getElementById('ninja-root') | Portal wrapper with `fixed inset-0 z-[100] bg-black/40 flex items-center justify-center` | VERIFIED | DashboardsView.tsx:502-526 exactly matches expected pattern. Body scroll lock separately wired at 338-345. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|--------------|--------|-------------------|--------|
| CreateWizard.tsx | wizardData.dashboardName | User keystroke on input (line 167 onChange) | Yes — bound to text input | FLOWING |
| CreateWizard.tsx | wizardData.selectedTheme | ThemePicker onChange (line 184) | Yes — emits 'none' or theme name | FLOWING |
| AppCombobox.tsx | apps (dropdown items) | Parent `projectList` prop from Zustand useWorkflowStore; populated by refetchContext from GET /ui/context | Yes — real DB/filesystem query | FLOWING |
| DashboardsView.tsx | projectList (via Zustand) | refetchContext → fetch(/ui/context) → data.projects → setProjectList | Yes — gateway reads filesystem projects directory | FLOWING |
| DashboardsView.tsx | currentQuestion | useWorkflowStore SSE event handler via useWorkflowSSE hook | Yes — live SSE from gateway workflow | FLOWING (inherited; not Phase 52 scope) |
| ChatBubble.tsx | message prop | Parent PipelineNode derives from pipeline step.actionText/subagentText via live SSE | Yes — real agent output | FLOWING (inherited; not Phase 52 scope) |

No HOLLOW / DISCONNECTED / STATIC states detected.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| TypeScript compiles cleanly | `cd apps_source/Splunk_Ninja/ui-src && npx tsc --noEmit` | Exit 0 | PASS |
| Bundle.js exists and is recent | `stat -c %Y apps_source/Splunk_Ninja/appserver/static/js/bundle.js` | 2026-04-23T04:19:36Z (post source changes) | PASS |
| Bundle contains Phase 52 surfaces | `grep -c createPortal bundle.js` = 3; `grep -c dashboardName bundle.js` = 3; `grep -c /ui/projects bundle.js` = 1 | All > 0 | PASS |
| CSS bundle has line-clamp | `grep -c 'webkit-line-clamp:3' bundle.css` = 1 | Present | PASS |
| Gateway POST /ui/projects handler exists | `grep -c 'def create_project' agent-gateway/src/ui/router.py` = 1 | Present | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| PROJ-02 | 52-02 | Creating a new project from the wizard calls the new endpoint before returning | SATISFIED | AppCombobox.tsx:215-267 handleCreateApp async POSTs to /ui/projects, only closes dialog on 200 |
| PROJ-03 | 52-02 | Create page re-fetches the project list from gateway on every load | SATISFIED | DashboardsView.tsx:155-159 new useEffect `void refetchContext()` on every `pageState === 'form'` transition |
| PROJ-04 | 52-02 | After new project is created, it is auto-selected in the dropdown | SATISFIED | AppCombobox.tsx:258-266: `await onProjectCreated(name)` → `setDialogOpen(false)` → `onChange(name, true)` sets wizardData.selectedProject |
| PROJ-05 | 52-02 | Project dropdown closes immediately via onOpenChange | SATISFIED (code) | AppCombobox.tsx:296-308 Select.Root onOpenChange authoritative close path; Pitfall 9 comments document why base-ui Select's imperative close is safe (no typeahead) — keyboard behavior deferred to human verification |
| FORM-01 | 52-01 | Dashboard name input present at top of Create form, right of project dropdown | SATISFIED | CreateWizard.tsx:131-171 App+Name+Layout 3-col grid with Dashboard Name labeled input between AppCombobox and LayoutPicker |
| FORM-02 | 52-01 | Dashboard name included in wizard context and final prompt | SATISFIED | CreateWizard.tsx:86 (dashboardName state), 94-95 (`--name ${trimmedName}` emission via buildFinalArgs); bundle.js contains dashboardName 3× |
| FORM-03 | 52-01 | Selecting "No Theme" adds `--theme none` to CLI args | SATISFIED | ThemePicker.tsx:54 onChange('none'); CreateWizard.tsx:100 truthy theme branch passes 'none' as `--theme none`; create.md 'NEVER ask' directive preserved (5lq-C guard) |
| UI-01 | 52-03 | Animated construction preview renders below agent progress icons (regression guard) | SATISFIED | DashboardsView.tsx:478-481 ConstructionPreview in normal document flow below pipeline; 5lq-B guard (both source and bundle = 0 for 'absolute inset-0 z-20') |
| UI-02 | 52-03 | Chat bubbles use collision detection to stack/offset | SATISFIED | ChatBubble.tsx:125 line-clamp-3 + line 131 title={message} tooltip; PipelineDAG.tsx:59-67 BUBBLE_HEIGHT=48 offset stagger preserved |
| UI-03 | 52-03 | Question modal renders centered at top z-index via portal | SATISFIED (code) | DashboardsView.tsx:502-526 createPortal with z-[100], role=dialog, aria-modal, backdrop, motion panel with glass-modal; body scroll lock at 338-345 — visual theme cascade verification deferred to human |

### Anti-Patterns Found

No blocker anti-patterns. Warnings/info items:

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| AppCombobox.tsx | 200-208 | Imperative `setSelectOpen(false)` in handleValueChange (PITFALLS.md §Pitfall 9 anti-pattern for Combobox) | Info | Explicitly documented as SAFE for base-ui Select (no typeahead). Two inline Pitfall 9 citations prevent future refactor regression. |
| DashboardsView.tsx | 502-526 | Escape and backdrop click are no-ops during agent question | Info | Intentional per design decision D-05 — agent owns Q&A lifecycle. Users close via form answer or Abort button behind backdrop. Documented inline. |
| ChatBubble.tsx | 125 | line-clamp-3 hides overflow text visually | Info | Mitigated by `title={message}` hover tooltip (line 131) + `aria-live="polite"` on parent motion.div (screen readers hear full message regardless of visual clamp). Documented inline. |
| CreateWizard.tsx | 78 | `refetchContext ?? (async () => {})` fallback is a no-op | Info | Defensive guard for non-dash:studio:create form callers. DashboardsView always supplies a real refetchContext for dash:studio:create (line 405). |

### Human Verification Required

See frontmatter `human_verification` section for the 6 required human-testable items:

1. **Portal modal theme cascade + DOM escape** — Dark theme CSS vars must resolve inside portal; modal must NOT clip under ancestor `overflow-hidden` or `motion.div` transform-created containing block. Requires live in-browser inspection.
2. **Simultaneous pipeline + modal + blurred preview visibility screenshot** — `.playwright-mcp/phase-52-mid-build-question.png` is currently absent (deferred UAT per Plan 03 Task 4 auto-approve directive). Requires triggering a real mid-build question and capturing all three layers visible at once.
3. **AppCombobox keyboard-only close-on-select (PROJ-05)** — Tab → ArrowDown → Enter must close the popup without mouse, and re-opening via keyboard must work cleanly. Base-ui Select accessibility contract verified by code reading, but live keyboard testing required per ROADMAP SC 4.
4. **Escape + backdrop click no-ops during agent questions (UI-03)** — Must confirm Escape and backdrop click do NOT dismiss the portal modal (documented behavior).
5. **POST /ui/projects end-to-end with filesystem verification** — Creating a project from the UI must write all 4 subdirectories on the gateway filesystem BEFORE the dialog closes; adversarial names (uppercase, spaces, `../foo`) must surface inline 400 errors. Tests the full browser → gateway → filesystem chain.
6. **Splunk Web cache bump reflected in browser** — Hard-refresh must serve the new bundle.js (version 12). In-browser Network tab inspection required.

### Gaps Summary

**No code-level gaps.** All 8 ROADMAP Success Criteria are verified as implemented at the source + bundle level. All 10 requirement IDs (PROJ-02, PROJ-03, PROJ-04, PROJ-05, FORM-01, FORM-02, FORM-03, UI-01, UI-02, UI-03) have concrete implementation evidence. All 6 regression guards (3yz, 4hx-A, 4hx-B, 5lq-A, 5lq-B, 5lq-C) pass in source and bundle.

The phase is code-complete and bundle-rebuilt. The `human_needed` status reflects that 6 visual + keyboard behaviors require live in-browser verification to confirm the implementation contract matches the user experience:

- **Visual theme cascade through portal** (PITFALLS.md §Pitfall 10 — can only be verified by rendering)
- **Simultaneous-layer-visible screenshot** (Plan 03 Task 4 deferred UAT; auto-approved per autonomous run directive)
- **Keyboard-only interaction patterns** (base-ui contract verified by code, live test pending)
- **Modal dismiss contract** (Escape/backdrop no-op verification)
- **End-to-end filesystem verification** for POST /ui/projects flow
- **Splunk Web cache bump propagation** in browser

All automated guards are green and the phase is ready for human UAT before ROADMAP integration.

---

*Verified: 2026-04-23T05:00:00Z*
*Verifier: Claude (gsd-verifier)*
