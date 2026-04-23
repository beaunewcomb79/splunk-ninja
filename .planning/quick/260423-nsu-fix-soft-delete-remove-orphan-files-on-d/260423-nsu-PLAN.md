---
phase: quick-260423-nsu
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - agent-gateway/src/ui/router.py
autonomous: false
requirements:
  - BUG-DELETE-01
  - BUG-DELETE-02
  - BUG-DELETE-03
user_setup: []

must_haves:
  truths:
    - "Clicking Delete on a build removes the row from the list permanently (does not reappear after page reload)."
    - "Deleted build's JSON + XML files are unlinked from disk even when file_path in the KV record is stale (files actually live in a different projects/<proj>/dashboards/ directory)."
    - "Deleted build's Splunk view is removed from the correct Splunk app (the one named in splunk_app_target), not hardcoded Splunk_Ninja."
    - "Files that have NEVER been in KV (legitimate filesystem orphans from failed saves) continue to appear with source=filesystem so users can still rescue/delete them."
    - "Soft-delete semantics preserved: KV record retained with deleted_at marker for cost aggregation."
  artifacts:
    - path: "agent-gateway/src/ui/router.py"
      provides: "Hardened delete_build + soft-delete-aware get_builds filesystem scanner"
      contains: "glob(\"projects/*/dashboards/"
  key_links:
    - from: "delete_build (router.py)"
      to: "filesystem cleanup"
      via: "glob across projects/*/dashboards/<view_name>.{json,xml} with path-traversal guard"
      pattern: "projects_root.glob"
    - from: "delete_build (router.py)"
      to: "Splunk view DELETE"
      via: "splunk_app_target from KV record (not hardcoded)"
      pattern: "splunk_app_target"
    - from: "get_builds filesystem scanner (router.py)"
      to: "soft-deleted KV records"
      via: "skip stem if any KV record matches view_name AND has deleted_at"
      pattern: "soft_deleted_view_names"
---

<objective>
Fix the soft-delete bug where deleted dashboards reappear in the build list.

Root cause: two independent defects in `agent-gateway/src/ui/router.py`:

1. **`delete_build` (~L1105-1284):** unlinks only the single `file_path` stored in the KV record. When the user migrates a project or the file_path drifts from reality (as just observed: KV said `projects/Test/dashboards/…` but files were actually at `projects/Ninja_Lab/dashboards/…`), the unlink is a silent no-op. Files survive on disk.

2. **`get_builds` filesystem scanner (~L872-919):** scans `projects/*/dashboards/*.json` and promotes any file with no matching KV `view_name` to `source="filesystem"`. It does NOT consult `deleted_at`. So the leftover files from bug #1 come back as a filesystem row with no cost/hash_id — the symptom the user reported ("metadata went away but row stayed").

3. **Bonus:** `delete_build` hardcodes `Splunk_Ninja` for the view DELETE endpoint, so views deployed to other apps (e.g. "Test") aren't torn down.

Purpose: Restore the promise of the delete button — clicking delete makes the build gone and stay gone, regardless of data drift between KV and disk.

Output: Modified `agent-gateway/src/ui/router.py`. Gateway restart required (manual, by user) to pick up the change.
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@./CLAUDE.md
@.planning/STATE.md
@agent-gateway/src/ui/router.py
@scripts/cleanup-build-orphans.py

<interfaces>
<!-- Key function shapes the executor needs. Extracted from router.py. -->
<!-- Both functions live in the same file; no imports added. -->

From agent-gateway/src/ui/router.py:

```python
# Line ~723
@ui_router.get("/builds", dependencies=[Depends(_verify_ui_token)])
async def get_builds(request: Request, include_deleted: bool = False) -> list[dict]:
    # ...
    kv_records_raw: list[dict] = []   # populated at L758-793 via KV GET
    # ...
    # Line ~872: filesystem scanner block
    if projects_dir.is_dir():
        for proj_child in sorted(projects_dir.iterdir()):
            dash_dir = proj_child / "dashboards"
            if not dash_dir.is_dir():
                continue
            for json_file in sorted(dash_dir.glob("*.json")):
                stem = json_file.stem
                if stem in seen_view_names:
                    continue
                seen_view_names.add(stem)
                # ... (appends row with source="filesystem")

# Line ~1104
@ui_router.delete("/builds/{hash_id}", dependencies=[Depends(_verify_ui_token)])
async def delete_build(hash_id: str, request: Request) -> dict:
    # Existing shape:
    # - fetches KV record at record_url
    # - reads existing["file_path"], derives view_name
    # - Step 2 (L1197): deletes Splunk view — hardcodes Splunk_Ninja path
    # - Step 3 (L1216): unlinks only the single json_path = project_root / file_path
    # - Step 4: POSTs KV record back with deleted_at marker
    removed = {"splunk_view": False, "json": False, "xml": False, "already_deleted": False}
    # returns {"status": "deleted", "hash_id", "deleted_at", "removed"}
```

