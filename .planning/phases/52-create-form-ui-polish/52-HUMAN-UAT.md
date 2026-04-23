---
status: partial
phase: 52-create-form-ui-polish
source: [52-VERIFICATION.md]
started: 2026-04-23T00:00:00Z
updated: 2026-04-23T00:00:00Z
---

## Current Test

[awaiting human testing — deferred to end of autonomous run]

## Tests

### 1. Portal modal theme cascade + DOM escape (Pitfall 10)
expected: Open a live build that triggers a mid-build question. QuestionForm modal renders inside a portal at `#ninja-root` fallback `document.body` with dark theme CSS vars resolving (no white-on-white). Modal visually centered, NOT clipped by any ancestor `overflow-hidden` or `motion.div` transform. Backdrop present. Keyboard-operable (Tab, Escape dismiss ignored per agent-owns-lifecycle).
result: [pending]

### 2. Simultaneous pipeline + modal + blurred preview screenshot (Plan 03 Task 4 deferred UAT)
expected: During a mid-build question, take a screenshot showing pipeline DAG (top), QuestionForm modal (centered, overlaid), and blurred animated preview (BELOW pipeline in normal flow, NOT `absolute inset-0`) all simultaneously visible. Save as `.playwright-mcp/phase-52-mid-build-question.png`.
result: [pending]

### 3. AppCombobox keyboard-only close-on-select (ROADMAP SC 4)
expected: Focus Project dropdown (Tab). Arrow-down through options. Press Enter on a non-current option. Popup closes immediately. Typing in the search box does NOT close the popup mid-letter. Pitfall 9 guard held.
result: [pending]

### 4. Escape + backdrop no-op during agent questions
expected: With QuestionForm modal open, press Escape — modal stays open (agent owns lifecycle, user must answer via the form). Click backdrop — modal stays open. Only submitting the form dismisses the modal.
result: [pending]

### 5. POST /ui/projects end-to-end with filesystem verification
expected: From the Create wizard, open Project dropdown → "+ Create new project" → enter `my-test-proj`. Dialog resolves only after HTTP 201. Filesystem check: `ls projects/my-test-proj/{dashboards,themes,lookups,plans}/` — all 4 subdirs exist. After 201, `/ui/context` refetched and `my-test-proj` auto-selected in the dropdown. Adversarial input `../foo` returns 400 without mkdir outside root.
result: [pending]

### 6. Splunk Web cache bump propagation
expected: After `npm run build` + `_bump` (version 11 → 12), reload the Dashboards page in Splunk Web with hard refresh. New bundle.js loaded (network tab shows 200, not 304 cached). New features (name input, cost column, filter toggle, portal modal) all work without stale cache artifacts.
result: [pending]

### 7. "No Theme" end-to-end (FORM-03)
expected: Open Create wizard → Theme picker → select "No Theme" → complete form → submit. Agent receives `--theme none` in CLI args. Build proceeds without re-prompting for a theme. Generated dashboard has the "default" theme applied (no color theme).
result: [pending]

### 8. Dashboard name end-to-end (FORM-01, FORM-02)
expected: Open Create wizard → enter name `cpu-dashboard` → complete form → submit. Agent receives `--name cpu-dashboard` in CLI args. Output filename is `cpu-dashboard--<theme>--v1--<hash8>.xml` (Phase 48 hash included). Builds list label column shows clean `cpu-dashboard` (no hash suffix).
result: [pending]

## Summary

total: 8
passed: 0
issues: 0
pending: 8
skipped: 0
blocked: 0

## Gaps
