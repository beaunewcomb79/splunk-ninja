---
phase: quick-260423-nsu
plan: 01
subsystem: agent-gateway-ui
tags: [bug-fix, soft-delete, kv-store, filesystem-cleanup, splunk-views]
requirements_completed:
  - BUG-DELETE-01
  - BUG-DELETE-02
  - BUG-DELETE-03
key_files_modified:
  - agent-gateway/src/ui/router.py
key_files_created: []
commits:
  - hash: 17facee
    type: fix
    task: "Task 1: delete_build multi-location cleanup + correct Splunk app"
  - hash: 255335c
    type: fix
    task: "Task 2: get_builds skips soft-deleted stems in fs scanner"
metrics:
  duration_min: ~5
  tasks_executed: 2
  code_tasks: 2
  checkpoint_tasks: 1
  files_modified: 1
  lines_added: 68
  lines_removed: 4
  completed_date: 2026-04-23
---

# Quick Task 260423-nsu: Fix Soft-Delete — Remove Orphan Files on Delete Summary

Two-part fix to `agent-gateway/src/ui/router.py` that restores the promise of the delete button: clicking Delete removes a build and it stays gone, even when the KV `file_path` has drifted from where the files actually live on disk.

## Diagnosis: Two Independent Defects

**Bug 1 — stale file_path unlinks are silent no-ops (BUG-DELETE-01).**
`delete_build` resolved exactly one path: `project_root / existing["file_path"]`. When the KV record's `file_path` disagreed with the on-disk location (e.g., the user migrated the project or manually moved files), the unlink target didn't exist, so the filesystem side-effect quietly skipped. Symptom: soft-delete ran, KV got a `deleted_at` marker, but the JSON/XML were still on disk in another project's `dashboards/`.

**Bug 2 — filesystem scanner resurrected soft-deleted stems (BUG-DELETE-02).**
`get_builds` then scanned `projects/*/dashboards/*.json`, saw the leftover files, and promoted each to a `source="filesystem"` row with no `cost_usd` or `hash_id`. The user's reported symptom — "metadata went away but the row stayed" — came from this resurrection path.

**Bug 3 — hardcoded Splunk_Ninja view DELETE (BUG-DELETE-03, bonus nit).**
The `views_base` URL was built unconditionally against `servicesNS/nobody/Splunk_Ninja/data/ui/views`, so a build deployed to any other Splunk app (e.g. `Test`, `Ninja_Lab`) would soft-delete its KV record, delete its files, but leave the view registered in the wrong app.

## Task 1: `delete_build` — Multi-Location Cleanup + Correct Splunk App

Commit: `17facee`

**Change A — Dynamic Splunk app for view DELETE:**
Moved `views_base` construction from module-level hardcoding to after the KV record is loaded (`existing` populated, `already_deleted` early-return past). The Splunk app now comes from `existing.get("splunk_app_target") or "Splunk_Ninja"` — the fallback preserves behavior for legacy records that predate that field. Both the `DELETE <view>` call and the `POST _reload` use the same `views_base`, so they always target the same app.

**Change B — Glob-based supplemental file cleanup:**
Added a new "Step 3b" block after the existing stored-path unlink. It globs `projects/*/dashboards/<view_name>.json` and `<view_name>.xml` (bounded to two levels — never `rglob`), and for each hit: canonicalizes with `.resolve()`, verifies `.is_relative_to(projects_root_for_glob)` to block path-traversal (mirroring `scripts/cleanup-build-orphans.py:delete_orphan_files:251-254`), checks the suffix is `.json` or `.xml`, confirms `.exists()`, then `.unlink()`. Each glob-swept file gets an INFO log line with `hash_id` so stale-file_path corrections are auditable.

The original stored-path unlink stays in place as the happy path. When `file_path` is accurate, the stored unlink succeeds and the glob finds nothing (idempotent). When `file_path` is stale, the stored unlink no-ops and the glob catches the real files. `removed["json"]`/`removed["xml"]` stays True whichever path sets it.

## Task 2: `get_builds` — Skip Soft-Deleted Stems in Filesystem Scanner

Commit: `255335c`

Built a `soft_deleted_view_names: set[str]` from the FULL KV records payload (populated inside the fetch loop BEFORE the `include_deleted` filter, so the set reflects the full KV state even when soft-deleted rows are hidden from the response). Stem derivation mirrors Step A's `pathlib.Path(fp).stem` and falls back to `hash_id` when `file_path` is empty.

In the filesystem scanner, added an early skip `if stem in soft_deleted_view_names: continue` placed BEFORE the existing `seen_view_names` dedup. That ordering matters: a soft-deleted stem should never get admitted to `seen_view_names` or to the response rows.

