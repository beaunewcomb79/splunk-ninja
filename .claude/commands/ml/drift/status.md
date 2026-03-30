Show status of all drift monitors and recent findings: $ARGUMENTS

## Parse Arguments

- **--watch <report_id>** (optional): Show detailed status for a single monitor
- **--limit <n>** (optional): Number of recent findings to show (default: 20)
- **--since <time>** (optional): Show findings since this time expression (default: `-24h`)

Examples:
- `/ml:drift:status`
- `/ml:drift:status --watch abc123def456`
- `/ml:drift:status --limit 50 --since -7d`

## Steps

### Step 1: Read Active Watch Configs from KV Store

Use `mcp__splunk__splunk_run_query` to list all configured monitors:

```spl
| inputlookup ninja_ml_watch_config
| eval age=now()-strptime(baseline_timestamp, "%Y-%m-%dT%H:%M:%S")
| eval baseline_age=case(age<3600, round(age/60,0)." min", age<86400, round(age/3600,1)." hr", true(), round(age/86400,1)." days")
| table report_id, saved_search_name, monitored_fields, drift_threshold, cron_schedule, status, baseline_event_count, baseline_age, created_by
| sort -baseline_timestamp
```

If no rows returned, tell the user:
```
No drift monitors configured yet.

To set one up: /ml:drift:watch <saved_search_name>
```
and stop.

If `--watch <report_id>` was specified, filter the results to that single report_id and skip to Step 4.

### Step 2: Read Recent Findings from KV Store

Use `mcp__splunk__splunk_run_query` to fetch recent drift findings:

```spl
| inputlookup ninja_ml_findings
| where detected_at >= relative_time(now(), "<SINCE>")
| eval severity=case(drift_score>=0.7, "HIGH", drift_score>=0.4, "MEDIUM", true(), "LOW")
| stats count as finding_count, max(drift_score) as max_score, values(drifted_fields) as fields by report_id
| sort -max_score
```

Replace `<SINCE>` with the `--since` value (default `-24h`).

### Step 3: Check Gateway Health

Run a Bash call to check if the agent gateway is reachable:

```bash
curl -sk --max-time 5 https://localhost:8443/health 2>&1 || echo "UNREACHABLE"
```

Parse the JSON response. Extract:
- `status` field (`ok`, `degraded`, `error`)
- `modules` array — list each module name and its status
- `uptime_seconds` if present

If the response is `UNREACHABLE` or times out, show:
```
Gateway: OFFLINE (not reachable at https://localhost:8443)
Start it with: /ml:gateway:start
```

### Step 4: Display Summary Table

Format the output as a dashboard in the terminal:

```
=== Drift Monitor Status ===
Gateway: <OK | OFFLINE | DEGRADED>   Modules: <drift_detection: ok | ...>

Active Monitors (<N> configured):

┌──────────────────────────┬──────────────────────────┬──────────────┬──────────┬─────────────────────┐
│ Report ID                │ Saved Search             │ Fields       │ Threshold│ Baseline Age        │
├──────────────────────────┼──────────────────────────┼──────────────┼──────────┼─────────────────────┤
│ <id>                     │ <saved_search_name>      │ <fields...>  │ 0.30     │ 2.3 hr              │
│ <id>                     │ <saved_search_name>      │ all          │ 0.50     │ 1 days              │
└──────────────────────────┴──────────────────────────┴──────────────┴──────────┴─────────────────────┘

Recent Findings (last <SINCE>, up to <LIMIT>):

┌──────────────────────────┬──────────────────────────┬──────────┬──────────┬─────────┐
│ Report ID                │ Saved Search             │ Severity │ Max Score│ Fields  │
├──────────────────────────┼──────────────────────────┼──────────┼──────────┼─────────┤
│ <id>                     │ <saved_search_name>      │ HIGH     │ 0.82     │ status  │
│ <id>                     │ <saved_search_name>      │ MEDIUM   │ 0.44     │ host    │
└──────────────────────────┴──────────────────────────┴──────────┴──────────┴─────────┘

Next steps:
- Detailed report:  /ml:drift:report <report_id>
- Add new monitor:  /ml:drift:watch <saved_search_name>
- Gateway details:  /ml:gateway:status
```

If `--watch <report_id>` was specified, show detailed info for that monitor after the summary:

```
=== Monitor Detail: <REPORT_ID> ===
Saved search:   <NAME>
SPL query:      <QUERY> (from saved search)
Fields:         <FIELD_LIST>
Threshold:      <VALUE>
Schedule:       <CRON>
Status:         <STATUS>
Baseline:       <COUNT> events, captured <AGE>
Created by:     <CREATED_BY>

Findings for this monitor (last <SINCE>):
<TABLE of findings: detected_at, drift_score, drifted_fields, severity>
```
