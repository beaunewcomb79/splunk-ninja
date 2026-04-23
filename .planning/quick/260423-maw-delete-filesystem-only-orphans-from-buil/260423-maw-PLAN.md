---
phase: 260423-maw
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - scripts/cleanup-build-orphans.py
autonomous: true
requirements:
  - QUICK-MAW-01
must_haves:
  truths:
    - "A reusable CLI at scripts/cleanup-build-orphans.py lists filesystem-only orphan builds from GET /ui/builds"
    - "Running the script with --yes removes the orphan JSON + paired XML from projects/ and best-effort deletes the matching Splunk view"
    - "After the cleanup run, GET /ui/builds returns exactly the 2 cost-bearing KV rows (no source=filesystem rows remain)"
    - "The script defaults to --dry-run so an accidental invocation never deletes files"
    - "KV-backed rows (source=kv, cost_usd != null, hash_id present) are NEVER touched by the filter"
  artifacts:
    - path: "scripts/cleanup-build-orphans.py"
      provides: "Reusable orphan-cleanup CLI (dry-run default, --yes to execute)"
      contains: "argparse"
      min_lines: 150
  key_links:
    - from: "scripts/cleanup-build-orphans.py"
      to: "GET http://localhost:8443/ui/builds"
      via: "urllib.request"
      pattern: "ui/builds"
    - from: "scripts/cleanup-build-orphans.py"
      to: "DELETE https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/<view_name>"
      via: "urllib.request with method=DELETE and basic auth"
      pattern: "data/ui/views"
    - from: "scripts/cleanup-build-orphans.py"
      to: "POST https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/_reload"
      via: "urllib.request POST (single call, post-loop)"
      pattern: "views/_reload"
---

<objective>
Build a reusable Python CLI at `scripts/cleanup-build-orphans.py` that removes
filesystem-only orphan builds (rows where `source == "filesystem"` and
`cost_usd is null` and no `hash_id`) from the Build List, then run it against
the live system to reduce the current 19-row Build List to the 2 cost-bearing
KV rows.

Purpose: The existing `DELETE /ui/builds/{hash_id}` endpoint can only
soft-delete KV-backed records — it cannot touch rows that exist purely as
files on disk (no `hash_id` to address them). This script closes that gap
with a stdlib-only, dry-run-by-default tool that any future cleanup can reuse.

Output: One new committed script + a cleaned Build List (verified via
post-run GET /ui/builds showing exactly 2 rows).
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@./CLAUDE.md
@.planning/STATE.md
@agent-gateway/src/ui/router.py
@scripts/validate-dashboard.py
@scripts/deploy-dashboard.sh

<interfaces>
<!-- Extracted from agent-gateway/src/ui/router.py — these are the contracts the script consumes. -->
<!-- Executor should not re-read router.py; use these directly. -->

GET /ui/builds response shape (list[dict], each row):
```python
{
  "dashboard_name": str,
  "view_name": str,            # e.g., "my-dash--ocean-glass--v1--a3f8b2c1"
  "version": str,
  "theme": str,
  "timestamp": str,
  "created_at": str | None,
  "updated_at": str | None,
  "project": str,
  "prompt_summary": str,
  "final_prompt": str,
  "file_path": str,            # e.g., "projects/Splunk_Ninja/dashboards/my-dash--ocean-glass--v1.json"
  "splunk_app_target": str,    # always "Splunk_Ninja" in current data
  "splunk_url": str,
  "input_tokens": int | None,
  "output_tokens": int | None,
  "cost_usd": float | None,    # null for filesystem orphans
  "duration_ms": int | None,
  "model": str | None,
  "hash_id": str,              # "" for filesystem orphans
  "needs_deploy": bool,
  "source": str,               # "kv" or "filesystem"  ← FILTER ON THIS
}
```

Orphan predicate (MUST match ALL three):
```python
def is_orphan(row: dict) -> bool:
    return (
        row.get("source") == "filesystem"
        and row.get("cost_usd") is None
        and not row.get("hash_id")   # handles "" and missing
    )
```

