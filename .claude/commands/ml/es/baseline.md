Build or view the behavioral baseline for a user, host, or IP: $ARGUMENTS

## Parse Arguments

- **entity_type** (required): Type of entity — `user`, `host`, or `ip`
- **entity** (required): The entity value (e.g., `bob`, `web-server-01`, `10.0.0.55`)

If either argument is missing, ask the user:
```
Error: Both entity_type and entity are required.

Usage: /ml:es:baseline <entity_type> <entity>

Examples:
- /ml:es:baseline user bob
- /ml:es:baseline host web-server-01
- /ml:es:baseline ip 10.0.0.55
```
and stop.

Valid entity types are `user`, `host`, and `ip`. If an invalid type is provided, show the error above.

Examples:
- `/ml:es:baseline user bob`
- `/ml:es:baseline host web-server-01`
- `/ml:es:baseline ip 10.0.0.55`

## Steps

### Step 1: Check for Existing Baseline

Use `mcp__splunk__splunk_run_query` to look up any existing baseline for this entity:

```spl
| inputlookup ninja_ml_entity_baselines
| where entity_type="<ENTITY_TYPE>" AND entity="<ENTITY>"
| sort -created_at
| head 1
```

If found, extract:
- `baseline_id`
- `created_at` — when the baseline was built
- `dimensions` — JSON or comma-separated list of behavioral dimensions tracked
- `sample_count` — number of events used to build the baseline
- `status` — `active`, `stale`, `building`

Set `has_baseline=true`. If not found, set `has_baseline=false`.

### Step 2: Gather Current Behavioral Data

Pull current behavioral signals for the entity. The query depends on entity type:

**For `user`:**
```spl
index=_audit sourcetype=audittrail user="<ENTITY>" earliest=-30d | stats count as total_events, dc(src) as unique_sources, dc(app) as unique_apps, values(action) as actions, first(_time) as first_seen, last(_time) as last_seen by user | head 1
```

Also pull authentication patterns:
```spl
index=_audit action=login user="<ENTITY>" earliest=-30d | timechart span=1d count as login_count | stats avg(login_count) as avg_daily_logins, stdev(login_count) as stdev_daily_logins, max(login_count) as max_daily_logins
```

**For `host`:**
```spl
index=_internal host="<ENTITY>" earliest=-30d | stats count as total_events, dc(sourcetype) as unique_sourcetypes, values(sourcetype) as sourcetypes, first(_time) as first_seen, last(_time) as last_seen by host | head 1
```

**For `ip`:**
```spl
index=_audit src="<ENTITY>" earliest=-30d | stats count as total_events, dc(user) as unique_users, dc(action) as unique_actions, values(action) as actions, first(_time) as first_seen, last(_time) as last_seen by src | head 1
```

Capture the behavioral dimensions from the query results.

### Step 3: POST to Gateway to Build/Update Baseline

Use a Bash call to submit the behavioral data to the gateway:

```bash
curl -sk -X POST https://localhost:8443/hooks/es \
  -H "Content-Type: application/json" \
  -d '{
    "operation": "build_baseline",
    "entity_type": "<ENTITY_TYPE>",
    "entity": "<ENTITY>",
    "module": "es",
    "behavioral_data": <JSON_ENCODED_BEHAVIORAL_DATA>,
    "has_existing_baseline": <HAS_BASELINE>,
    "requested_by": "claude-code"
  }' 2>&1
```

Capture the response. Extract:
- `baseline_id` — identifier for the new baseline
- `dimensions` — list of behavioral dimensions computed
- `risk_level` — overall risk assessment: `low`, `medium`, `high`, `critical`
- `dimension_scores` — per-dimension scores and normal ranges

If the gateway is unreachable, continue with local data and note partial results.

### Step 4: Store Baseline to KV Store

Use `mcp__splunk__splunk_run_query` to persist the baseline:

```spl
| makeresults
| eval baseline_id="<BASELINE_ID>"
| eval entity_type="<ENTITY_TYPE>"
| eval entity="<ENTITY>"
| eval dimensions="<COMMA_SEPARATED_DIMENSIONS>"
| eval risk_level="<RISK_LEVEL>"
| eval sample_count=<SAMPLE_COUNT>
| eval status="active"
| eval created_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| eval created_by="claude-code"
| outputlookup ninja_ml_entity_baselines append=true
```

### Step 5: Display Baseline Results

```
=== Behavioral Baseline: <ENTITY_TYPE>=<ENTITY> ===
Baseline ID:  <BASELINE_ID>
Status:       <"New baseline built" | "Existing baseline updated" | "Partial — gateway offline">
Built from:   <SAMPLE_COUNT> events over last 30 days
Risk Level:   <LOW | MEDIUM | HIGH | CRITICAL>

Behavioral Dimensions:
┌──────────────────────────────┬────────────────────┬────────────────────────────────────────┐
│ Dimension                    │ Current Value      │ Normal Range / Baseline                │
├──────────────────────────────┼────────────────────┼────────────────────────────────────────┤
│ Total events (30d)           │ <N>                │ Baseline: <N> (±<stdev>)               │
│ Unique sources               │ <N>                │ Baseline: <N> (±<stdev>)               │
│ Avg daily logins             │ <N>                │ Baseline: <N> (±<stdev>)               │
│ Max daily logins             │ <N>                │ Baseline: <N>                          │
│ Unique apps accessed         │ <N>                │ Baseline: <N>                          │
│ ...                          │ ...                │ ...                                    │
└──────────────────────────────┴────────────────────┴────────────────────────────────────────┘

<If any dimension is significantly above normal:>
Elevated Dimensions:
  <dimension>: current=<N> is <X>x above normal range — potential risk signal

<If has_existing_baseline AND new_risk_level != old_risk_level:>
Risk Level Change:
  Previous: <OLD_RISK_LEVEL>
  Current:  <RISK_LEVEL>

Next steps:
- Enrich a notable for this entity:  /ml:es:enrich <notable_event_id>
- Review all ML findings:            /ml:feedback:review
- Gateway health:                    /ml:gateway:status
```