From scripts/cleanup-build-orphans.py (path-traversal guard reference, lines ~244-285):

```python
# Guard pattern to mirror in delete_build's new glob loop:
target = (project_root / file_path).resolve()
if not target.is_relative_to(projects_root):
    # outside projects/ — refuse
    return
if target.suffix != ".json":
    return
# then target.unlink() and target.with_suffix(".xml").unlink()
```
</interfaces>
</context>

<tasks>

<task type="auto">
  <name>Task 1: Harden delete_build — multi-location file cleanup + correct Splunk app</name>
  <files>agent-gateway/src/ui/router.py</files>
  <action>
Modify the `delete_build` function (currently ~L1104-1284) with two surgical changes. Do NOT refactor unrelated code. Do NOT change the function signature, the `removed` dict shape returned in the response, the KV read/write logic, or the "already_deleted" early-return path.

**Change A — Correct Splunk app in view DELETE (fixes bonus nit, BUG-DELETE-03):**

The `views_base` URL at ~L1145-1148 currently hardcodes `Splunk_Ninja`:
```python
views_base = (
    f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
    f"/servicesNS/nobody/Splunk_Ninja/data/ui/views"
)
```
Move this assignment to AFTER the KV record is loaded and `existing` is populated (i.e., after the `existing = get_resp.json()...` line at ~L1182, and after the `already_deleted` early-return block). Build `views_base` using `existing.get("splunk_app_target") or "Splunk_Ninja"`. The fallback preserves behavior for legacy records that predate `splunk_app_target`. Example:
```python
splunk_app = existing.get("splunk_app_target") or "Splunk_Ninja"
views_base = (
    f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
    f"/servicesNS/nobody/{splunk_app}/data/ui/views"
)
```
The `_reload` POST that follows the DELETE MUST use the same `views_base` (already does — it concatenates `/_reload` onto the same variable). No other changes needed there.

**Change B — Glob-based file cleanup (fixes BUG-DELETE-01):**

Inside Step 3 (the filesystem removal block, currently starting at ~L1216 with `# ── Step 3: remove filesystem files (best-effort) ──`), AFTER the existing stored-path unlink logic (keep it — still valid when file_path is accurate), ADD a supplemental glob pass:

```python
# ── Step 3b: glob-sweep for files under any project dir (handles stale file_path) ──
# Guards against data drift where KV's file_path disagrees with actual files on disk
# (e.g. user migrated project, manual file move). Caps at projects/*/dashboards/
# to preserve the path-traversal safety the earlier block establishes.
if view_name:
    projects_root_for_glob = (project_root / "projects").resolve()
    if projects_root_for_glob.is_dir():
        # Match both .json and .xml with the exact view_name stem across every project dir.
        glob_patterns = [
            f"*/dashboards/{view_name}.json",
            f"*/dashboards/{view_name}.xml",
        ]
        for pattern in glob_patterns:
            for extra in projects_root_for_glob.glob(pattern):
                try:
                    extra_resolved = extra.resolve()
                except Exception:
                    continue
                # Path-traversal guard (mirrors scripts/cleanup-build-orphans.py:delete_orphan_files)
                if not extra_resolved.is_relative_to(projects_root_for_glob):
                    continue
                if extra_resolved.suffix not in (".json", ".xml"):
                    continue
                if not extra_resolved.exists():
                    continue
                try:
                    extra_resolved.unlink()
                    if extra_resolved.suffix == ".json":
                        removed["json"] = True
                    else:
                        removed["xml"] = True
                    logger.info(
                        "delete_build: glob-swept %s (stale file_path cleanup for hash_id=%s)",
                        extra_resolved, hash_id,
                    )
                except Exception as exc:
                    logger.warning(
                        "delete_build: glob unlink failed for %s: %s",
                        extra_resolved, exc,
                    )
```

Place this block inside the existing `try:` that wraps Step 3 (so the outer `except` at L1278-1284 still catches unexpected errors). If the existing Step 3 already unlinked the primary file_path, the glob will find no extra matches — that's fine, idempotent. If file_path was stale, the glob catches the real files. `removed["json"]` / `removed["xml"]` stay True whether set by the primary unlink OR the glob sweep — callers just see "a file was removed."

