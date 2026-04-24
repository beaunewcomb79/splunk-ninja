# GSD Debug Knowledge Base

Resolved debug sessions. Used by `gsd-debugger` to surface known-pattern hypotheses at the start of new investigations.

---

## import-dashboard-http-400 — Import button returns HTTP 400 for mixed-case/underscore project names
- **Date:** 2026-04-23
- **Error patterns:** HTTP 400, import failed, invalid_project, import_dashboard, project validation
- **Root cause:** import_dashboard handler in router.py validated the `project` field with `^[a-z][a-z0-9-]{0,99}$` (kebab-case only). Real project directories containing uppercase letters or underscores (Ninja_Lab, Test, Foobar) all failed this regex, causing HTTP 400 {"error": "invalid_project"} on every import attempt.
- **Fix:** Changed regex to `^[a-zA-Z0-9][a-zA-Z0-9_\-]{0,99}$` — consistent with source_app and view_name patterns in the same handler. Path-traversal defence (is_relative_to check) is unchanged.
- **Files changed:** agent-gateway/src/ui/router.py
---
