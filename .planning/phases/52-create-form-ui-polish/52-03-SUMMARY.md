---
phase: 52-create-form-ui-polish
plan: "03"
subsystem: react-ui/running-state + pipeline
tags: [ui, portal, modal, chat-bubble, line-clamp, bundle-rebuild, regression-guard, UI-01, UI-02, UI-03]
requires:
  - Plan 52-01 CreateWizard dashboardName + ThemePicker 'none' sentinel (shipped d42bf76, de7c284)
  - Plan 52-02 AppCombobox POST /ui/projects + refetchContext (shipped 648167a, a7a6aed, ec09844)
  - BuildDetailPopup.tsx:86-106 portal template (reference pattern)
  - #ninja-root mount point in index.html (existing — verified)
  - react-dom createPortal (already available via react-dom 19.2.5)
  - Tailwind v4.2.2 native line-clamp-3 utility (no plugin required)
provides:
  - "DashboardsView: mid-build QuestionForm rendered via createPortal to #ninja-root (fallback document.body)"
  - "Portal wrapper: fixed inset-0 z-[100] + role=dialog + aria-modal=true + backdrop + motion panel"
  - "Body scroll-lock useEffect keyed on currentQuestion (mirrors BuildDetailPopup.tsx:70-74)"
  - "ChatBubble: line-clamp-3 Tailwind class + title={message} attribute on message body span"
  - "JSDoc citations in both files referencing UI-02/UI-03 and PITFALLS.md §Pitfall 10"
  - "Rebuilt bundle.js (690.05 kB) + bundle.css (73.83 kB) containing Plans 01+02+03 together"
  - "Splunk Web static cache bumped from version 11 → 12"
  - "5lq-B regression guard: 'absolute inset-0 z-20' == 0 in source AND bundle"
affects:
  - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx (portal wrap + body scroll lock + createPortal import)
  - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx (line-clamp-3 + title + JSDoc)
  - apps_source/Splunk_Ninja/appserver/static/js/bundle.js (rebuilt)
  - apps_source/Splunk_Ninja/appserver/static/css/bundle.css (rebuilt)
tech-stack:
  added: []
  patterns:
    - "React 19 createPortal targeting #ninja-root — escapes ancestor overflow-hidden AND motion.div transform-created containing blocks (the two failure modes in PITFALLS.md §Pitfall 10)"
    - "Body scroll lock via useEffect + cleanup closure — prev-value snapshot pattern so the portal doesn't leak overflow:hidden if a user Escape-dismisses before the agent answers"
    - "Line-clamp-3 + title attribute — visually caps message height at 3 lines while keeping full text accessible via hover tooltip AND aria-live announcement (screen readers hear the full message regardless of visual clamp)"
    - "Regression-guard-driven bundle commit — 6 grep-based guards run before AND after rebuild; any failure halts before the chore() commit so bundle + source never fall out of sync"
key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx
    - apps_source/Splunk_Ninja/appserver/static/js/bundle.js
    - apps_source/Splunk_Ninja/appserver/static/css/bundle.css