Splunk REST endpoints (reuse SPLUNK_USERNAME / SPLUNK_PASSWORD env, reference
deploy-dashboard.sh patterns):

- Per-view delete:  DELETE https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/{view_name}
  → tolerate 404 (view may not be deployed)
- Bulk reload:      POST   https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/_reload
  → call ONCE after the loop, not per-row

Gateway endpoint (no auth required for local per gateway config):
- List builds:      GET http://localhost:8443/ui/builds

Filesystem delete flow (mirror router.py delete_build Step 3, lines 1216-1250):
1. `row["file_path"]` is the JSON path relative to project root.
2. Resolve to absolute path; assert it lives inside `<repo>/projects/` (path-traversal guard).
3. Unlink JSON; compute XML sibling as `json_path.with_suffix(".xml")`; unlink if exists.

Style reference (from validate-dashboard.py):
- Stdlib only: `urllib.request`, `urllib.parse`, `urllib.error`, `json`, `ssl`, `base64`, `pathlib`, `argparse`, `os`, `sys`.
- SSL context with `check_hostname=False`, `verify_mode=ssl.CERT_NONE` for `https://localhost:8089`.
- Basic auth via `base64.b64encode(f"{user}:{password}".encode()).decode()` + `Authorization: Basic <b64>` header.
- `# ── Section ──` comment banners; UPPERCASE_UNDERSCORE module constants.
- `sys.exit(N)` for errors; `argparse.ArgumentParser`.
</interfaces>

<operational_notes>
- `projects/*` IS gitignored (verified: `git check-ignore projects/Splunk_Ninja/dashboards/test.json` → IGNORED). File deletions under `projects/` do not affect git working tree state. Only the new `scripts/cleanup-build-orphans.py` is committed.
- Current live-state audit expectation: `GET /ui/builds` returns 19 rows → 2 should remain after run (per task description). Pre-run headcount is validation-only; the script does NOT hardcode 17 or 19.
- Gateway has NO auth token configured locally; do NOT send `Authorization` header to `http://localhost:8443`.
- Repo root detection: the script lives at `scripts/cleanup-build-orphans.py`, so `REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent`. All `file_path` values are resolved relative to this.
- `splunk_app_target` is always `Splunk_Ninja` in current data but the script MUST read it from each row (not hardcode) so it survives future multi-app support.
- Use `SPLUNK_USERNAME` / `SPLUNK_PASSWORD` env var names (CLAUDE.md convention); also accept `SPLUNK_USER` / `SPLUNK_PASS` as fallbacks to match existing deploy-dashboard.sh. Treat missing password as fatal (sys.exit(2) with clear message).
- Exit codes: 0 on full success (or dry-run), 1 on any filesystem delete failure, 2 on config/auth error, 3 on gateway unreachable.
</operational_notes>
</context>

<tasks>

<task type="auto" tdd="false">
  <name>Task 1: Write scripts/cleanup-build-orphans.py</name>
  <files>scripts/cleanup-build-orphans.py</files>
  <action>
Create a new stdlib-only Python 3 script that implements the orphan-cleanup CLI.

**Shebang + module docstring** (mirror validate-dashboard.py lines 1-17 style):
```python
#!/usr/bin/env python3
"""Delete filesystem-only orphan builds from the Build List.

Filesystem orphans are rows returned by GET /ui/builds where `source == "filesystem"`,
`cost_usd` is null, and no `hash_id` is set. They exist as JSON/XML files under
`projects/<app>/dashboards/` but have no KV Store record, so the regular
DELETE /ui/builds/{hash_id} endpoint cannot address them.

This script:
  1. Fetches the current build list from the gateway.
  2. Filters for filesystem-only orphans.
  3. (Dry-run by default) Deletes each orphan's .json + paired .xml on disk,
     and best-effort DELETEs the matching Splunk view.
  4. Reloads Splunk views once at the end.

Usage:
    python3 scripts/cleanup-build-orphans.py                 # dry run (default, safe)
    python3 scripts/cleanup-build-orphans.py --yes           # actually delete
    python3 scripts/cleanup-build-orphans.py -y --verbose    # delete + chatty

Environment variables:
    GATEWAY_URL      (default: http://localhost:8443)
    SPLUNK_HOST      (default: localhost)
    SPLUNK_PORT      (default: 8089)
    SPLUNK_USERNAME / SPLUNK_USER   (default: admin)
    SPLUNK_PASSWORD / SPLUNK_PASS   (required for destructive mode)

Exit codes:
    0  success (including dry-run)
    1  one or more filesystem deletes failed
    2  missing credentials or config error
    3  gateway unreachable
"""
```