**Why glob instead of a recursive scan:** `projects_root.glob("*/dashboards/{view_name}.{json,xml}")` is bounded to exactly two levels and exits almost instantly even on large project trees. Recursive `rglob` would risk traversing unrelated subtrees.

**Why keep the original stored-path unlink:** in the happy path (fresh KV record, files at expected location), it succeeds and the glob loop finds nothing. In the stale path, the stored unlink no-ops and the glob does the work. Removing the primary unlink would change behavior for the common case.

Reference D-01 from this plan's must_haves (truth #2, #3): every project dir is checked, Splunk app is correct.
  </action>
  <verify>
    <automated>python3 -c "import ast; ast.parse(open('agent-gateway/src/ui/router.py').read())"</automated>
  </verify>
  <done>
`agent-gateway/src/ui/router.py` parses cleanly. `delete_build` builds `views_base` from `existing.get("splunk_app_target") or "Splunk_Ninja"`. Step 3 contains a glob pass over `projects/*/dashboards/{view_name}.{json,xml}` with `is_relative_to(projects_root)` and suffix guards, logging each sweep at INFO. Original stored-path unlink logic retained. Response shape (`removed` dict keys) unchanged.
  </done>
</task>

<task type="auto">
  <name>Task 2: get_builds filesystem scanner — skip soft-deleted view names</name>
  <files>agent-gateway/src/ui/router.py</files>
  <action>
Modify the `get_builds` function (currently ~L722-919) to prevent soft-deleted builds whose files still linger on disk from being resurrected as `source="filesystem"` rows. Preserve the legitimate orphan-rescue behavior for files that have NEVER been in KV (e.g. save_build POST failed after the file was written).

**The change — build a soft-deleted view_name set, skip matching filesystem stems:**

1. BEFORE the filesystem scanner block (~L872, starting with `# ── Step B: Filesystem as secondary`), but AFTER `kv_records_raw` is populated and AFTER the `include_deleted` filter at L779 has been applied (note: that filter runs inside the fetch loop and skips deleted records from entering `kv_records_raw` when `include_deleted=False`), we need the deleted set regardless of `include_deleted`. Therefore the soft-deleted set must be built from ALL KV records, not just `kv_records_raw`.

   **Refactor step:** Split the existing loop at L772-791 so soft-deleted records are remembered even when they're filtered out. Change:
   ```python
   # (existing)
   for r in records:
       if not include_deleted and r.get("deleted_at"):
           continue
       # backfill + append to kv_records_raw
   ```
   to:
   ```python
   # new
   soft_deleted_view_names: set[str] = set()
   for r in records:
       # Remember soft-deleted view_names for filesystem-scanner skip, even when
       # include_deleted=False hides them from the response below.
       if r.get("deleted_at"):
           fp = r.get("file_path", "") or ""
           stem = pathlib.Path(fp).stem if fp else (r.get("hash_id", "") or "")
           if stem:
               soft_deleted_view_names.add(stem)
       if not include_deleted and r.get("deleted_at"):
           continue
       # (existing backfill block stays as-is)
       if not r.get("created_at"):
           r["created_at"] = r.get("timestamp", "")
       if not r.get("updated_at"):
           r["updated_at"] = r.get("timestamp", "")
       kv_records_raw.append(r)
   ```

2. In the filesystem scanner block (~L881), BEFORE the existing `if stem in seen_view_names: continue` check, add a skip for soft-deleted stems:
   ```python
   for json_file in sorted(dash_dir.glob("*.json")):
       stem = json_file.stem
       if stem in soft_deleted_view_names:
           # Soft-deleted KV record exists — leftover files should stay hidden.
           # This file will be reaped on next delete_build of the same hash_id
           # (the Task 1 glob sweep) or by scripts/cleanup-build-orphans.py.
           continue
       if stem in seen_view_names:
           continue
       # (existing append logic unchanged)
   ```

**Why this shape:**
- The set is built from the full `records` payload so `include_deleted=False` (the default) still has the context it needs.
- Skipping by `stem` (the file basename without `.json`) matches how the rest of `get_builds` derives `view_name` — consistent with L817's `pathlib.Path(fp).stem`.
- Legitimate orphans (files with no KV record at all) are unaffected — their `stem` is not in `soft_deleted_view_names`, so they fall through to the filesystem row append as before.
- `include_deleted=True` callers (stats endpoints) still see soft-deleted KV rows explicitly; they don't need filesystem resurrection.

