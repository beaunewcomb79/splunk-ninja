#!/usr/bin/env python3
"""
One-shot migration: lineage-v2 schema for ninja_dashboard_builds.

For each existing KV row:
  - Assigns build_seq (per identity_hash, ordered by parsed version + created_at).
  - Assigns parent_seq using the legacy `version` string:
      * "1"   -> root (parent_seq = null)
      * "2"   -> parent = build with version "1"
      * "1.1" -> parent = build with version "1"
      * "2.1" -> parent = build with version "2"
  - Assigns identity_hash from the filename (4-segment hash, fallback project|name|theme).
  - Sets display_label = "v" + original version string.
  - Updates _key to `<identity_hash>-b<build_seq>` (creates new row, deletes old key).

For each on-disk dashboard file in projects/<app>/dashboards/:
  - Renames `<name>--<theme>--v<N>--<hash>.{json,xml}` to `--b<seq>--`
    using the build_seq computed above.

Run from project root:
  python3 scripts/migrate-lineage-v2.py            # dry run, prints plan
  python3 scripts/migrate-lineage-v2.py --apply    # actually mutate KV + filesystem
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import ssl
from collections import defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KV_BASE = "https://localhost:8089/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_dashboard_builds"
SPLUNK_USER = os.environ.get("SPLUNK_USERNAME", "admin")
SPLUNK_PASS = os.environ.get("SPLUNK_PASSWORD", "")

VERSION_RE = re.compile(r"^(\d+)(?:\.(\d+))?$")


def kv_request(method: str, url: str, body: dict[str, Any] | None = None) -> Any:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    auth = urllib.parse.quote(f"{SPLUNK_USER}:{SPLUNK_PASS}", safe=":/")
    import base64
    token = base64.b64encode(f"{SPLUNK_USER}:{SPLUNK_PASS}".encode()).decode()
    req.add_header("Authorization", f"Basic {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, context=ctx) as resp:
        text = resp.read().decode("utf-8") or "{}"
        return json.loads(text) if text.strip() else None


def parse_filename(file_path: str) -> dict[str, str]:
    """Returns dict with name, theme, version, hash (or empty strings)."""
    stem = Path(file_path).stem
    parts = stem.split("--")
    return {
        "name": parts[0] if len(parts) > 0 else "",
        "theme": parts[1] if len(parts) > 1 else "",
        "version": parts[2].lstrip("vV") if len(parts) > 2 else "",
        "hash": parts[3] if len(parts) > 3 else "",
        "stem": stem,
    }


def identity_for(row: dict[str, Any]) -> str:
    """8-char hash from filename if available, else legacy composite key."""
    parsed = parse_filename(row.get("file_path", ""))
    if parsed["hash"]:
        return parsed["hash"]
    return f"legacy:{row.get('project', '')}|{row.get('dashboard_name', '')}|{row.get('theme', '')}"


def version_sort_key(v: str) -> tuple[int, int]:
    m = VERSION_RE.match(v or "1")
    if not m:
        return (0, 0)
    return (int(m.group(1)), int(m.group(2) or 0))


def plan_migration(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Group by identity
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        # Skip rows already migrated
        if r.get("build_seq") is not None and r.get("parent_seq") is not None:
            continue
        if r.get("deleted_at"):
            continue
        groups[identity_for(r)].append(r)

    plan: list[dict[str, Any]] = []
    for identity, group in groups.items():
        # Sort by (version, created_at) to assign seq numbers
        group.sort(key=lambda r: (version_sort_key(r.get("version", "1")), r.get("created_at", "") or r.get("timestamp", "")))
        # Map version -> build_seq, then parent lookup by version
        seq_for_version: dict[str, int] = {}
        for i, r in enumerate(group, start=1):
            seq_for_version[r.get("version", str(i))] = i
        for i, r in enumerate(group, start=1):
            v = r.get("version", "1")
            parent_seq: int | None = None
            m = VERSION_RE.match(v)
            if m:
                major = int(m.group(1))
                minor = m.group(2)
                if minor:
                    # Branch: parent is the trunk build at this major
                    parent_seq = seq_for_version.get(str(major))
                elif major > 1:
                    # Trunk: parent is the previous trunk
                    parent_seq = seq_for_version.get(str(major - 1))
            parsed = parse_filename(r.get("file_path", ""))
            new_key = f"{identity if not identity.startswith('legacy:') else parsed['hash'] or 'legacy'}-b{i}"
            updates = {
                "_key_old": r.get("_key"),
                "_key_new": new_key,
                "row": r,
                "build_seq": i,
                "parent_seq": parent_seq,
                "identity_hash": identity if not identity.startswith("legacy:") else parsed["hash"],
                "display_label": f"v{v}",
                # Filename rename target
                "old_path": r.get("file_path", ""),
                "new_path": "",
            }
            if r.get("file_path"):
                old = Path(r["file_path"])
                new_stem = f"{parsed['name']}--{parsed['theme']}--b{i}"
                if parsed["hash"]:
                    new_stem += f"--{parsed['hash']}"
                updates["new_path"] = str(old.with_name(new_stem + old.suffix))
            plan.append(updates)
    return plan


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="Mutate KV + filesystem (default: dry run)")
    args = ap.parse_args()

    # 1) Read all KV rows
    rows = kv_request("GET", KV_BASE + "?output_mode=json")
    if not isinstance(rows, list):
        print(f"ERROR: KV read failed: {rows!r}", file=sys.stderr)
        return 1
    print(f"Read {len(rows)} KV rows.")

    plan = plan_migration(rows)
    if not plan:
        print("No rows need migration.")
        return 0

    # Print plan
    print(f"\nMigration plan ({len(plan)} rows):")
    for p in plan:
        print(f"  KV  {p['_key_old']:>12s} -> {p['_key_new']:<22s} "
              f"seq={p['build_seq']} parent={p['parent_seq']} label={p['display_label']}")
        if p["old_path"]:
            print(f"  FS  {p['old_path']}")
            print(f"      → {p['new_path']}")
            for ext in (".json", ".xml"):
                # The source rows store the .json path; both files share the stem.
                old_xml = Path(p["old_path"]).with_suffix(ext)
                if old_xml.exists() and ext != Path(p["old_path"]).suffix:
                    new_xml = Path(p["new_path"]).with_suffix(ext)
                    print(f"      sibling: {old_xml} → {new_xml}")

    if not args.apply:
        print("\n(dry run — pass --apply to execute)")
        return 0

    print("\nApplying migration...")
    # 2) Filesystem renames first (so KV updates point at the new paths).
    for p in plan:
        if not p["old_path"] or not p["new_path"] or p["old_path"] == p["new_path"]:
            continue
        old_json = (PROJECT_ROOT / p["old_path"]).resolve()
        new_json = (PROJECT_ROOT / p["new_path"]).resolve()
        # Only rename if old exists and new doesn't (avoid clobbering)
        for ext in (".json", ".xml"):
            old = old_json.with_suffix(ext)
            new = new_json.with_suffix(ext)
            if old.exists() and not new.exists():
                old.rename(new)
                print(f"  renamed {old.relative_to(PROJECT_ROOT)} -> {new.relative_to(PROJECT_ROOT)}")
            elif old.exists() and new.exists():
                print(f"  SKIP (target exists): {new.relative_to(PROJECT_ROOT)}")

    # 3) KV updates: insert new rows with new keys, then delete old rows.
    for p in plan:
        row = dict(p["row"])
        row["_key"] = p["_key_new"]
        row["hash_id"] = p["_key_new"]
        row["build_seq"] = p["build_seq"]
        row["parent_seq"] = p["parent_seq"]
        if p["identity_hash"]:
            row["identity_hash"] = p["identity_hash"]
        row["display_label"] = p["display_label"]
        if p["new_path"]:
            row["file_path"] = p["new_path"]
            row["view_name"] = Path(p["new_path"]).stem
        # Strip stale Splunk-internal fields
        for k in ("_user", "_oid"):
            row.pop(k, None)
        try:
            kv_request("POST", KV_BASE, row)
            print(f"  KV inserted {p['_key_new']}")
        except Exception as e:
            print(f"  KV insert FAILED for {p['_key_new']}: {e}", file=sys.stderr)
            continue
        # Delete old key (only if it differs)
        if p["_key_old"] and p["_key_old"] != p["_key_new"]:
            try:
                kv_request("DELETE", f"{KV_BASE}/{urllib.parse.quote(p['_key_old'])}")
                print(f"  KV deleted old key {p['_key_old']}")
            except Exception as e:
                print(f"  KV delete failed for {p['_key_old']}: {e}", file=sys.stderr)

    print("\nDone.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
