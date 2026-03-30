Configure drift monitoring for a Splunk saved search: $ARGUMENTS

## Parse Arguments

- **saved_search_name** (required): Name of the Splunk saved search to monitor for drift
- **--fields** (optional): Comma-separated list of fields to focus on (default: all fields)
- **--threshold** (optional): Drift score threshold to trigger an alert (default: 0.3)
- **--interval** (optional): Cron schedule for the monitor (default: `*/15 * * * *`)

If no saved search name is provided, ask the user which saved search to monitor.

Examples:
- `/ml:drift:watch my_error_rate_search`
- `/ml:drift:watch web_transactions --fields status,response_time,host`
- `/ml:drift:watch index_lag_monitor --threshold 0.5 --interval "0 * * * *"`

## Steps

### Step 1: Validate the Saved Search Exists

Use `mcp__splunk__splunk_get_knowledge_objects` with `type: "saved_searches"` to list saved searches.

Search the results for an entry whose name matches the argument exactly (case-insensitive). If not found, tell the user and stop:
```
Error: Saved search "<NAME>" not found on this Splunk instance.

Available saved searches (first 20):
<list top 20 names>

Run again with a valid name.
```

If found, extract the saved search's SPL query from the `search` field in the entry content. Display it to the user:
```
Found saved search: <NAME>
SPL: <QUERY>
```

### Step 2: Run the Search and Inspect Available Fields

Run the saved search via MCP to discover what fields it returns:

```spl
<SEARCH_QUERY> | head 100 | fieldsummary | table field count distinct_count
```

Use `mcp__splunk__splunk_run_query` with `earliest_time: "-1h"`.

If the query returns no results, warn the user and ask whether to proceed anyway or use a wider time window.

### Step 3: Select Fields to Monitor

If `--fields` was specified, validate that each field exists in the fieldsummary results. Warn about any fields not found.

If no `--fields` was specified, present the discovered fields to the user and ask which to monitor:

Use the AskUserQuestion tool:
```
The saved search returns these fields. Which would you like to monitor for drift?

<TABLE of field, count, distinct_count from fieldsummary>

Options:
1. All fields (monitor everything)
2. Specify fields manually
3. Auto-select: numeric and high-cardinality categorical fields only

Enter your choice:
```

For option 3 (auto-select), include fields where `distinct_count > 5` (categorical) or where the values appear numeric.

### Step 4: Create the Baseline

Run the full saved search to capture an initial data snapshot for the baseline profile:

```spl
<SEARCH_QUERY>
```

Use `mcp__splunk__splunk_run_query` with `earliest_time: "-24h"` and `latest_time: "now"`.

If results are returned, compute summary stats for the selected fields:
- For each field: count of non-null values, count of distinct values, top 10 values by frequency
- Record the total result count as `baseline_event_count`
- Record the current timestamp as `baseline_timestamp`

### Step 5: Write Watch Configuration to KV Store

Use `mcp__splunk__splunk_run_query` to write the watch config to KV Store via the REST API. Run this SPL:

```spl
| makeresults
| eval report_id=md5("<SAVED_SEARCH_NAME>" . now())
| eval saved_search_name="<SAVED_SEARCH_NAME>"
| eval monitored_fields="<COMMA_SEPARATED_FIELDS>"
| eval drift_threshold=<THRESHOLD>
| eval cron_schedule="<INTERVAL>"
| eval baseline_timestamp=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| eval baseline_event_count=<BASELINE_COUNT>
| eval status="active"
| eval created_by="claude-code"
| outputlookup ninja_ml_watch_config append=true
```

Capture the generated `report_id` from the output — this is the watch config's unique identifier.

### Step 6: Store Baseline Profile

Write baseline field profiles to KV Store:

```spl
| makeresults
| eval report_id="<REPORT_ID>"
| eval baseline_data="<JSON_SERIALIZED_FIELD_PROFILES>"
| eval created_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| outputlookup ninja_ml_baseline_profiles append=true
```

### Step 7: Enable Alert Action on the Saved Search

Construct the alert action payload to attach the drift detection alert to the saved search. Use a Bash call to the Splunk REST API:

```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  "https://localhost:8089/servicesNS/nobody/search/saved/searches/<SAVED_SEARCH_NAME>" \
  -d "alert.track=1" \
  -d "alert_type=always" \
  -d "actions=ninja_ml_drift" \
  -d "action.ninja_ml_drift.param.report_id=<REPORT_ID>" \
  -d "action.ninja_ml_drift.param.gateway_url=https://localhost:8443"
```

If the API call fails, report the error and note that drift monitoring is configured in KV Store but the alert action was not attached — the user can manually attach it.

### Step 8: Present Results

Display a summary:

```
Drift monitor configured successfully.

Report ID:      <REPORT_ID>
Saved search:   <SAVED_SEARCH_NAME>
Fields:         <FIELD_LIST>
Threshold:      <THRESHOLD>
Schedule:       <INTERVAL>
Baseline:       <BASELINE_EVENT_COUNT> events from last 24h (<BASELINE_TIMESTAMP>)
Alert action:   <attached | not attached — see above>

Next steps:
- Check status:   /ml:drift:status
- Ad-hoc report:  /ml:drift:report <REPORT_ID>
- Gateway health: /ml:gateway:status
```
