# Commands

All slash commands available in Splunk Ninja, with usage examples.

---

## Dashboard Lifecycle

```
    Describe ──► Plan ──► Build ──► Optimize ──► Tune ──► Theme ──► Validate ──► Deploy
                  │                                                     │
                  │                                                FAIL │
                  │                                                     ▼
                  │                                            Fix + Learn
                  │                                          (updates 4 locations)
                  │                                                     │
                  └────── saved as .md for ◄───────────────────────────┘
                          reproducible builds
```

---

## Command Reference

### Dashboard commands

| Command                 | Purpose                                                   |
| ----------------------- | --------------------------------------------------------- |
| `/dash:studio:create`   | Build a new dashboard from a text description             |
| `/dash:studio:update`   | Modify an existing dashboard with specific changes        |
| `/dash:studio:optimize` | Consolidate searches, remove orphans, rename IDs          |
| `/dash:studio:theme`    | Browse, apply, or create color themes                     |
| `/dash:studio:validate` | Run structural + optional live validation                 |
| `/dash:studio:fix`      | Diagnose and fix dashboard issues (with learning loop)    |
| `/dash:studio:deploy`   | Deploy to Splunk with a validation gate                   |
| `/dash:studio:pull`     | Pull a deployed dashboard from Splunk to local files      |

### System commands

| Command               | Purpose                                                    |
| --------------------- | ---------------------------------------------------------- |
| `/sys:meta:all`       | Cache all instance metadata (apps, indexes, top fields)    |
| `/sys:meta:indexes`   | Pull index + sourcetype inventory from the live instance   |
| `/sys:meta:fields`    | Pull field summary for a specific index + sourcetype       |
| `/sys:meta:apps`      | Pull installed app inventory from the live instance        |
| `/sys:mcp:token`      | Generate or rotate an encrypted MCP bearer token           |
| `/sys:git:prepare`    | Pre-push hygiene: secret scan, artifact cleanup, .gitignore audit |

---

## Detailed Usage

### `/dash:studio:create`

Build a Dashboard Studio dashboard from a text description.

```
/dash:studio:create KPI dashboard showing web traffic metrics from access_combined
/dash:studio:create --app Operations --name security-overview failed logins and auth activity
/dash:studio:create --theme themes/ocean-breeze.json monitoring dashboard for _internal
```

**What happens:**

1. Discovers available data by querying Splunk via MCP (checks `instance/` cache first)
2. Runs an interactive planning phase — asks clarifying questions about panels, filters, tabs, and thresholds
3. Saves the plan as a versioned markdown file for reproducibility
4. **Builder** — constructs data sources, visualizations, inputs, and layout with `#000000` color placeholders
5. **Optimizer** — consolidates duplicate searches into base+chain patterns, removes orphans, renames IDs
6. **Viz Tuner** — classifies each panel's intent and applies all visualization options
7. **Theme Builder** — applies the selected color theme with semantic awareness
8. Validates the output and presents two files: `.json` (source editor) and `.xml` (deployment)

**Options:** `--app`, `--name`, `--theme`, `--layout` (grid/absolute), `--skip-planning`

### `/dash:studio:update`

Modify an existing dashboard — add panels, change queries, swap themes, fix inputs.

```
/dash:studio:update projects/Operations/dashboards/splunk-usage-stats-v3.json
/dash:studio:update --plan projects/Operations/plans/update_splunk-usage-stats_2026-03-24.md
```

Supports loading a saved update plan or running an interactive session. Saves the update plan for reproducibility.

### `/dash:studio:optimize`

Restructure data sources for efficiency without changing what the dashboard displays.

```
/dash:studio:optimize projects/search/dashboards/splunk-health-monitor.json
```

### `/dash:studio:theme`

Browse, apply, or create color themes.

```
/dash:studio:theme                               # Browse available themes
/dash:studio:theme "Splunk Slate" my-dashboard   # Apply a specific theme
/dash:studio:theme create "My Custom Theme"      # Create a new theme interactively
```

### `/dash:studio:validate`

Run structural validation, optionally testing against the live Splunk REST API.

```
/dash:studio:validate projects/search/dashboards/my-dashboard.json
/dash:studio:validate projects/search/dashboards/my-dashboard.json --live
```

### `/dash:studio:fix`

Diagnose and fix dashboard issues. Entry point for the self-learning feedback loop.

```
/dash:studio:fix All panels show "Error in where command" in projects/search/dashboards/my-dashboard.json
/dash:studio:fix the pie chart on the Searches tab is empty
```

**The fix workflow:**

1. Reads the dashboard and categorizes the issue (SPL, structural, visual, input)
2. Tests failing queries via MCP to reproduce the problem
3. Identifies the root cause and presents it before making changes
4. Applies a surgical fix — only what's needed, no drive-by refactoring
5. Validates and redeploys
6. Documents the lesson in the relevant agent file so the same mistake never recurs

### `/dash:studio:deploy`

Deploy with a validation gate — the dashboard must pass validation before it reaches Splunk.

```
/dash:studio:deploy projects/search/dashboards/splunk-health-monitor.json
```

Supports REST API deployment, filesystem copy + reload, and creating new Splunk apps on the fly.

### `/dash:studio:pull`

Pull a deployed dashboard from Splunk back to local files.

```
/dash:studio:pull Operations splunk-usage-stats
```