**Imports** (stdlib only):
```python
import argparse
import base64
import json
import os
import pathlib
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
```

**Section 1 — Module constants** (UPPERCASE, at module top):
```python
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PROJECTS_ROOT = (REPO_ROOT / "projects").resolve()
DEFAULT_GATEWAY_URL = "http://localhost:8443"
DEFAULT_SPLUNK_HOST = "localhost"
DEFAULT_SPLUNK_PORT = "8089"
DEFAULT_SPLUNK_USER = "admin"
REQUEST_TIMEOUT = 10.0
```

**Section 2 — Config helpers**:
- `load_config() -> dict` — reads env vars (GATEWAY_URL, SPLUNK_HOST, SPLUNK_PORT, SPLUNK_USERNAME|SPLUNK_USER, SPLUNK_PASSWORD|SPLUNK_PASS). Returns a dict `{gateway_url, splunk_base, splunk_user, splunk_password}`. `splunk_base` is `f"https://{host}:{port}"`.
- `make_ssl_context() -> ssl.SSLContext` — disables hostname + cert verification (localhost dev).
- `make_auth_header(user, password) -> str` — returns `"Basic " + b64(user:password)`.

**Section 3 — Orphan predicate**:
```python
def is_orphan(row: dict) -> bool:
    """Filesystem-only orphan: no KV record, no cost, no hash_id."""
    return (
        row.get("source") == "filesystem"
        and row.get("cost_usd") is None
        and not row.get("hash_id")
    )
```

**Section 4 — HTTP helpers** (all use urllib, no extra deps):
- `fetch_builds(gateway_url) -> list[dict]` — GET `{gateway_url}/ui/builds`; returns parsed JSON list. On `URLError`/`ConnectionError`, print error and `sys.exit(3)`. Validate response is a list.
- `delete_splunk_view(splunk_base, app, view_name, auth_header, ctx) -> tuple[bool, str]` — DELETE `{splunk_base}/servicesNS/nobody/{app}/data/ui/views/{view_name}?output_mode=json`. Returns `(True, "deleted")` on 200/201, `(True, "not_found")` on 404 (tolerated), `(False, error_msg)` otherwise. NEVER raise.
- `reload_splunk_views(splunk_base, app, auth_header, ctx) -> tuple[bool, str]` — POST to `.../views/_reload`. Empty body. Returns `(success, detail)`.

**Section 5 — Filesystem delete** (mirror router.py lines 1216-1250 semantics):
```python
def delete_orphan_files(file_path: str) -> dict:
    """Remove the orphan's JSON + paired XML on disk.

    Guards:
      - file_path must resolve under PROJECTS_ROOT (path traversal protection).
      - file_path must have .json suffix.

    Returns {"json": bool, "xml": bool, "errors": [str, ...]}.
    """
```
- Build absolute path: `target = (REPO_ROOT / file_path).resolve()`.
- Assert `target.is_relative_to(PROJECTS_ROOT)` — else append error "path outside projects/".
- Assert `target.suffix == ".json"` — else append error "not a .json path".
- Unlink JSON if `.exists()`; set `result["json"] = True` on success; catch OSError, add to errors.
- XML sibling: `target.with_suffix(".xml")`; same relative-to + exists guards; unlink + catch.
- A missing file is NOT an error (idempotent — log as skipped).