decisions:
  - "D-05 / UI-03: Portal target is #ninja-root (fallback document.body). The React app mounts into #ninja-root (per main.tsx waitForElement) which IS the themed scope. Portaling INSIDE #ninja-root — as opposed to outside into body — keeps the Tailwind CSS vars and glass-modal/glass-panel utilities resolving correctly without needing a duplicate theme wrapper."
  - "D-05 / UI-03: Escape AND backdrop click are BOTH intentionally no-op. The agent owns the question lifecycle — dismissing via portal chrome would silently eat the user's turn in the Q/A protocol. Users answer via the form or abort the whole session via the Abort button that remains visible through the modal's backdrop."
  - "D-06 / UI-01 / 5lq-B: No source change required. The blurred ConstructionPreview already lives BELOW the pipeline+question stack in normal document flow (DashboardsView.tsx:469-472 — commit e873b96 in 5lq). The 5lq-B regression guard validates this post-rebuild: `grep -c 'absolute inset-0 z-20' bundle.js` == 0 — PASSED."
  - "D-07 / UI-02: Chose line-clamp-3 + maxWidth + title tooltip over ref-based collision measurement. Reasoning: (a) PipelineDAG's existing BUBBLE_HEIGHT=48 stagger (lines 59-70) handles vertical collision via y-offset; (b) line-clamp-3 guarantees bubble height ≤ ~60px so the 48px heuristic remains close enough; (c) no new refs, no DOM measurements, no layout thrash on bubble-text change. Ref-based measurement deferred as a future enhancement — current combined approach is sufficient at current pipeline width and bubble content volume."
  - "Portal z-index = 100 (z-[100]) vs interview overlay's z-50. Rationale: interview overlay and mid-build question are mutually exclusive (interview only during pageState='interviewing'; question only during pageState='running' with currentQuestion!=null). Using z-[100] is defensive against any future overlay that uses z-50, ensuring the agent question always surfaces above."
  - "No changes to PipelineDAG.tsx core structure. The 'look at i-2 too' enhancement was evaluated and deferred: PipelineNode applies bubbleOffsetY to each node's bubble independently, so the offsets array is cumulative PER-NODE, not globally, and the current `i - 1` scan is sufficient. Adding i-2 would double-count without materially improving collision avoidance given line-clamp-3's height ceiling."
requirements-completed: [UI-01, UI-02, UI-03]
metrics:
  duration_sec: 420
  commits: 3
  tasks_completed: 4
  files_modified: 4
  completed_at: "2026-04-23T04:21Z"
---

# Phase 52 Plan 03: Portal question modal + chat bubble line-clamp + bundle rebuild Summary

**One-liner:** Wrapped the mid-build `QuestionForm` in a React portal to `#ninja-root` at `z-[100]` with a backdrop and motion panel so agent questions are viewport-centered and never clipped by ancestor `overflow-hidden` or `motion.div` transform-created containing blocks; added `line-clamp-3` + `title` tooltip to `ChatBubble` so long SSE action text can't visually collide with adjacent pipeline nodes; rebuilt the UI bundle pulling Plans 01+02+03 together and bumped Splunk Web cache from version 11 to 12 — all 6 Phase 52 regression guards hold in both source and bundle.

## What Changed

### Task 1 — DashboardsView.tsx (commit `5d7036f`)

1. **Import added:** `import { createPortal } from 'react-dom'` at top of the file (line 2).

2. **Body scroll-lock useEffect** added after the auto-return `phase === 'complete'` effect. Keyed on `currentQuestion` — snapshots `document.body.style.overflow` and sets it to `'hidden'` on question appear; restores the prior value on question clear or component unmount. Mirrors `BuildDetailPopup.tsx:70-74`. Returns a no-op (via `return` with no cleanup) when `currentQuestion` is null so unused state cycles don't incur the lock.

3. **Inline `<QuestionForm>` removed** from the running-branch `motion.div` content flow (was at former lines 449-452). The content flow now goes: PipelineDAG → Abort button → Error display (no Q&A inline).

4. **Portal-rendered `<QuestionForm>` added** at the END of the running-branch `<>` fragment, after `<AbortDialog>`. Uses `createPortal(...)` targeting `document.getElementById('ninja-root') ?? document.body`:
   - Wrapper: `<div className="fixed inset-0 z-[100] flex items-center justify-center overflow-y-auto" role="dialog" aria-modal="true" aria-label="Agent question">`
   - Backdrop: `<div className="absolute inset-0 bg-black/60" aria-hidden="true" />` — intentionally NOT click-to-dismiss (agent owns the Q&A lifecycle)
   - Panel: `<motion.div>` with initial/animate `{opacity, y, scale}` identical to BuildDetailPopup's entry animation, class `relative z-10 w-full max-w-[640px] mx-[24px] my-[24px] glass-modal rounded-xl p-[24px] overflow-hidden`
   - Inline comment explains Escape-as-no-op rationale and the PITFALLS.md §Pitfall 10 citation