Extracts JSON from the deployed XML, formats it, and saves both `.json` and `.xml` files locally.

### `/sys:mcp:token`

Generate a new encrypted MCP bearer token and update `.mcp.json` without touching the Splunk UI.

```
/sys:mcp:token                          # 30-day token for admin, updates .mcp.json
/sys:mcp:token --user admin --expires +90d
/sys:mcp:token --rotate-keys            # rotate RSA keys first, then mint
/sys:mcp:token --no-update --show       # generate and print only
```

Calls the `Splunk_MCP_Server` REST endpoint directly. Requires `SPLUNK_USERNAME` and `SPLUNK_PASSWORD` environment variables.

### `/sys:git:prepare`

Pre-push hygiene. Scans the repository for secrets and artifacts before committing.

```
/sys:git:prepare            # dry run — report only
/sys:git:prepare --fix      # remove artifacts, append missing .gitignore entries
```

**Four phases:**

1. **Secret scan** — scans all tracked files for: credential patterns in URLs, assigned passwords/secrets, base64-encoded literals, IPv4 addresses, long token-like strings near `key`/`token`/`secret` keywords. Skips binary files and gitignored paths.
2. **Artifact cleanup** — reports (or removes with `--fix`): `instance/`, `.firecrawl/`, `__pycache__/`, `*.pyc`
3. **`.gitignore` audit** — verifies that `instance/`, `.firecrawl/`, `__pycache__/`, `*.pyc`, `.env`, `*.key`, `*.pem`, `.mcp.json` are all covered
4. **Git status** — branch, staged/unstaged counts, recent commits

---

## ML Analytics Suite

```
    Alert fires ──► Splunk_Ninja ──► Agent Gateway ──► Module Agent ──► Findings → Splunk
                                              │
                                         Hook Router
                                     ┌───┬───┬───┬───┐
                                   drift qual model es feedback
```

---

### ML commands

| Command | Purpose |
| ------- | ------- |
| `/ml:gateway:start` | Start the Agent Gateway Docker container |
| `/ml:gateway:status` | Check gateway health, registered modules, active tasks |
| `/ml:drift:watch` | Put a saved search under continuous drift monitoring |
| `/ml:drift:status` | Show all active drift monitors and recent findings |
| `/ml:drift:report` | Generate an ad-hoc drift report on demand |
| `/ml:quality:check` | Run an ad-hoc data quality check on an index+sourcetype |
| `/ml:quality:status` | Show quality monitors and recent quality findings |
| `/ml:model:train` | Interactive ML model training session |
| `/ml:model:list` | List all registered ML models with status and accuracy |
| `/ml:model:score` | Score data against a trained model |
| `/ml:es:enrich` | Enrich a notable event with ML context and risk scoring |
| `/ml:es:baseline` | Build or view the behavioral baseline for an entity |
| `/ml:feedback:review` | Review cross-module findings and execute feedback actions |

---

### Detailed Usage

### `/ml:gateway:start`

Start the Agent Gateway Docker container. Checks Docker availability, builds from Dockerfile if needed, waits for health check.

```
/ml:gateway:start
```

### `/ml:gateway:status`

Check gateway health and show module status, active tasks, and recent completions.

```
/ml:gateway:status
```

### `/ml:drift:watch`

Configure drift monitoring for a Splunk saved search. Validates the search exists, asks which fields to focus on, creates a watch configuration in KV Store, and builds an initial baseline.

```
/ml:drift:watch "Auth Failure Trend"
/ml:drift:watch "Error Rate by Host" --fields src,status,component
```

### `/ml:drift:status`

Show all active drift monitors and recent findings.

```
/ml:drift:status
/ml:drift:status --severity high
```

### `/ml:drift:report`

Generate an ad-hoc drift report for a search or report ID.

```
/ml:drift:report auth_failure_trend
/ml:drift:report "index=_audit action=login status=failure | stats count by src, user"
```

### `/ml:quality:check`

Run an ad-hoc data quality check on a specific index and sourcetype.

```
/ml:quality:check _internal splunkd
/ml:quality:check main access_combined
```

### `/ml:quality:status`

Show all active quality monitors and recent quality findings.

```
/ml:quality:status
```

### `/ml:model:train`

Interactive ML model training session. Asks what to predict, which data source, and which model type.

```
/ml:model:train predict auth failures using _audit data
/ml:model:train cluster user behavior from authentication logs
```

### `/ml:model:list`

List all registered ML models.

```
/ml:model:list
/ml:model:list --status active
```

### `/ml:model:score`

Score data against a trained model.

```
/ml:model:score auth_anomaly "index=_audit action=login | stats count by user, src"
```

### `/ml:es:enrich`

Enrich a specific notable event with ML context — risk score, baseline deviation, recommended urgency.

```
/ml:es:enrich <notable_event_id>
```

### `/ml:es:baseline`

Build or view the behavioral baseline for a user, host, or IP.

```
/ml:es:baseline user admin
/ml:es:baseline host splunk-sh01
/ml:es:baseline ip 10.0.3.15
```

### `/ml:feedback:review`

Trigger a review of recent findings across all modules. Displays correlated findings and recommended actions for approval.

```
/ml:feedback:review
/ml:feedback:review --time-range -4h --severity high
```

---

← [README](../README.md) · [Agents](agents.md) · [Themes & Templates](themes.md) · [Setup & Deployment](setup.md)