**Section 6 — Main orchestrator** `cleanup(args, config)`:
1. `print("Fetching build list from", gateway_url, "...")`.
2. `builds = fetch_builds(config["gateway_url"])`; `print(f"  {len(builds)} total rows")`.
3. `orphans = [b for b in builds if is_orphan(b)]`; `kv_kept = [b for b in builds if not is_orphan(b)]`.
4. Print a clear header table summary:
   ```
   Build List audit:
     total       : 19
     kv-backed   : 2   (kept — have cost/hash_id)
     fs-orphans  : 17  (candidates for removal)
   ```
   Use actual numbers (no hardcoding).
5. If no orphans → `print("No orphans to clean up.")`; return 0.
6. If dry-run (default): for each orphan print `view_name`, `file_path`, `project`, `splunk_app_target` and the planned actions (unlink JSON, unlink XML, DELETE splunk view). Conclude with `print("DRY RUN — no changes made. Re-run with --yes to execute.")`; return 0.
7. If `--yes`: require splunk password; exit 2 if missing. Build auth header + SSL ctx. Initialize counters `fs_failures = 0`, `splunk_failures = 0`, `deleted = 0`.
8. For each orphan:
   - Print `f"[{i}/{N}] {view_name}"`.
   - Call `delete_orphan_files(file_path)` → if errors list non-empty, increment `fs_failures`, print each.
   - Call `delete_splunk_view(splunk_base, row["splunk_app_target"] or "Splunk_Ninja", view_name, auth_header, ctx)` → log outcome. Failure (neither 2xx nor 404) increments `splunk_failures`.
   - If JSON was removed OR XML was removed OR splunk view removed → `deleted += 1`.
9. After loop: single `reload_splunk_views(...)` call; log success/failure.
10. Print summary:
    ```
    Summary:
      orphans processed : N
      fully cleaned     : deleted
      filesystem errors : fs_failures
      splunk errors     : splunk_failures
    ```
11. Return `1 if fs_failures else 0`. (Splunk delete failures are best-effort — do NOT fail the script; log them loudly and continue.)

**Section 7 — argparse CLI** in `main()`:
```python
parser = argparse.ArgumentParser(
    description="Delete filesystem-only orphan builds from the Build List.",
    epilog="Defaults to dry-run. Pass --yes (or -y) to actually delete.",
)
parser.add_argument("--yes", "-y", action="store_true",
                    help="confirm destructive action (required to delete)")
parser.add_argument("--dry-run", action="store_true",
                    help="explicitly request dry run (already the default)")
parser.add_argument("--verbose", "-v", action="store_true",
                    help="print per-request debug details")
args = parser.parse_args()
# --dry-run explicitly wins if both passed (defensive)
if args.dry_run:
    args.yes = False
```

**Anti-patterns explicitly avoided (document via comments near each):**
- Do NOT hardcode the 17 current orphan view_names; derive at runtime from the filter.
- Do NOT touch `apps_source/Splunk_Ninja/local/data/ui/views/*.xml` — those are template XML, not build output.
- Do NOT follow symlinks outside `projects/` (the `is_relative_to` check blocks this).
- Do NOT delete the KV-backed builds — filter guarantees `source == "filesystem"` AND `not hash_id`.
- Do NOT call `/_reload` inside the per-orphan loop (wastes 17+ HTTP round trips); call exactly once at the end.
- Do NOT use `httpx` — it is only installed in the gateway container, not on the host that runs scripts.

**Make it executable:**
At end of file:
```python
if __name__ == "__main__":
    sys.exit(main())
```
After writing, `chmod +x scripts/cleanup-build-orphans.py`.

**Syntax sanity check:**
Run `python3 -c "import ast; ast.parse(open('scripts/cleanup-build-orphans.py').read())"` to catch syntax errors before execution in Task 2.
  </action>
  <verify>
    <automated>python3 -c "import ast,sys; ast.parse(open('scripts/cleanup-build-orphans.py').read()); print('syntax-ok')" &amp;&amp; python3 scripts/cleanup-build-orphans.py --help | grep -E '(--yes|--dry-run)' &amp;&amp; test -x scripts/cleanup-build-orphans.py &amp;&amp; echo OK</automated>
  </verify>
  <done>
