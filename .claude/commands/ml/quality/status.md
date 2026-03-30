Show all active quality monitors and recent quality findings: $ARGUMENTS

## Parse Arguments

- **--limit <n>** (optional): Number of recent findings to show (default: 20)
- **--since <time>** (optional): Show findings since this time expression (default: `-24h`)
- **--severity <level>** (optional): Filter findings by minimum severity (low/medium/high/critical)

Examples:
- `/ml:quality:status`
- `/ml:quality:status --since -7d --severity high`
- `/ml:quality:status --limit 50`

## Steps

### Step 1: Read Active Quality Monitors from KV Store

Use `mcp__splunk__splunk_run_query` to list all configured quality monitors:

```spl
| inputlookup ninja_ml_watch_config
| where module="data_quality" OR isnull(module)
| eval age=now()-strptime(baseline_timestamp, "%Y-%m-%dT%H:%M:%S")
| eval baseline_age=case(age<3600, round(age/60,0)." min", age<86400, round(age/3600,1)." hr", true(), round(age/86400,1)." days")
| table index, sourcetype, saved_search_name, monitored_fields, cron_schedule, status, baseline_event_count, baseline_age, created_by
| sort -baseline_timestamp
```

Also read quality baselines to show coverage:

```spl
| inputlookup ninja_ml_quality_baselines
| stats count as baseline_count, max(created_at) as latest_baseline by index, sourcetype
```

If no monitors are configured, note it but continue to show recent findings.

### Step 2: Read Recent Quality Findings from KV Store

Use `mcp__splunk__splunk_run_query` to fetch recent findings for the `data_quality` module:

```spl
| inputlookup ninja_ml_findings
| where module="data_quality"
| where detected_at >= relative_time(now(), "<SINCE>")
<IF --severity FILTER>| where severity="<LEVEL>" OR severity="critical" OR (severity="high" AND "<LEVEL>"!="critical")</IF>
| table finding_id, index, sourcetype, severity, new_fields, missing_fields, current_field_count, has_baseline, detected_at, check_type
| sort -detected_at
| head <LIMIT>
```

Replace `<SINCE>` with the `--since` value (default `-24h`) and `<LIMIT>` with the `--limit` value (default `20`).

### Step 3: Compute Severity Distribution

From the findings result, compute:
- Total findings in the time window
- Count by severity: critical / high / medium / low / info
- Most affected index+sourcetype combinations

### Step 4: Check Gateway Health

Run a Bash call to check if the agent gateway is reachable:

```bash
curl -sk --max-time 5 https://localhost:8443/health 2>&1 || echo "UNREACHABLE"
```

Parse the JSON response for `status` and the `data_quality` module status specifically. If `UNREACHABLE`, note gateway is offline.

### Step 5: Display Summary

Format and display the full quality status:

```
=== Data Quality Monitor Status ===
Gateway: <OK | OFFLINE | DEGRADED>   Module: data_quality: <ok | error | unknown>

Active Monitors (<N> configured):
┌──────────────────────┬──────────────────────┬──────────────┬─────────────────────┐
│ Index                │ Sourcetype           │ Schedule     │ Baseline Age        │
├──────────────────────┼──────────────────────┬──────────────┼─────────────────────┤
│ <index>              │ <sourcetype>         │ 0 */6 * * *  │ 3.2 hr              │
│ <index>              │ <sourcetype>         │ 0 */6 * * *  │ 1 days              │
└──────────────────────┴──────────────────────┴──────────────┴─────────────────────┘

Severity Distribution (last <SINCE>):
  CRITICAL: <N>   HIGH: <N>   MEDIUM: <N>   LOW: <N>   INFO: <N>   TOTAL: <N>

Recent Findings (<SINCE>, up to <LIMIT>):
┌────────────────────────┬──────────────────────┬──────────┬──────────────────────────────────────┬─────────────────────┐
│ Index                  │ Sourcetype           │ Severity │ Summary                              │ Detected At         │
├────────────────────────┼──────────────────────┼──────────┼──────────────────────────────────────┼─────────────────────┤
│ <index>                │ <sourcetype>         │ HIGH     │ 2 missing fields, 1 new field        │ 2026-03-29 04:00:12 │
│ <index>                │ <sourcetype>         │ MEDIUM   │ Field count dropped 25%              │ 2026-03-28 22:15:05 │
└────────────────────────┴──────────────────────┴──────────┴──────────────────────────────────────┴─────────────────────┘

Next steps:
- Ad-hoc check:   /ml:quality:check <index> <sourcetype>
- Gateway health: /ml:gateway:status
```

If no findings exist in the time window:
```
No quality findings in the last <SINCE>.
Run /ml:quality:check <index> <sourcetype> to perform an ad-hoc check.
```