**DO NOT:**
- Touch the KV-primary loop at L809-870 (Step A).
- Change the response shape or the `seen_view_names` dedup order.
- Add any file-deletion side effect here — this endpoint is read-only. Cleanup is delete_build's job (Task 1) and/or the existing `scripts/cleanup-build-orphans.py`.
- Persist the soft-deleted set anywhere — rebuild it fresh on each request from the current KV state.

Reference D-01 from this plan's must_haves (truth #1, #4): deleted builds stay deleted; legitimate fs-orphans still surface.
  </action>
  <verify>
    <automated>python3 -c "import ast; ast.parse(open('agent-gateway/src/ui/router.py').read())"</automated>
  </verify>
  <done>
`get_builds` builds a `soft_deleted_view_names: set[str]` from ALL KV records (independent of `include_deleted`) during the KV fetch loop. Filesystem scanner skips `json_file.stem` if it's in that set, BEFORE the `seen_view_names` dedup check. Legitimate orphans (no matching KV `view_name`) still produce a `source="filesystem"` row. File parses cleanly; no runtime import missing (`pathlib` already imported at L751).
  </done>
</task>

<task type="checkpoint:human-verify" gate="blocking">
  <name>Task 3: Manual regression test — soft-delete stays deleted</name>
  <what-built>
Code changes to `agent-gateway/src/ui/router.py`:
- `delete_build` now globs across all `projects/*/dashboards/` to clean up files even when the KV `file_path` is stale, and uses the correct Splunk app from `splunk_app_target`.
- `get_builds` filesystem scanner now skips any `.json` stem that matches a soft-deleted KV record's `view_name`.
  </what-built>
  <how-to-verify>
**Prerequisite — gateway must be restarted to pick up code changes.** Per CLAUDE.md gateway conventions, code changes to `agent-gateway/src/` require a gateway restart (Docker: `docker-compose -f agent-gateway/docker-compose.yml restart`, or the equivalent `wait_for` systemd/local runner you use). The executor does NOT restart the gateway — user does.

**Happy-path regression (~3 minutes):**
1. Open the Splunk Ninja UI in a browser. Confirm you see the current build list.
2. Build a brand-new dashboard via the create flow (any simple "hello world" style — name it `nsu-test-delete`, pick any theme). Wait for it to complete and appear in the build list with cost/token metadata populated.
3. Click the Delete button on the `nsu-test-delete` row.
4. **Expected:** row disappears from the list (no "metadata gone but row stayed" symptom).
5. Hard-reload the browser page (`Cmd+Shift+R` / `Ctrl+Shift+R`).
6. **Expected:** row stays gone. The file under `projects/<proj>/dashboards/nsu-test-delete--<theme>--v1.json` and its `.xml` sibling are gone from disk. Run `ls projects/*/dashboards/nsu-test-delete*` from the repo root to confirm — should print nothing matching.
7. Curl `GET /ui/builds` directly (gateway URL + token per your local setup) and confirm no `nsu-test-delete` entry.
8. Curl `GET /ui/builds?include_deleted=true` and confirm the soft-deleted KV record IS still present with `deleted_at` populated (aggregation/cost-history preserved).