Script exists at `scripts/cleanup-build-orphans.py`, is executable, parses as valid Python,
`--help` lists `--yes`, `--dry-run`, and `--verbose`, and running without flags produces a
dry-run report listing the current orphans (no deletions occur).
  </done>
</task>

<task type="auto" tdd="false">
  <name>Task 2: Run cleanup against live system and verify 2 rows remain</name>
  <files>(no file edits — live system mutation + verification)</files>
  <action>
Execute the script against the running gateway + Splunk instance to perform the
cleanup described in the task brief, then verify the result.

**Step 1 — Pre-flight dry run.** Confirm the orphan filter matches the expected population:
```bash
python3 scripts/cleanup-build-orphans.py
```
Expect output showing ~17 filesystem orphans and ~2 kv-backed rows kept (exact counts
depend on current state; the script prints them). If the dry run shows `0 fs-orphans`,
abort and report — something is already cleaned up.

**Step 2 — Credentials check.** Verify env vars are available:
```bash
test -n "${SPLUNK_PASSWORD:-${SPLUNK_PASS:-}}" && echo "password set" || \
  (echo "ERROR: SPLUNK_PASSWORD or SPLUNK_PASS required" && exit 2)
```
If missing, try AWS SSM (matches deploy-dashboard.sh fallback on line 60-62):
```bash
export SPLUNK_PASSWORD=$(aws ssm get-parameter --name /splunk/SPLUNK_PASS \
  --with-decryption --query Parameter.Value --output text 2>/dev/null)
```

**Step 3 — Destructive run.** Execute with `--yes`:
```bash
python3 scripts/cleanup-build-orphans.py --yes 2>&1 | tee /tmp/cleanup-orphans-run.log
```
Capture the full summary (orphans processed / fully cleaned / filesystem errors /
splunk errors). Report the counts verbatim in the final summary message.

**Step 4 — Post-run verification via gateway.**
```bash
curl -s http://localhost:8443/ui/builds | \
  python3 -c "
import json, sys
rows = json.load(sys.stdin)
fs = [r for r in rows if r.get('source') == 'filesystem']
kv = [r for r in rows if r.get('source') == 'kv']
print(f'total rows: {len(rows)}')
print(f'  kv-backed: {len(kv)}')
print(f'  filesystem: {len(fs)}')
if len(rows) != 2:
    print(f'FAIL: expected 2 rows, got {len(rows)}'); sys.exit(1)
if fs:
    print(f'FAIL: filesystem rows still present: {[r[\"view_name\"] for r in fs]}'); sys.exit(1)
print('PASS: exactly 2 kv-backed rows remain, no filesystem orphans')
"
```

**Step 5 — Spot-check filesystem.** Confirm the orphan JSON files are gone from disk:
```bash
# Should only show the 2 kv-backed dashboards' JSON files
find projects/*/dashboards/ -name '*.json' 2>/dev/null | wc -l
```
The number should match the number of kv-backed rows (expected: 2).

**Step 6 — Splunk view sanity check.** Confirm the deployed view list now matches:
```bash
curl -sk -u "${SPLUNK_USERNAME:-${SPLUNK_USER:-admin}}:${SPLUNK_PASSWORD:-${SPLUNK_PASS}}" \
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views \
  -d output_mode=json -d count=0 2>/dev/null | \
  python3 -c "
import json, sys
data = json.load(sys.stdin)
names = [e['name'] for e in data.get('entry', [])]
# Print count only — list may include other app views we shouldn't count on
print(f'Splunk_Ninja has {len(names)} views registered')
" || echo "splunk query optional — non-fatal"
```
This is informational; the canonical pass/fail is Step 4.

