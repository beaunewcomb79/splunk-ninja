#!/usr/bin/env python3
"""
Setup Apps — Configure Splunk Ninja apps for deployment.

Reads template files from apps_source/, substitutes {{PLACEHOLDER}} tokens
with values from a JSON config file, and writes deployment-ready apps to apps_pkg/.

Usage:
    python3 scripts/setup-apps.py <config.json>
    python3 scripts/setup-apps.py --print-defaults

Index model (three indexes derived from INDEX_PREFIX):
    {{INDEX_EVENTS}}                Regular events index (default: ninja)
    {{INDEX_METRICS}}               Metrics index (default: ninja_metrics)
    {{INDEX_SUMMARY}}               Summary index (default: ninja_summary)
    {{INDEX_EVENTS_RETENTION_SECS}}  Computed from EVENTS_RETENTION_DAYS
    {{INDEX_METRICS_RETENTION_SECS}} Computed from METRICS_RETENTION_DAYS
    {{INDEX_SUMMARY_RETENTION_SECS}} Computed from SUMMARY_RETENTION_DAYS

Other placeholders:
    {{HEC_TOKEN}}            HEC auth token (required for HWF)
    {{HEC_URL}}              HEC endpoint URL (default: https://localhost:8088)
    {{GATEWAY_URL}}          Agent Gateway URL (default: https://localhost:8443)
    {{GATEWAY_VERIFY_SSL}}   Verify gateway TLS cert (default: false)
    {{GATEWAY_TIMEOUT}}      Gateway timeout in seconds (default: 30)
"""

import json
import os
import re
import shutil
import sys
import tarfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
APPS_SOURCE = os.path.join(PROJECT_ROOT, "apps_source")
APPS_PKG = os.path.join(PROJECT_ROOT, "apps_pkg")

DEFAULTS = {
    "INDEX_PREFIX": "ninja",
    "EVENTS_RETENTION_DAYS": "180",
    "METRICS_RETENTION_DAYS": "180",
    "SUMMARY_RETENTION_DAYS": "2555",
    "HEC_TOKEN": "",
    "HEC_URL": "https://localhost:8088",
    "GATEWAY_URL": "https://localhost:8443",
    "GATEWAY_VERIFY_SSL": "false",
    "GATEWAY_TIMEOUT": "30",
}

ALL_APPS = ["Splunk_Ninja", "TA-Splunk_Ninja_hwf", "TA-Splunk_Ninja_idx"]

BINARY_EXTENSIONS = {".pyc", ".png", ".ico", ".jpg", ".jpeg", ".gif", ".bmp", ".woff", ".woff2", ".ttf", ".eot", ".otf"}

PLACEHOLDER_RE = re.compile(r"\{\{(\w+)\}\}")


def resolve_config(user_config):
    """Merge user config over defaults and compute derived values."""
    resolved = dict(DEFAULTS)
    resolved.update(user_config)

    # Derive index names from prefix
    prefix = resolved["INDEX_PREFIX"]
    resolved["INDEX_EVENTS"] = prefix
    resolved["INDEX_METRICS"] = f"{prefix}_metrics"
    resolved["INDEX_SUMMARY"] = f"{prefix}_summary"

    # Compute retention seconds from days
    for tier in ("EVENTS", "METRICS", "SUMMARY"):
        days = int(resolved.get(f"{tier}_RETENTION_DAYS", "180"))
        resolved[f"INDEX_{tier}_RETENTION_SECS"] = str(days * 86400)

    # Ensure string values
    for k, v in resolved.items():
        resolved[k] = str(v)

    return resolved


def substitute(content, config):
    """Replace {{PLACEHOLDER}} tokens in content string."""
    warnings = []

    def replacer(match):
        key = match.group(1)
        if key in config:
            return config[key]
        warnings.append(key)
        return match.group(0)

    result = PLACEHOLDER_RE.sub(replacer, content)
    return result, warnings


