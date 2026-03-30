Generate an ad-hoc drift report for a search or report ID: $ARGUMENTS

## Parse Arguments

- **search_or_report_id** (required): Either a `report_id` from a configured watch (UUID-like string), or an SPL query string, or a saved search name prefixed with `saved:`.
- **--fields** (optional): Comma-separated list of fields to analyze for drift (default: all)
- **--baseline-window** (optional): Time range for the baseline snapshot (default: `-24h`)
- **--compare-window** (optional): Time range for the current snapshot to compare against baseline (default: `-1h`)

If no argument is provided, ask the user:
```
Provide one of:
1. A report_id from an existing watch (from /ml:drift:status)
2. An SPL query (e.g., index=main | stats count by host)
3. A saved search name prefixed with saved: (e.g., saved:my_error_rate_search)
```

Examples:
- `/ml:drift:report abc123def456`
- `/ml:drift:report "index=web_logs | stats count by status, host"`
- `/ml:drift:report saved:my_error_rate_search`
- `/ml:drift:report abc123 --baseline-window -7d --compare-window -30m`

## Steps

### Step 1: Resolve the Input

**If the argument looks like a report_id** (alphanumeric, 16+ chars, no spaces or SPL keywords):

Read the watch config from KV Store:
```spl
| inputlookup ninja_ml_watch_config
| where report_id="<ARGUMENT>"
```

If not found, tell the user:
```
Error: report_id "<ARGUMENT>" not found in ninja_ml_watch_config.

Check active monitors with: /ml:drift:status
```
and stop.

Extract the `saved_search_name` and `monitored_fields` from the config. Then look up the actual SPL for the saved search via `mcp__splunk__splunk_get_knowledge_objects` with `type: "saved_searches"`.

**If the argument starts with `saved:`**:

Strip the `saved:` prefix and look up the saved search via `mcp__splunk__splunk_get_knowledge_objects` with `type: "saved_searches"`. Extract the SPL.

**If the argument appears to be inline SPL** (contains spaces, `index=`, `|`, or other SPL keywords):

Use the argument directly as the SPL query.

### Step 2: Collect Baseline Snapshot

Run the resolved SPL query over the baseline window:

```spl
<SPL_QUERY>
```

Use `mcp__splunk__splunk_run_query` with `earliest_time: "<BASELINE_WINDOW>"` and `latest_time: "now"`.

Capture:
- Total event count
- Field summary: for each field, count of values, distinct count, top 10 values
- Run timestamp

If the query returns no results, warn the user and ask whether to continue with an empty baseline or widen the time window.

### Step 3: Collect Current Snapshot

Run the same SPL query over the compare window:

```spl
<SPL_QUERY>
```

Use `mcp__splunk__splunk_run_query` with `earliest_time: "<COMPARE_WINDOW>"` and `latest_time: "now"`.

Capture the same stats as Step 2.

### Step 4: Send to Gateway for Analysis

POST the baseline and current snapshots to the gateway:

```bash
curl -sk -X POST https://localhost:8443/hooks/drift \
  -H "Content-Type: application/json" \
  -d '{
    "report_id": "<REPORT_ID_OR_GENERATED_UUID>",
    "query": "<SPL_QUERY_ESCAPED>",
    "fields": "<FIELDS_LIST_OR_null>",
    "baseline": {
      "events": <BASELINE_COUNT>,
      "window": "<BASELINE_WINDOW>",
      "field_profiles": <BASELINE_FIELD_JSON>
    },
    "current": {
      "events": <CURRENT_COUNT>,
      "window": "<COMPARE_WINDOW>",
      "field_profiles": <CURRENT_FIELD_JSON>
    }
  }'
```

If the gateway is unreachable (connection refused, timeout, non-2xx):
- Warn: "Gateway not reachable at https://localhost:8443. Start it with /ml:gateway:start"
- Offer to perform a basic local diff using the two snapshots and display findings inline without the gateway

Capture the `task_id` from the gateway response.

### Step 5: Wait for Task Completion

Poll the gateway for task status:

```bash
curl -sk https://localhost:8443/tasks/<TASK_ID>
```

Poll every 3 seconds, up to 60 seconds total. Show a progress indicator:
```
Analyzing drift... [task_id: <TASK_ID>]
```

If the task does not complete within 60 seconds, report the task_id and suggest checking back manually.

### Step 6: Store Findings in KV Store

If a report_id exists (from an active watch config), write the findings back to KV Store:

```spl
| makeresults
| eval report_id="<REPORT_ID>"
| eval detected_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| eval drift_score=<DRIFT_SCORE>
| eval drifted_fields="<DRIFTED_FIELDS>"
| eval baseline_window="<BASELINE_WINDOW>"
| eval compare_window="<COMPARE_WINDOW>"
| eval task_id="<TASK_ID>"
| outputlookup ninja_ml_findings append=true
```

### Step 7: Display Findings

Format and display the drift analysis results:

```
=== Drift Report ===
Report ID:    <REPORT_ID>
Query:        <SPL_QUERY (truncated at 80 chars)>
Baseline:     <BASELINE_COUNT> events (<BASELINE_WINDOW> to now)
Current:      <CURRENT_COUNT> events (<COMPARE_WINDOW> to now)
Overall:      drift_score=<SCORE> (<HIGH | MEDIUM | LOW | NONE>)
Task ID:      <TASK_ID>

Field-Level Drift:
┌──────────────┬────────────┬─────────────┬────────────┬──────────────────────────────┐
│ Field        │ Type       │ Score       │ Severity   │ Summary                      │
├──────────────┼────────────┼─────────────┼────────────┼──────────────────────────────┤
│ status       │ categorical│ 0.82        │ HIGH       │ New value "503" appeared      │
│ response_time│ numeric    │ 0.44        │ MEDIUM     │ Mean shifted +38%            │
│ host         │ categorical│ 0.12        │ LOW        │ Minor distribution shift     │
└──────────────┴────────────┴─────────────┴────────────┴──────────────────────────────┘

<If any HIGH severity findings:>
Recommendation: Investigate these changes immediately.
  - status: 503 errors are new — check upstream service health
  - response_time: Latency increase may indicate resource pressure

Next steps:
- View all monitors:   /ml:drift:status
- Watch this search:   /ml:drift:watch <SAVED_SEARCH_NAME>
- Gateway details:     /ml:gateway:status
```

If no drift was detected:
```
No significant drift detected (max score: <SCORE>).
All monitored fields are within expected distribution bounds.
```
