---
status: resolved
trigger: "Import failed (HTTP 400) when clicking Import button in Splunk Ninja UI"
created: 2026-04-23T00:00:00Z
updated: 2026-04-23T00:10:00Z
---

## Current Focus

hypothesis: CONFIRMED AND FIXED
test: Python regex unit test — all 11 cases pass (real project names accepted, dangerous inputs rejected)
expecting: Gateway accepts "Ninja_Lab", "Test", "Foobar" without 400
next_action: awaiting_human_verify — user confirms import works in UI

## Symptoms

expected: Clicking "Import" on a selected dashboard imports it successfully (dashboard appears in Build List as an imported build).
actual: UI shows error message "Import failed (HTTP 400)". The HTTP 400 suggests the gateway is rejecting the request — either malformed payload, validation failure, or a parameter mismatch between UI and backend.
errors: "Import failed (HTTP 400)" — surfaced in the UI. No stack trace visible, but HTTP 400 from gateway.
reproduction: Open Splunk Ninja UI → open "Import Dashboard from Splunk App" modal → pick a dashboard → click Import button.
started: 2026-04-23 — brand-new feature from commit 98e8d50 (quick-260423-jzs), with subsequent commits 4ab1cc5, 255335c, 17facee possibly touching adjacent code.

## Eliminated

(none yet)

## Evidence

- timestamp: 2026-04-23T00:01:00Z
  checked: router.py ImportDashboardRequest + validation block (lines 1480-1663)
  found: Pydantic model has `project: str`. Backend validates it with regex `^[a-z][a-z0-9-]{0,99}$` (lowercase only, hyphens allowed, no uppercase, no underscores).
  implication: Real project directories on disk — Ninja_Lab, Test, Foobar — all fail this regex. Any project name with uppercase or underscore causes HTTP 400.

- timestamp: 2026-04-23T00:01:10Z
  checked: /opt/projects/splunk-ninja/projects/ directory listing
  found: ["Foobar", "Ninja_Lab", "Test", "prospera", "test"] — 3 of 5 have uppercase, 1 has underscore
  implication: Majority of real project names are invalid per the current regex. Every user attempting to import into a capitalized project gets HTTP 400.

- timestamp: 2026-04-23T00:01:20Z
  checked: DashboardsView.tsx lines 115-123 + router.py list_context handler
  found: UI fetches project list from GET /ui/context which reads actual projects/ subdirectory names and returns them verbatim. UI passes those same names directly into the import POST body.
  implication: The UI sends exactly what the filesystem has. The backend rejects its own filesystem names.

## Resolution

root_cause: import_dashboard handler in router.py (line 1662) validated the `project` field with `^[a-z][a-z0-9-]{0,99}$` — a kebab-case-only regex copied from create_project. Real project directories (Ninja_Lab, Test, Foobar) contain uppercase letters and underscores, so every import attempt against a capitalised project returned HTTP 400 {"error": "invalid_project"}.
fix: Changed the project validation regex to `^[a-zA-Z0-9][a-zA-Z0-9_\-]{0,99}$` — matches the same permissive pattern already used for source_app and view_name in the same block. Preserves the path-traversal defence (is_relative_to check) that follows it. The old restrictive regex was appropriate for create_project (which enforces kebab-case on new names) but wrong for import_dashboard (which must accept any existing directory name).
verification: Python regex unit test — 11 cases all pass: Ninja_Lab/Test/Foobar/prospera/test accepted; ../etc/empty/spaces/dollar/101-chars rejected. User confirmed Import button works end-to-end in browser.
files_changed: [agent-gateway/src/ui/router.py]