def build_app(app_name, config):
    """Copy one app from apps_source to apps_pkg with placeholder substitution."""
    src_root = os.path.join(APPS_SOURCE, app_name)
    dst_root = os.path.join(APPS_PKG, app_name)

    if not os.path.isdir(src_root):
        print(f"  SKIP: {src_root} not found", file=sys.stderr)
        return False

    all_warnings = []
    file_count = 0

    for dirpath, dirnames, filenames in os.walk(src_root):
        # Skip __pycache__
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]

        rel_dir = os.path.relpath(dirpath, src_root)
        dst_dir = os.path.join(dst_root, rel_dir)
        os.makedirs(dst_dir, exist_ok=True)

        for filename in filenames:
            src_file = os.path.join(dirpath, filename)
            dst_file = os.path.join(dst_dir, filename)
            ext = os.path.splitext(filename)[1].lower()

            if ext in BINARY_EXTENSIONS:
                shutil.copy2(src_file, dst_file)
            else:
                with open(src_file, "r", encoding="utf-8") as f:
                    content = f.read()

                output, warnings = substitute(content, config)
                all_warnings.extend(warnings)

                with open(dst_file, "w", encoding="utf-8") as f:
                    f.write(output)

            file_count += 1

    # Build .spl package (tar.gz with .spl extension, app dir at top level)
    spl_path = os.path.join(APPS_PKG, f"{app_name}.spl")
    with tarfile.open(spl_path, "w:gz") as tar:
        tar.add(dst_root, arcname=app_name)

    spl_size = os.path.getsize(spl_path)
    size_label = (
        f"{spl_size / 1024:.0f} KB" if spl_size < 1024 * 1024
        else f"{spl_size / (1024 * 1024):.1f} MB"
    )
    print(f"  {app_name}: {file_count} files → {app_name}.spl ({size_label})")

    if all_warnings:
        unique = sorted(set(all_warnings))
        print(f"    WARNING: unresolved placeholders: {', '.join(unique)}", file=sys.stderr)

    return True


def setup(config_path):
    """Main setup: read config, build all selected apps."""
    with open(config_path, "r", encoding="utf-8") as f:
        user_config = json.load(f)

    config = resolve_config(user_config)
    apps = user_config.get("apps", ALL_APPS)

    # Clean output directory
    if os.path.exists(APPS_PKG):
        shutil.rmtree(APPS_PKG)
    os.makedirs(APPS_PKG, exist_ok=True)

    # Save the resolved config for reproducibility
    config_out = os.path.join(APPS_PKG, "setup-config.json")

    # Redact HEC token in saved config
    saved_config = dict(config)
    if saved_config.get("HEC_TOKEN"):
        saved_config["HEC_TOKEN"] = saved_config["HEC_TOKEN"][:8] + "..."

    with open(config_out, "w", encoding="utf-8") as f:
        json.dump(saved_config, indent=2, fp=f)
        f.write("\n")

    print(f"\nBuilding apps from {APPS_SOURCE} → {APPS_PKG}\n")

    built = 0
    for app in apps:
        if build_app(app, config):
            built += 1

    print(f"\n{built} app(s) ready in apps_pkg/")

    # Summary
    if not config.get("HEC_TOKEN"):
        print(
            "\nWARNING: HEC_TOKEN is empty — set it in your config before "
            "deploying TA-Splunk_Ninja_hwf"
        )

    if "TA-Splunk_Ninja_idx" in apps:
        events_days = int(config.get("EVENTS_RETENTION_DAYS", "180"))
        metrics_days = int(config.get("METRICS_RETENTION_DAYS", "180"))
        summary_days = int(config.get("SUMMARY_RETENTION_DAYS", "2555"))
        print(f"\nIndexes:")
        print(f"  {config['INDEX_EVENTS']:20s}  {events_days:>4d}-day retention")
        print(f"  {config['INDEX_METRICS']:20s}  {metrics_days:>4d}-day retention  (metrics)")
        print(f"  {config['INDEX_SUMMARY']:20s}  {summary_days:>4d}-day retention")

    if "TA-Splunk_Ninja_hwf" in apps:
        print(
            f"\nHEC input: enabled"
            f" → default index={config['INDEX_EVENTS']}"
            f"  allowed=[{config['INDEX_EVENTS']}, {config['INDEX_METRICS']}, {config['INDEX_SUMMARY']}]"
        )

    if "Splunk_Ninja" in apps:
        print(f"\nGateway: {config['GATEWAY_URL']} (SSL verify: {config['GATEWAY_VERIFY_SSL']})")

    print()


def print_defaults():
    """Print default config as JSON template."""
    template = dict(DEFAULTS)
    template["apps"] = ALL_APPS
    print(json.dumps(template, indent=2))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <config.json>", file=sys.stderr)
        print(f"       {sys.argv[0]} --print-defaults", file=sys.stderr)
        sys.exit(1)

    if sys.argv[1] == "--print-defaults":
        print_defaults()
    else:
        setup(sys.argv[1])
