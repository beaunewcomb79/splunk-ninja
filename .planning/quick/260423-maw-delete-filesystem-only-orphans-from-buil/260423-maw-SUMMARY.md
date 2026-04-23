---
phase: 260423-maw
plan: 01
subsystem: gateway-ops
tags: [cleanup, cli, build-list, ops-tool]
requires: [gateway /ui/builds endpoint, Splunk REST, projects/<app>/dashboards/]
provides: [scripts/cleanup-build-orphans.py]
affects: [projects/*/dashboards/ JSON+XML files, Splunk_Ninja views registry]
tech-stack:
  added: []
  patterns: [stdlib-only CLI, dry-run default, PROJECT_ROOT auto-detection]
key-files:
  created:
    - scripts/cleanup-build-orphans.py
  modified: []
decisions:
  - "Resolve project root via walk-up search for agent-gateway/src/main.py (matches the gateway's own self-location), with PROJECT_ROOT env override. Script's __file__ location is insufficient when executed from a git worktree."
  - "Splunk view deletion is best-effort: 404 is tolerated, non-404 failures are logged but do not fail the script (Splunk built-in views like dashboard_builder cannot be deleted via REST)."
  - "Call /_reload exactly once per app touched, not per orphan, to avoid 17× wasted round trips."
requirements: [QUICK-MAW-01]
metrics:
  duration: ~20min
  completed: 2026-04-23
---

# Phase 260423-maw Plan 01: Delete Filesystem-Only Orphans from Build List Summary

One-liner: Reusable stdlib-only CLI (`scripts/cleanup-build-orphans.py`) that deletes filesystem-only orphan builds — rows where `source=="filesystem"` AND `cost_usd is None` AND no `hash_id` — from the Build List, with dry-run default, PROJECT_ROOT auto-detection, and idempotent re-runs.

## What Shipped

- **`scripts/cleanup-build-orphans.py`** (~430 lines, stdlib-only): argparse CLI with `--yes` (destructive), `--dry-run` (explicit, already default), and `--verbose` flags.
- **Orphan predicate**: filters `source == "filesystem" AND cost_usd is None AND not hash_id` — KV-backed rows (any with `cost_usd` or `hash_id`) are never touched.
- **Safety guards**:
  - Dry-run is the default; `--yes` required to delete.
  - Path-traversal guard: resolves each `file_path` and asserts `is_relative_to(projects_root)` before any unlink.
  - `.json` suffix enforced on the JSON delete target; XML sibling computed via `with_suffix(".xml")`.
  - Missing files are logged as skipped (not errors) — makes re-runs idempotent.
  - 404 from Splunk view DELETE is tolerated (best-effort); non-404 errors logged but non-fatal.
- **Performance**: single `/data/ui/views/_reload` POST per app after the loop (not per-orphan) — avoids N×HTTP round trips.
- **Config resolution**: PROJECT_ROOT env var, then walk-up from `__file__`, then walk-up from cwd, looking for the `agent-gateway/src/main.py` anchor (matches the gateway's own self-location in `main.py:111`). Exits with code 2 if none match.

## Live Run Counts

| Metric | Before | After |
|--------|-------:|------:|
| Total Build List rows | 19 | 2 |
| `source=kv` rows | 2 | 2 |
| `source=filesystem` rows (orphans) | 17 | 0 |

Cleanup was executed in two passes (because the second pass revealed a previously-hidden orphan from a duplicate `view_name` that was masked by the first pass's delete):

**First run** (`PROJECT_ROOT=/opt/projects/splunk-ninja python3 scripts/cleanup-build-orphans.py --yes`):
```
orphans processed : 17
fully cleaned     : 17
filesystem errors : 0
splunk errors     : 1
splunk residual   : Splunk_Ninja/dashboard_builder
```

**Second run** (after the first pass exposed `Ninja_Lab/internal-event-count--arctic-frost--v1` which had been masked by `Foobar/internal-event-count--arctic-frost--v1`'s duplicate view_name):
```
orphans processed : 1
fully cleaned     : 1
filesystem errors : 0
splunk errors     : 0
```

**Third run** (idempotency check):
```
total       : 2
kv-backed   : 2
fs-orphans  : 0
→ "No orphans to clean up."
```

## Verification Results

- ✅ `GET /ui/builds` returns exactly 2 rows: `sources=['kv', 'kv'], costs=[2.1462, 1.5624]`.
- ✅ No `source=filesystem` rows remain.
- ✅ Both preserved rows have `cost_usd != null`:
  - `basic-dahboard-timechart-events--default--v1--89f4496f` ($2.15, hash `89f4496f`)
  - `internal-event-count--splunk-classic--v1` ($1.56, hash `internal`)
- ✅ Script is executable (`chmod +x` applied), parses as valid Python 3, `--help` lists all three flags.
- ✅ Script uses stdlib only (no `httpx`, `requests`, `click`, etc.).
- ✅ Splunk views reloaded once after all deletes (single `/_reload` POST).
- ✅ Re-run with `--yes` shows "No orphans to clean up." (idempotent).

## Residual Splunk Views (Manual Follow-Up)

One Splunk view could not be deleted via REST:

| App | View | Reason |
|-----|------|--------|
| `Splunk_Ninja` | `dashboard_builder` | Splunk returned `http 400: Entity with name="dashboard_builder" of type=views cannot be deleted` — this is a built-in Dashboard Studio editor view, not user content. Safe to leave in place. |

The script correctly flagged this under its `splunk residual` summary; no action needed. The corresponding filesystem file (`projects/Ninja_Lab/dashboards/dashboard_builder.json`) was deleted successfully.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1/3 – Path resolution bug] Replaced script-relative REPO_ROOT with gateway-anchor detection**
- **Found during:** Task 2 (first destructive run)
- **Issue:** The initial script used `REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent`, which resolves to the git worktree when the script is invoked from inside one. The gateway reads its project root from `agent-gateway/src/main.py:111` (`parent.parent.parent` relative to `main.py`), which is the canonical repo root. Filesystem deletes hit the worktree's partial `projects/` directory instead of the gateway's actual `projects/`, so `/ui/builds` was unchanged after the first run.
- **Fix:** Added `detect_project_root()` that checks PROJECT_ROOT env var first, then walks up from `__file__` and cwd looking for the `agent-gateway/src/main.py` anchor — matches the gateway's own self-location logic. Threaded `project_root` + `projects_root` through `load_config → cleanup → delete_orphan_files` so the path-traversal guard uses the correct boundary.
- **Files modified:** `scripts/cleanup-build-orphans.py`
- **Commit:** `057fedc`

### Discovery: Hidden Duplicates from view_name Collisions

Not a bug, but worth recording: the gateway's `/ui/builds` endpoint deduplicates rows by `view_name`, so when two different projects had files with the same `view_name` (e.g., `Foobar/.../internal-event-count--arctic-frost--v1.json` and `Ninja_Lab/.../internal-event-count--arctic-frost--v1.json`), only one was visible at a time. Deleting the visible one exposed the hidden one on the next fetch. The script handled this correctly by being idempotent: a second `--yes` pass cleaned up the newly-surfaced orphan. Users may need to run the script more than once if the initial state had this kind of hidden duplication.

## Commits

- `022ccee` — `feat(260423-maw-01): add scripts/cleanup-build-orphans.py` (Task 1: initial script)
- `057fedc` — `fix(260423-maw-01): resolve project root by gateway anchor, not script location` (Task 2: path-resolution fix discovered during live run)

## Self-Check: PASSED

- `scripts/cleanup-build-orphans.py`: FOUND
- Commit `022ccee`: FOUND
- Commit `057fedc`: FOUND
- Post-run `GET /ui/builds`: 2 rows, both `source=kv`, both `cost_usd != null` — matches user's expected shape verbatim.
