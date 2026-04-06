# sys:apps:setup — Configure Splunk Ninja Apps for Deployment

Interactive setup wizard. Gathers environment-specific values, then runs
`scripts/setup-apps.py` to produce deployment-ready apps in `apps_pkg/`.

## Procedure

### 1. Show available apps

Read the directories in `apps_source/` and present them:

| App | Deploy To | What it contains |
|-----|-----------|-----------------|
| `Splunk_Ninja` | Search Heads | Dashboards, alert action, KV Store, saved searches, search-time props |
| `TA-Splunk_Ninja_hwf` | HWF / HEC receiver | HEC input definition (allows all 3 indexes) |
| `TA-Splunk_Ninja_idx` | Indexers | Three index definitions + index-time props |

### 2. Ask which apps to build

Use AskUserQuestion. Options:

- **All three (Recommended)** — full distributed deployment
- **Search Head only** — `Splunk_Ninja` only (no index or HEC setup)
- **Search Head + Indexer** — no HEC/HWF app

### 3. Gather configuration

Use AskUserQuestion to collect values. Group related questions together (max 4 per call).
Always show the default value in the description. Skip questions that don't apply to selected apps.

**Round 1 — Index naming** (if IDX or HWF selected):

| Question | Default | Notes |
|----------|---------|-------|
| Index prefix | `ninja` | Derives: `ninja` (events), `ninja_metrics`, `ninja_summary` |

Show the user the three derived index names and ask them to confirm or customize.

**Round 2 — Index retention** (if IDX selected):

| Question | Default | Notes |
|----------|---------|-------|
| Events + metrics retention (days) | `180` (6 months) | Applied to both `ninja` and `ninja_metrics` |
| Summary retention (days) | `2555` (7 years) | Long-term for `ninja_summary` |

**Round 3 — HEC** (if HWF selected):

| Question | Default | Notes |
|----------|---------|-------|
| HEC token | *(required)* | The actual token string |

**Round 4 — Gateway** (if SH selected):

| Question | Default | Notes |
|----------|---------|-------|
| Agent Gateway URL | `https://localhost:8443` | Where the gateway listens |
| HEC return-path URL | `https://localhost:8088` | Gateway writes findings back via HEC |
| Verify SSL certificates? | No | For dev; set Yes for production |
| Gateway timeout (seconds) | `30` | HTTP timeout |

For each question, the "Other" option lets the user type a custom value.
If the user picks the default for everything, that's fine — don't force interaction.

### 4. Build the config JSON

Assemble the gathered values into a JSON object:

```json
{
  "apps": ["Splunk_Ninja", "TA-Splunk_Ninja_hwf", "TA-Splunk_Ninja_idx"],
  "INDEX_PREFIX": "ninja",
  "EVENTS_RETENTION_DAYS": "180",
  "METRICS_RETENTION_DAYS": "180",
  "SUMMARY_RETENTION_DAYS": "2555",
  "HEC_TOKEN": "<gathered>",
  "HEC_URL": "https://localhost:8088",
  "GATEWAY_URL": "https://localhost:8443",
  "GATEWAY_VERIFY_SSL": "false",
  "GATEWAY_TIMEOUT": "30"
}
```

Write this to a temp file, then pass to the script.

### 5. Run the setup script

```bash
python3 scripts/setup-apps.py <config-file>
```

### 6. Report results

Show:
- Which apps were built and where they are (`apps_pkg/<app>/`)
- The `.spl` packages ready for `splunk install app`
- The three-index summary table:

| Index | Type | Retention |
|-------|------|-----------|
| `ninja` | events | 180 days |
| `ninja_metrics` | metrics | 180 days |
| `ninja_summary` | summary | 2555 days |

- Deployment instructions per app:
  - **IDX**: `splunk install app apps_pkg/TA-Splunk_Ninja_idx.spl` → **restart required**
  - **HWF**: `splunk install app apps_pkg/TA-Splunk_Ninja_hwf.spl` → **restart required**
  - **SH**: `splunk install app apps_pkg/Splunk_Ninja.spl` → reload (no restart)
- Any warnings (missing HEC token, etc.)

## Notes

- Template source: `apps_source/` — files contain `{{PLACEHOLDER}}` tokens
- Output: `apps_pkg/` — deployment-ready, gitignored
- Re-running overwrites previous output
- The config JSON is saved in `apps_pkg/setup-config.json` for reproducibility (HEC token redacted)
- Index names are derived: `<prefix>`, `<prefix>_metrics`, `<prefix>_summary`
- `.spl` files are tar.gz archives with the app directory at top level — installable via `splunk install app`