**Stale-file-path regression (the actual reproducer):**
1. Re-create the bug's exact shape. In the KV Store, find or create a record where `file_path` points to a project directory (`projects/<A>/dashboards/<name>.json`) but the real files live in `projects/<B>/dashboards/<name>.{json,xml}`. The simplest way: build a dashboard in project A, then manually `mv projects/A/dashboards/<name>.* projects/B/dashboards/` so the KV record's file_path is now stale.
2. Verify via `GET /ui/builds` that the row appears normally (KV is authoritative for source="kv" rows — this doesn't depend on disk reality).
3. Click Delete.
4. **Expected:** row vanishes AND `ls projects/*/dashboards/<name>*` returns nothing — the glob sweep in Task 1 found the real files under project B and removed them.
5. Hard-reload. **Expected:** row does NOT come back via the filesystem scanner (soft-delete skip in Task 2 covers it).

**Orphan-rescue regression (legitimate fs-orphan still works):**
1. Manually copy a JSON file into `projects/<existing-project>/dashboards/orphan-test--default--v1.json` (no corresponding KV record).
2. Hard-reload the build list.
3. **Expected:** row appears with `source=filesystem`, no cost/hash_id (this is the legitimate orphan-rescue path used by `scripts/cleanup-build-orphans.py`).
4. Run `python3 scripts/cleanup-build-orphans.py` (dry-run) and confirm it still detects it as an orphan. You can `rm` the file to clean up, no need to run `--yes`.

**Failure signals:**
- Row reappears after reload → Task 2 skip not wired correctly; inspect `soft_deleted_view_names` population.
- Files survive on disk after delete → Task 1 glob pattern wrong or path-traversal guard too restrictive.
- Splunk view still deployed in the non-Splunk_Ninja app → Task 1 Change A (splunk_app_target) not picked up.
- Legitimate orphans no longer surface → Task 2 skip too aggressive (check that filter only hits `deleted_at != ""` records).
  </how-to-verify>
  <resume-signal>Type "approved" if all three regression flows pass, or describe what failed (which step, observed vs expected).</resume-signal>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| UI → Gateway `/ui/builds/{hash_id}` DELETE | Authenticated via `_verify_ui_token`; `hash_id` is path param, never a filesystem path |
| Gateway → local filesystem (unlink) | Delete loop constructs paths from KV `file_path` + globbed view_name; both canonicalized via `.resolve()` and verified with `.is_relative_to(projects_root)` |
| Gateway → Splunk REST `/data/ui/views/<view_name>` DELETE | `view_name` derived from KV `file_path` stem — not user-attacker controllable without a write path into KV |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-nsu-01 | Tampering | New glob sweep in `delete_build` | mitigate | `projects_root.glob("*/dashboards/<view_name>.{json,xml}")` only matches two levels deep; each hit is `.resolve()` + `.is_relative_to(projects_root)` checked, mirroring the existing `scripts/cleanup-build-orphans.py` guard. A view_name containing `..` or `/` would produce a pattern Python treats literally, so no escape. |
| T-nsu-02 | Denial of Service | `projects_root.glob` on pathological project trees | accept | Glob is bounded to `*/dashboards/exact-stem.{json,xml}` — at most 2× (number of project dirs) stat calls. Typical deployment: <20 projects. Not a concern. |
| T-nsu-03 | Information Disclosure | `soft_deleted_view_names` set | accept | Set contains only view_name stems (already visible to authenticated callers via `include_deleted=true`). No PII, no tokens. Built in-memory per request, not persisted. |
| T-nsu-04 | Elevation of Privilege | `splunk_app_target` controls which Splunk app's view gets DELETEd | mitigate | `splunk_app_target` comes from KV record created by `save_build`, which is itself `_verify_ui_token`-gated. Attacker with a token can already write KV, so this does not widen the attack surface. Fallback to `"Splunk_Ninja"` preserves legacy behavior. |
| T-nsu-05 | Spoofing | Soft-deleted stem collision with new fs-orphan | accept | If a user drops a file named `<exact-deleted-stem>.json` into `projects/<any>/dashboards/`, it will be hidden. Edge case — user can rename or `include_deleted=true` to diagnose. Not worth the UX complexity of a "maybe-resurrect" heuristic. |
</threat_model>

<verification>
- `python3 -c "import ast; ast.parse(open('agent-gateway/src/ui/router.py').read())"` — file parses cleanly after both edits.
- Manual regression (Task 3) — three flows: happy-path delete, stale-file_path repro, orphan-rescue preservation.
- No new imports required: `pathlib` is already imported at L751 (`get_builds`) and L1135 (`delete_build`); `logging` at L1134.
- No schema/data model changes. KV record shape unchanged. Response shape of `delete_build` unchanged.
</verification>

<success_criteria>
1. Clicking Delete on a KV-backed build removes the row from the list and it stays gone after a hard reload — even when `file_path` in KV disagrees with where the files actually live on disk.
2. `scripts/cleanup-build-orphans.py` continues to detect legitimate filesystem orphans (files with no KV record) — the fs-orphan rescue path is preserved.
3. Splunk views deployed to non-`Splunk_Ninja` apps (e.g. project "Test") get properly DELETEd when their build is soft-deleted.
4. KV record survives soft-delete with `deleted_at` populated, so cost/usage aggregations via `include_deleted=true` stay intact.
5. Gateway logs show `INFO` lines for any glob-swept files with `hash_id` in the message, so stale-file_path corrections are auditable.
</success_criteria>

<output>
After completion, create `.planning/quick/260423-nsu-fix-soft-delete-remove-orphan-files-on-d/260423-nsu-SUMMARY.md` documenting:
- The two-bug diagnosis (file_path drift + fs-scanner resurrection).
- The glob-based cleanup pattern in `delete_build` (with a note about the `splunk_app_target` fix).
- The `soft_deleted_view_names` set pattern in `get_builds` (emphasizing orphan-rescue preservation).
- Gateway restart requirement and the three-flow regression script that validated the fix.
</output>