**Failure handling:**
- If Step 3 reports `filesystem errors > 0`: inspect `/tmp/cleanup-orphans-run.log`, remediate the specific file (permissions? path traversal guard misfire?), and re-run. Do NOT mask the error.
- If Step 4 still shows `source=filesystem` rows: the script's filter missed them (likely a KV record exists without cost_usd but *with* hash_id — those are NOT orphans per spec). Report the residual `view_name`s and let the user decide.
- If Step 3's splunk errors > 0 but Step 4 passes: accept (best-effort per brief); report the residual Splunk view names in the final summary for manual follow-up.

**Commit:** Only `scripts/cleanup-build-orphans.py` is committed. The deleted
JSON/XML files under `projects/*/dashboards/` are gitignored (verified pre-plan:
`git check-ignore projects/Splunk_Ninja/dashboards/test.json` → IGNORED) so they
do NOT appear in `git status` and require no commit action.
  </action>
  <verify>
    <automated>curl -s http://localhost:8443/ui/builds | python3 -c "import json,sys; rows=json.load(sys.stdin); fs=[r for r in rows if r.get('source')=='filesystem']; assert len(rows)==2, f'expected 2 rows, got {len(rows)}'; assert not fs, f'filesystem rows remain: {[r[\"view_name\"] for r in fs]}'; print('PASS')"</automated>
  </verify>
  <done>
`GET /ui/builds` returns exactly 2 rows, both with `source == "kv"` and `cost_usd != null`,
and no row has `source == "filesystem"`. The cleanup script's summary output is captured
and reported (orphans deleted count, any splunk-delete failures noted but non-fatal).
  </done>
</task>

</tasks>

<verification>
Overall plan verification:

1. **Script exists + executable**: `test -x scripts/cleanup-build-orphans.py && python3 scripts/cleanup-build-orphans.py --help`.
2. **Defaults to dry-run**: `python3 scripts/cleanup-build-orphans.py` (no flags) prints "DRY RUN" and does NOT mutate state (re-run `GET /ui/builds` — same count).
3. **Destructive run succeeded**: the `--yes` invocation finished with exit 0 (or exit 1 only if splunk errors, which are non-fatal per spec).
4. **Build List is clean**: `GET http://localhost:8443/ui/builds | jq 'length'` returns 2.
5. **Only kv rows remain**: `GET /ui/builds | jq '[.[] | select(.source != "kv")] | length'` returns 0.
6. **Filesystem is clean**: `find projects/*/dashboards/ -name '*.json' | wc -l` matches the 2 kv-backed builds' file paths.
7. **Script is reusable**: re-running with `--yes` now prints "No orphans to clean up." and exits 0 (idempotency check).
</verification>

<success_criteria>
- [ ] `scripts/cleanup-build-orphans.py` exists, is executable, parses as valid Python 3
- [ ] Script uses stdlib only (no `import httpx`, no `import requests`)
- [ ] Script defaults to dry-run; requires `--yes` to delete
- [ ] Script filters for `source == "filesystem" AND cost_usd is None AND not hash_id`
- [ ] Script guards filesystem deletes with `is_relative_to(PROJECTS_ROOT)` path-traversal check
- [ ] Script calls `/_reload` exactly once after the loop, not per-orphan
- [ ] Script tolerates 404 from Splunk view DELETE (non-fatal)
- [ ] Live run against current system reduced `GET /ui/builds` from 19 rows to exactly 2 rows
- [ ] All remaining rows have `source == "kv"` and `cost_usd != null`
- [ ] The 2 kv-backed rows are preserved (not touched by the filter)
- [ ] Cleanup summary output (orphans deleted / filesystem errors / splunk errors) is captured and reported
- [ ] Re-running with `--yes` now shows "No orphans to clean up." (idempotency)
</success_criteria>

<output>
After completion, create `.planning/quick/260423-maw-delete-filesystem-only-orphans-from-buil/260423-maw-SUMMARY.md`
with:
- What was shipped (script path + key design choices: dry-run default, stdlib-only, path guards)
- Live run counts (before: 19 rows / after: 2 rows; N orphans removed, Y splunk errors if any)
- The commit hash for the new script
- Any residual Splunk views that failed to DELETE (manual follow-up list, if applicable)
</output>