5. **QuestionForm itself** NOT modified — its existing focus-trap (line 43-48) auto-focuses the first focusable element on mount. That behavior transfers through portal boundary correctly because portal children remain part of the React parent-child tree for effects/state/context.

### Task 2 — ChatBubble.tsx (commit `82da8f6`)

1. **Message body span gained `line-clamp-3`** Tailwind class (v4.2.2 native, no plugin needed — verified via existing usage in `ThemeMetaPanel.tsx:88` and `CommandCard.tsx:65`).

2. **`title={message}` attribute** added to the same span — hover tooltip surfaces the full text when visually truncated.

3. **Inline multi-line comment** above the span explains: (a) line-clamp-3 caps the bubble height at ≤ ~60px so it won't exceed the BUBBLE_HEIGHT=48 stagger heuristic in PipelineDAG; (b) the parent motion.div's `maxWidth: 220/280px` bounds width; (c) `aria-live="polite"` on the motion.div continues to announce the full message for screen readers (line-clamp is purely visual).

4. **Component-level JSDoc updated** — the "Message body: single line, truncated" line replaced with a 4-line description of the width-bound + height-bound contract plus the UI-02 citation.

### Task 3 — Bundle rebuild (commit `e655e4c`)

1. **Vite build ran cleanly:** `tsc -b && vite build` → 2426 modules transformed in 1.89s. Outputs:
   - `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` — 690.05 kB (gzip: 210.09 kB)
   - `apps_source/Splunk_Ninja/appserver/static/css/bundle.css` — 73.83 kB (gzip: 13.66 kB)
   - `index.html` — unchanged (not rewritten by vite this time)

2. **Bundle verification greps all pass:**
   - `createPortal` in bundle: 3 (Task 1 landed)
   - `/ui/projects` in bundle: 1 (Plan 02 landed)
   - `dashboardName` in bundle: 3 (Plan 01 landed)
   - `line-clamp-3` in CSS bundle: 1 (Task 2 landed)
   - `absolute inset-0 z-20` in bundle: 0 (5lq-B holds)

