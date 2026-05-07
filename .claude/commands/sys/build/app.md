---
description: "Build a Splunk app from apps_source/ templates — resolve placeholders and stage in apps_pkg/: $ARGUMENTS"
---

# sys:build:app — Build a Splunk App from Source Templates

Resolves `{{PLACEHOLDER}}` tokens in `apps_source/` templates and stages the
configured, deployment-ready apps in `apps_pkg/`. Does NOT deploy or copy to
Splunk — use a deploy command for that.

## Parse Arguments

- **App name** (optional): Which app to build. One of:
  - `Splunk_Ninja` — Search Head app (dashboards, KV Store, saved searches)
  - `TA-Splunk_Ninja_hwf` — HEC input definitions
  - `TA-Splunk_Ninja_idx` — Index definitions + index-time props
  - `all` (default) — build all three
- **--values** (optional): JSON string or file path with placeholder overrides

Examples:
- `/sys:build:app` — build all apps with defaults
- `/sys:build:app Splunk_Ninja` — build just the SH app
- `/sys:build:app TA-Splunk_Ninja_idx --values '{"INDEX_PREFIX": "ninja"}'`

## Placeholder Defaults

| Placeholder | Default | Notes |
|-------------|---------|-------|
| `INDEX_EVENTS` | `ninja` | Main events index |
| `INDEX_METRICS` | `ninja_metrics` | Metrics index (datatype=metric) |
| `INDEX_SUMMARY` | `ninja_summary` | Long-term summary index |
| `INDEX_EVENTS_RETENTION_SECS` | `7776000` | 90 days |
| `INDEX_METRICS_RETENTION_SECS` | `7776000` | 90 days |
| `INDEX_SUMMARY_RETENTION_SECS` | `7776000` | 90 days |
| `HEC_TOKEN` | *(required if building HWF)* | UUID for the HEC input |
| `APP_LABEL` | *(derived from app name)* | Human-readable app label |
| `APP_DESCRIPTION` | *(derived from app name)* | App description string |

If `HEC_TOKEN` is needed and not provided, generate one: `python3 -c "import uuid; print(uuid.uuid4())"`.

## Execution

### Step 1: Determine which apps to build

If no app specified, build all three. Verify the app exists in `apps_source/`:

```bash
ls apps_source/
```

### Step 2: Gather placeholder values

Merge in this order (later wins):
1. Hardcoded defaults (table above)
2. `--values` argument (JSON object)
3. If `HEC_TOKEN` is still empty and HWF is being built, generate one

### Step 3: Resolve templates

For each app being built:

1. Create staging directory: `apps_pkg/<app>/`
2. Copy the entire `apps_source/<app>/` tree to `apps_pkg/<app>/`
3. Find all `.conf` and `.meta` files in the staging copy
4. Replace every `{{PLACEHOLDER}}` with its resolved value

```python
import pathlib

def resolve_templates(app_dir: str, values: dict[str, str]):
    for path in pathlib.Path(app_dir).rglob("*"):
        if path.is_file() and path.suffix in ('.conf', '.meta'):
            content = path.read_text()
            for key, val in values.items():
                content = content.replace(f"{{{{{key}}}}}", val)
            path.write_text(content)
```

### Step 4: Set `is_configured = true`

In each `app.conf`, ensure `is_configured = true` (templates have `is_configured = false`).

### Step 5: Report results

```
Build complete:
  ✓ Splunk_Ninja         → apps_pkg/Splunk_Ninja/
  ✓ TA-Splunk_Ninja_hwf  → apps_pkg/TA-Splunk_Ninja_hwf/
  ✓ TA-Splunk_Ninja_idx  → apps_pkg/TA-Splunk_Ninja_idx/

Resolved values:
  INDEX_EVENTS           = ninja
  INDEX_METRICS          = ninja_metrics
  INDEX_SUMMARY          = ninja_summary
  HEC_TOKEN              = 2f6daeec-cce9-4263-92d5-7305ab6b1a7e

Output staged in apps_pkg/ — ready for deployment.
```

## Notes

- Source templates in `apps_source/` are never modified — only the `apps_pkg/` copies
- `apps_pkg/` is gitignored — safe to overwrite freely
- Re-running overwrites previous staged output
- For the `Splunk_Ninja` app, the React UI bundle in `appserver/static/` is included as-is
  (run `npm run build` in `ui-src/` separately if needed)