**Orphan-rescue preservation:** the skip only fires when a KV record EXISTS and has `deleted_at`. Legitimate filesystem orphans — files with no KV record at all — don't match any stem in the set, so they fall through to the existing `source="filesystem"` append and are still rescuable via the UI or via `scripts/cleanup-build-orphans.py`. Truth #4 of the plan's must_haves is preserved verbatim.

## Key Patterns

- **Bounded glob over recursive scan.** `projects_root.glob("*/dashboards/<stem>.{json,xml}")` exits in 2 × (number of project dirs) stat calls. `rglob` would risk traversing unrelated subtrees and open a DoS surface on pathological trees (T-nsu-02 in the threat model — accepted).
- **Path-traversal safety mirrors existing code.** The guard sequence `.resolve()` → `.is_relative_to(projects_root)` → suffix allowlist → `.exists()` is copied verbatim from `scripts/cleanup-build-orphans.py:delete_orphan_files:251-284`, which the Optimizer/cleanup workflow already uses in production.
- **Set built from the full records, used by the filtered pipeline.** `soft_deleted_view_names` cares about the KV ground truth, not about what the current response decides to surface — so it's populated before `include_deleted` filtering. Reused only for the fs-scanner skip.
- **Idempotency over conditional logic.** Step 3b runs unconditionally (gated only on `view_name != ""`) instead of "only if stored-path unlink failed." Simpler code; second pass is cheap when files already gone.

## Deviations from Plan

None. Both tasks executed exactly as written. The `delete_build` response shape (`removed` dict + status fields) is unchanged. No new imports added — `pathlib` and `logging` were already imported at `get_builds` (L751) and `delete_build` (L1134-1135).

## Worktree Recovery Notes

The worktree had stale state from a prior agent (dozens of unrelated files modified/added/deleted relative to HEAD). Before applying edits, `git checkout HEAD -- agent-gateway/src/ui/router.py` was used to restore the target file to its HEAD version (1746 lines, the version the plan was written against). Only `agent-gateway/src/ui/router.py` was staged for each of the two commits — `git status` confirmed no unrelated files slipped in.

An earlier attempt briefly modified the main repo's copy at `/opt/projects/splunk-ninja/agent-gateway/src/ui/router.py` (absolute path, not worktree-relative). That was reverted with `git checkout HEAD -- agent-gateway/src/ui/router.py` in the main repo before the correct edits were applied to the worktree. No unintended changes remain outside the worktree.

## Self-Check

- Task 1 commit `17facee` exists: confirmed via `git log --oneline | grep 17facee`.
- Task 2 commit `255335c` exists: confirmed via `git log --oneline | grep 255335c`.
- `python3 -c "import ast; ast.parse(open('agent-gateway/src/ui/router.py').read())"` prints `OK` — both commits produce a file that parses cleanly.
- `grep -c "splunk_app_target" agent-gateway/src/ui/router.py` shows the new line inside `delete_build`.
- `grep -c "soft_deleted_view_names" agent-gateway/src/ui/router.py` shows declaration, population, and scanner-skip (3 occurrences).

## Self-Check: PASSED

## Gateway Restart Required

**User must restart the gateway to pick up this change.** Per CLAUDE.md, code changes under `agent-gateway/src/` require a gateway restart:

```
docker-compose -f agent-gateway/docker-compose.yml restart
```

(Or the equivalent `wait_for` systemd/host-native command for non-Docker deployments.) The executor does NOT restart the gateway.

## Regression Checklist (Task 3 — Human UAT)

See the `how-to-verify` block in `260423-nsu-PLAN.md` for the full three-flow regression:

1. **Happy-path:** Build → Delete → row gone, files gone, hard-reload doesn't resurrect. `include_deleted=true` still shows the KV record.
2. **Stale-file_path reproducer:** Build in project A → `mv` files to project B (KV's file_path now stale) → Delete → glob sweep catches the files under B; row doesn't come back.
3. **Orphan-rescue preservation:** Drop a JSON with no KV record into `projects/<proj>/dashboards/` → row still appears with `source=filesystem`; `scripts/cleanup-build-orphans.py` still detects it.

## Threat Flags

None. The changes operate entirely within the pre-existing trust boundaries (gateway `_verify_ui_token` auth, Splunk REST with service credentials, filesystem unlinks bounded to `projects/`). No new network endpoints, no new auth paths, no new external inputs. The threat register in the plan (T-nsu-01 through T-nsu-05) was reviewed during implementation — every mitigation listed is in the committed code.