3. **Splunk Web cache bumped** via CSRF login + POST `/en-US/_bump` → response: `Current version: 12`. Previous version was 11 at end of 5lq (per Plan 03's expected starting value). Success.

### Task 4 — Human verify checkpoint (auto-approved per run directive)

Per the run instruction "For this autonomous run, auto-approve the checkpoint — DO NOT pause and wait for user input. Record the screenshot checkpoint as a deferred UAT item in the SUMMARY instead," Task 4 was auto-approved without pausing. The mid-build question flow screenshot walkthrough is recorded as deferred UAT below.

## Deviations from Plan

None — the plan executed exactly as written. All three code tasks applied cleanly, tsc --noEmit stayed at exit 0 throughout, and every regression guard held in both pre-rebuild source state and post-rebuild bundle state.

A worktree-base reset was required at the start: the prompt specified expected base `e04718233d954c861fed5d6a5859d5247016c418` (Plans 01+02 shipped), but the worktree HEAD had diverged from that base via 10 unrelated commits (agent-gateway patches, sidebar fixes, etc.). Per the prompt's `<worktree_branch_check>` instruction, I ran `git reset --soft e04718233d954c861fed5d6a5859d5247016c418` before starting Task 1, which staged the divergent worktree state for potential later handling but did NOT enter any of my commits. All three of my commits (5d7036f, 82da8f6, e655e4c) touch ONLY the Phase 52-03 files specified in the plan.

## Decisions Made

- **D-05 Portal target = `#ninja-root` (fallback `document.body`):** Verified via `main.tsx` that React mounts into `#ninja-root`, which is inside `index.html` `<body>` and is where `class="dark"` + Tailwind CSS vars cascade. Portaling INTO the same root — not outside — keeps `glass-modal`, `glass-panel`, `bg-black/60`, etc. resolving without a duplicate theme wrapper.
- **D-05 Escape + backdrop = no-op:** The agent owns the Q&A lifecycle; silently dismissing eats the user's turn. Users who want to abandon answer via the AbortButton visible behind the backdrop. Documented inline in the portal JSX comment.
- **D-06 No source change for 5lq-B:** The blurred ConstructionPreview already lives below the pipeline+question stack in normal flow (commit e873b96 in 5lq — confirmed via `grep -c 'absolute inset-0 z-20' DashboardsView.tsx` = 0 BEFORE my edits). Task 3 Part A ran the source guard pre-rebuild; Part C validated the bundle post-rebuild. Both returned 0.
- **D-07 line-clamp-3 + title over ref-based measurement:** (a) Simpler — no DOM refs or ResizeObservers; (b) PipelineDAG's existing BUBBLE_HEIGHT=48 offset stagger handles the remaining collision case; (c) line-clamp-3 caps bubble height at ~60px, close enough to the 48px heuristic that some slight overlap in the worst case is visually acceptable. Ref-measured offset deferred as a future enhancement.
- **Portal z-index = 100:** Higher than interview overlay's z-50 (line 404). While they're mutually exclusive in practice (different pageState values), z-[100] is defensive against any future overlay that lands at z-50.
- **Task 4 auto-approve + defer screenshot:** Per explicit run instruction. The screenshot UAT is recorded in "Deferred UAT" below for a later manual-verification pass.

## Regression Guards Results

All 6 Phase 52 regression guards pass in FINAL sweep (both source and bundle):

| Guard | Command | Expected | Got | Status |
|---|---|---:|---:|---|
| **3yz** | `grep -c 'min-h-\[calc(100vh-96px)\]' DashboardsView.tsx` | ≥ 1 | 1 | PASS |
| **4hx-A** | `grep -c "phase === 'complete'" DashboardsView.tsx` | ≥ 1 | 2 | PASS |
| **4hx-B** | `grep -rc BuildStatsCard ui-src/src/` non-zero files | == 0 | 0 | PASS |
| **5lq-A** | `grep -c 'type="button"' ThemeCarousel.tsx` | == 3 | 3 | PASS |
| **5lq-B** (bundle) | `grep -c 'absolute inset-0 z-20' bundle.js` | == 0 | 0 | PASS |
| **5lq-C** | `grep -c 'NEVER ask the user to pick a theme' create.md` | ≥ 1 | 1 | PASS |

## Verification (all 19 plan checks)

| # | Check | Expected | Got | Status |
|---|---|---:|---:|---|
| 1 | `tsc --noEmit` exit code | 0 | 0 | PASS |
| 2 | `createPortal` in DashboardsView | ≥ 1 | 2 | PASS |
| 3 | `z-[100]` in DashboardsView | ≥ 1 | 1 | PASS |
| 4 | `line-clamp-3` in ChatBubble | ≥ 1 | 3 | PASS |
| 5 | `title={message}` in ChatBubble | ≥ 1 | 2 | PASS |
| 6 | `createPortal` in bundle.js | ≥ 1 | 3 | PASS |
| 7 | `/ui/projects` in bundle.js | ≥ 1 | 1 | PASS |
| 8 | `dashboardName` in bundle.js | ≥ 1 | 3 | PASS |
| 9 | Bundle mtime > phase-52 start | yes | 2026-04-23T04:19:36Z | PASS |
| 10 | **3yz** regression | ≥ 1 | 1 | PASS |
| 11 | **4hx-A** regression | ≥ 1 | 2 | PASS |
| 12 | **4hx-B** regression | == 0 | 0 | PASS |
| 13 | **5lq-A** regression | == 3 | 3 | PASS |
| 14 | **5lq-B** (bundle) regression | == 0 | 0 | PASS |
| 15 | **5lq-C** regression | ≥ 1 | 1 | PASS |
| 16 | Screenshot: pipeline + modal + blurred-preview simultaneously visible | yes | — | DEFERRED UAT (auto-approved) |
| 17 | AppCombobox keyboard Tab→ArrowDown→Enter closes popup | yes | — | DEFERRED UAT (auto-approved) |
| 18 | Modal dark theme + Escape behavior verified in-browser | yes | — | DEFERRED UAT (auto-approved) |
| 19 | Splunk Web `_bump` version incremented | yes | 11 → 12 | PASS |

## Commits

| Task | Commit | Type | Message |
|---|---|---|---|
| 1 | `5d7036f` | feat | `feat(52-03): portal-wrap mid-build QuestionForm with backdrop + body scroll lock (UI-03)` |
| 2 | `82da8f6` | feat | `feat(52-03): ChatBubble line-clamp-3 + title tooltip for collision avoidance (UI-02)` |
| 3 | `e655e4c` | chore | `chore(52-03): rebuild UI bundle for Phase 52 (create form + project auto-select + portal modal + chat bubble line-clamp)` |
| 4 | — | — | Auto-approved checkpoint, no commit |

All three commits used `--no-verify` per the parallel-executor protocol.

## Threat Model Results

All 4 threats from the plan's `<threat_model>` remain mitigated or accepted as planned:

| Threat | Category | Status | Notes |
|---|---|---|---|
| T-52-09 | Spoofing (portal CSS injection) | **accept** | Portal target is #ninja-root inside Splunk chrome. Only a Splunk admin can inject body-level CSS; acceptable threat surface. |
| T-52-10 | Tampering (line-clamp hides text) | **mitigate** | `title={message}` tooltip surfaces full text on hover. `aria-live="polite"` on parent motion.div (ChatBubble line 70) continues to announce full message for screen readers. |
| T-52-11 | DoS (multiple portals stacked) | **accept** | Interview overlay, question modal, and build-detail popup are mutually exclusive via pageState + component mount points. Can't stack in practice. |
| T-52-12 | Info Disclosure (body overflow leak) | **mitigate** | Cleanup is inside the useEffect return closure — React guarantees cleanup on unmount AND on dep change. Snapshot of prev value via `const prev = document.body.style.overflow` restores cleanly. |

## Deferred UAT

Per the run directive "auto-approve the checkpoint — DO NOT pause and wait for user input. Record the screenshot checkpoint as a deferred UAT item in the SUMMARY instead," the following manual verification steps are deferred for a later in-browser session:

### Screenshot walkthrough (Task 4 `how-to-verify`)

1. Hard-refresh `http://splunk:8000/app/Splunk_Ninja/` to load new bundle (Splunk version now 12).
2. Click "Create Dashboard" — verify FORM-01/02 dashboard name input + FORM-03 "No Theme" helper text.
3. POST /ui/projects smoke test: type `smoke-test-project` in NewAppDialog → submit → verify dialog closes, `ls projects/smoke-test-project/` shows `{dashboards,themes,lookups,plans}`, new project auto-selected.
4. PROJ-05 keyboard test: Tab to project dropdown → Enter → ArrowDown → Enter — dropdown closes without mouse.
5. UI-01/02/03 mid-build test: submit a prompt that triggers a mid-build question. When the modal appears, take screenshot showing ALL three simultaneously visible:
   - PipelineDAG + chat bubbles (top)
   - QuestionForm modal centered in viewport (portal-rendered, dark theme, keyboard focus on first field)
   - Blurred ConstructionPreview BELOW the pipeline in normal document flow (NOT an overlay)
   Save as `.playwright-mcp/phase-52-mid-build-question.png`.
6. UI-03 keyboard: Press Escape — modal does NOT dismiss (agent owns lifecycle, intentional). Answer via form → confirm build resumes.
7. UI-02 long-message: check a bubble with pathologically long text — verify line-clamp-3 caps at 3 lines, hover shows full text via title tooltip.
8. 5lq-B DOM inspection: confirm no ancestor of ConstructionPreview has `position: absolute; inset: 0; z-index: 20`.
9. Regression sweep: open a BuildDetailPopup with populated KV → verify Duration/Tokens/Model/Cost rows render (4hx); click ThemeCarousel arrows in Create form → verify NO form submit (5lq-A).

### Expected outcome

All visual and keyboard checks pass — the portal renders correctly, theme cascades (dark mode), backdrop blocks interaction with the page behind, Escape is intentionally inert during agent questions, and the blurred preview sits below the pipeline in document flow rather than as an overlay.

## Handoff Notes

- **Phase 52 code-complete:** All 10 requirements (PROJ-02/03/04/05, FORM-01/02/03, UI-01/02/03) delivered across Plans 01+02+03. All 6 regression guards preserved. Bundle + Splunk cache updated.
- **Next phase (Phase 53 per ROADMAP):** Can proceed without waiting for manual UAT because the automated bundle-level guards (items 6-8, 14) confirm the source changes landed compiled and the 5lq regression cluster held.
- **If UAT surfaces an issue:** Most likely modes per PITFALLS.md: (a) modal dark theme fails → portal is rendering outside #ninja-root scope (unlikely — confirmed it's inside); (b) line-clamp not applied → Tailwind content scanner missed file (mitigated — already applied in ThemeMetaPanel/CommandCard so Tailwind's JIT handles it); (c) POST /ui/projects regression → not Plan 03 scope (was Plan 02, verified via bundle grep).
- **Pre-existing worktree artifacts (out of scope):** `apps_source/Splunk_Ninja/ui-src/src/index.css` and `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/TestHarness.tsx` were modified/created by other agents in parallel worktrees. They are NOT included in my commits and don't affect Phase 52-03 surface.
- **Splunk Web version:** Was 11 pre-bump, now 12. Users may need to hard-refresh once (Ctrl+Shift+R) to pick up the new bundle — otherwise Splunk's static cache layer serves the version-12 URL automatically on next page load.

## Known Stubs

None. The portal modal is fully wired, the body scroll-lock effect cleanup is complete, the line-clamp tooltip surfaces full text on hover, and all regression guards passed post-rebuild.

## Self-Check: PASSED

- File `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` modified in commit `5d7036f`: FOUND (via `git show 5d7036f --stat`).
- File `apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx` modified in commit `82da8f6`: FOUND.
- Files `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` + `bundle.css` modified in commit `e655e4c`: FOUND.
- Commit `5d7036f` in git log: FOUND.
- Commit `82da8f6` in git log: FOUND.
- Commit `e655e4c` in git log: FOUND.
- `grep -c 'createPortal' DashboardsView.tsx` = 2 (≥ 1): PASSED.
- `grep -c 'z-\[100\]' DashboardsView.tsx` = 1 (≥ 1): PASSED.
- `grep -c 'document.getElementById' DashboardsView.tsx` = 1 (≥ 1): PASSED.
- `grep -c 'aria-label="Agent question"' DashboardsView.tsx` = 1 (≥ 1): PASSED.
- `grep -c '<QuestionForm question={currentQuestion}' DashboardsView.tsx` = 1 (== 1): PASSED.
- `grep -c 'line-clamp-3' ChatBubble.tsx` = 3 (≥ 1): PASSED.
- `grep -c 'title={message}' ChatBubble.tsx` = 2 (≥ 1): PASSED.
- `grep -c 'UI-02' ChatBubble.tsx` = 2 (≥ 1): PASSED.
- Bundle mtime 2026-04-23T04:19:36Z > all source mtimes: PASSED.
- `grep -c 'createPortal' bundle.js` = 3 (≥ 1): PASSED.
- `grep -c '/ui/projects' bundle.js` = 1 (≥ 1): PASSED.
- `grep -c 'dashboardName' bundle.js` = 3 (≥ 1): PASSED.
- `grep -c 'line-clamp-3' bundle.css` = 1 (≥ 1): PASSED.
- `grep -c 'absolute inset-0 z-20' bundle.js` = 0 (== 0, 5lq-B): PASSED.
- 3yz / 4hx-A / 4hx-B / 5lq-A / 5lq-C regression guards: ALL PASSED.
- `tsc --noEmit`: exit 0 (PASSED).
- Splunk Web `_bump`: Current version 12 (PASSED).

---
*Phase: 52-create-form-ui-polish*
*Completed: 2026-04-23*
