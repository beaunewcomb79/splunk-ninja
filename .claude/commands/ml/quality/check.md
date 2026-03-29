Run an ad-hoc data quality check on a specific index and sourcetype: $ARGUMENTS

## Parse Arguments

- **index** (required): Splunk index to check (e.g., `_internal`, `main`, `security`)
- **sourcetype** (required): Sourcetype within the index to check (e.g., `splunkd`, `syslog`)

If either argument is missing, ask the user:
```
Error: Both index and sourcetype are required.

Usage: /ml:quality:check <index> <sourcetype>

Example:
- /ml:quality:check _internal splunkd
- /ml:quality:check main access_combined
```
and stop.

Examples:
- `/ml:quality:check _internal splunkd`
- `/ml:quality:check main access_combined`
- `/ml:quality:check security pan:traffic`

## Steps

### Step 1: Pull Sample Events and Profile Schema

Use `mcp__splunk__splunk_run_query` to sample the index+sourcetype and profile the schema:

```spl
index=<INDEX> sourcetype=<SOURCETYPE> | head 10000 | fieldsummary | where count > 10 | table field count distinct_count values
```

Use `earliest_time: "-6h"` and `latest_time: "now"`.

If no results are returned, try a wider window (`-24h`). If still no results, tell the user:
```
No events found for index=<INDEX> sourcetype=<SOURCETYPE> in the last 24 hours.
Verify the index and sourcetype names are correct.
```
and stop.

Capture the field list, counts, and distinct counts as the **current profile**.

### Step 2: Check for an Existing Baseline

Use `mcp__splunk__splunk_run_query` to look up any stored baseline for this index+sourcetype combination:

```spl
| inputlookup ninja_ml_quality_baselines
| where index="<INDEX>" AND sourcetype="<SOURCETYPE>"
| sort -created_at
| head 1
```

If a baseline exists, extract:
- `baseline_fields` — the field list from the baseline capture
- `baseline_event_count` — event count at baseline time
- `created_at` — when the baseline was captured
- `baseline_id` — unique identifier

Set `has_baseline=true`. If no baseline exists, set `has_baseline=false`.

### Step 3: Compare Against Baseline (if available)

If `has_baseline=true`, perform these comparisons:

**New fields** (present now, absent in baseline):
- Fields in current profile but not in baseline_fields

**Missing fields** (in baseline, absent now):
- Fields in baseline but not in current profile

**Count anomalies** (significant change in event count):
- If current sample count differs from `baseline_event_count` by more than 20%, flag it

Classify each finding by severity:
- `critical` — a field that was in >80% of events is now missing
- `high` — a field that was in >50% of events is now missing, or a new unexpected field with very high coverage
- `medium` — moderate field count change or new fields with moderate coverage
- `low` — minor additions or removals

If `has_baseline=false`:
- Set severity=`info` for all fields
- Note that no comparison is possible; this run will establish the first baseline

### Step 4: POST Results to Gateway

Use a Bash call to POST the quality check results to the gateway:

```bash
curl -sk -X POST https://localhost:8443/hooks/quality \
  -H "Content-Type: application/json" \
  -d '{
    "index": "<INDEX>",
    "sourcetype": "<SOURCETYPE>",
    "module": "data_quality",
    "check_type": "ad_hoc",
    "current_field_count": <CURRENT_FIELD_COUNT>,
    "has_baseline": <HAS_BASELINE>,
    "new_fields": [<NEW_FIELDS_JSON>],
    "missing_fields": [<MISSING_FIELDS_JSON>],
    "severity": "<HIGHEST_SEVERITY>",
    "timestamp": "<ISO_TIMESTAMP>"
  }' 2>&1
```

If the gateway is unreachable, continue and note it in the output — the findings are still valuable offline.

### Step 5: Store Finding to KV Store

Use `mcp__splunk__splunk_run_query` to persist the finding:

```spl
| makeresults
| eval finding_id=md5("<INDEX><SOURCETYPE>".now())
| eval module="data_quality"
| eval index="<INDEX>"
| eval sourcetype="<SOURCETYPE>"
| eval severity="<HIGHEST_SEVERITY>"
| eval new_fields="<COMMA_SEPARATED_NEW_FIELDS>"
| eval missing_fields="<COMMA_SEPARATED_MISSING_FIELDS>"
| eval current_field_count=<CURRENT_FIELD_COUNT>
| eval has_baseline=<HAS_BASELINE>
| eval detected_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| eval check_type="ad_hoc"
| outputlookup ninja_ml_findings append=true
```

### Step 6: Update Baseline (if no existing baseline or user confirms refresh)

If `has_baseline=false`, automatically write a new baseline. If `has_baseline=true` and severity >= `high`, ask the user whether to refresh the baseline.

To write a baseline:

```spl
| makeresults
| eval baseline_id=md5("<INDEX><SOURCETYPE>".now())
| eval index="<INDEX>"
| eval sourcetype="<SOURCETYPE>"
| eval baseline_fields="<COMMA_SEPARATED_FIELD_LIST>"
| eval baseline_event_count=<CURRENT_FIELD_COUNT>
| eval created_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| eval created_by="claude-code"
| outputlookup ninja_ml_quality_baselines append=true
```

### Step 7: Display Findings

Format and display the quality check results:

```
=== Data Quality Check: index=<INDEX> sourcetype=<SOURCETYPE> ===
Sampled:   <SAMPLE_COUNT> events from last 6h
Fields:    <CURRENT_FIELD_COUNT> fields with count > 10
Baseline:  <"Compared against baseline from <DATE>" | "No baseline — first run establishes baseline">
Gateway:   <"Results posted" | "OFFLINE — findings saved locally only">

Schema Profile:
┌────────────────────────┬────────┬─────────────────┐
│ Field                  │ Count  │ Distinct Values  │
├────────────────────────┼────────┼─────────────────┤
│ <field>                │ <n>    │ <n>              │
│ ...                    │ ...    │ ...              │
└────────────────────────┴────────┴─────────────────┘

Findings:
<If no issues>
  No anomalies detected. Schema matches baseline.

<If issues found>
  SEVERITY    FIELD              DESCRIPTION
  --------    -----              -----------
  CRITICAL    <field>            Field missing: was in 95% of baseline events
  HIGH        <field>            New field with 80% coverage — unexpected
  MEDIUM      <field>            Field count dropped 35% vs baseline
  ...

Overall Severity: <CRITICAL | HIGH | MEDIUM | LOW | INFO>
Finding ID:       <FINDING_ID>

Next steps:
- Check all quality monitors:  /ml:quality:status
- View gateway health:         /ml:gateway:status
```
