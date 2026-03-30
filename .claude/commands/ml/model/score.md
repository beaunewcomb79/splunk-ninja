Score data against a trained ML model: $ARGUMENTS

## Parse Arguments

- **model_name** (required): Name of the registered model to use for scoring
- **search** (required): SPL query that produces the data to score

If either argument is missing, ask the user:
```
Error: Both model_name and a search query are required.

Usage: /ml:model:score <model_name> "<spl_query>"

Examples:
- /ml:model:score detect_anomalous_logins "index=_audit sourcetype=audittrail | stats count by user, src, action"
- /ml:model:score forecast_ingest_volume "index=_internal sourcetype=splunkd group=per_index_thruput | timechart span=1h sum(kb)"
```
and stop.

Examples:
- `/ml:model:score detect_anomalous_logins "index=_audit sourcetype=audittrail | stats count by user, src, action"`
- `/ml:model:score forecast_ingest_volume "index=_internal sourcetype=splunkd group=per_index_thruput | timechart span=1h sum(kb)"`

## Steps

### Step 1: Look Up the Model

Use `mcp__splunk__splunk_run_query` to find the champion model for the given name:

```spl
| inputlookup ninja_ml_models
| where model_name="<MODEL_NAME>" AND status="active"
| sort -trained_at
| head 1
```

If no active model is found, check if a `shadow` or `retired` model exists:

```spl
| inputlookup ninja_ml_models
| where model_name="<MODEL_NAME>"
| sort -trained_at
| head 5
| table model_id, model_name, version, status, trained_at
```

If a non-active model exists, warn the user:
```
Warning: No active model named "<MODEL_NAME>".
Available versions:
<TABLE>

Scoring requires an active model. Train a new version with:
  /ml:model:train <description>
```
and stop.

If no model at all is found:
```
Error: Model "<MODEL_NAME>" not found.

List all models with: /ml:model:list
```
and stop.

Extract from the model record: `model_id`, `model_type`, `description`, `version`, `accuracy`.

### Step 2: Run the Scoring Query to Get Data

Use `mcp__splunk__splunk_run_query` to execute the provided SPL query and retrieve the data to score:

```spl
<SEARCH_QUERY> | head 1000
```

Use `earliest_time: "-1h"` and `latest_time: "now"`.

If no results are returned, warn the user and ask whether to try a wider time window.

Capture the result set (up to 1000 rows) for submission to the gateway.

### Step 3: POST Data to Gateway for Scoring

Use a Bash call to submit the data to the gateway:

```bash
curl -sk -X POST https://localhost:8443/hooks/score \
  -H "Content-Type: application/json" \
  -d '{
    "model_id": "<MODEL_ID>",
    "model_name": "<MODEL_NAME>",
    "model_type": "<MODEL_TYPE>",
    "data": <JSON_ENCODED_RESULT_ROWS>,
    "explain": true,
    "requested_by": "claude-code"
  }' 2>&1
```

Capture the response. Extract:
- `scores` — array of per-row scoring results
- `explanations` — per-row feature contributions (if available)
- `scored_count` — number of rows scored
- `anomaly_count` — rows flagged as anomalous (for anomaly models)
- `model_version` — version used for scoring

If the gateway is unreachable:
```
Gateway is not reachable at https://localhost:8443.
Start it with: /ml:gateway:start
```
and stop.

### Step 4: Store Scored Results to KV Store

Use `mcp__splunk__splunk_run_query` to persist a scoring summary:

```spl
| makeresults
| eval score_run_id=md5("<MODEL_ID>".now())
| eval model_id="<MODEL_ID>"
| eval model_name="<MODEL_NAME>"
| eval model_type="<MODEL_TYPE>"
| eval scoring_query="<SEARCH_QUERY>"
| eval scored_count=<SCORED_COUNT>
| eval anomaly_count=<ANOMALY_COUNT>
| eval scored_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| eval scored_by="claude-code"
| outputlookup ninja_ml_score_runs append=true
```

### Step 5: Display Scored Results

Format and display the scoring output, tailored to the model type:

**For anomaly models:**
```
=== Scoring Results: <MODEL_NAME> v<VERSION> ===
Model type:     anomaly detection
Rows scored:    <SCORED_COUNT>
Anomalies:      <ANOMALY_COUNT> (<ANOMALY_PCT>%)

Anomalous rows (score > threshold):
┌──────────────────────────────────────────────┬───────────┬───────────────────────────────────────┐
│ Key fields                                   │ Score     │ Top contributing features              │
├──────────────────────────────────────────────┼───────────┼───────────────────────────────────────┤
│ user=bob, src=10.0.0.1, action=login         │ 0.94      │ src (+0.41), action (+0.30), user (+0.23) │
│ user=alice, src=203.0.113.5, action=login    │ 0.87      │ src (+0.52), action (+0.18)            │
└──────────────────────────────────────────────┴───────────┴───────────────────────────────────────┘
```

**For classification models:**
```
=== Scoring Results: <MODEL_NAME> v<VERSION> ===
Model type:     classification
Rows scored:    <SCORED_COUNT>

Label distribution:
  <label_1>: <N> rows (<PCT>%)
  <label_2>: <N> rows (<PCT>%)

High-confidence predictions (confidence > 0.9):
┌──────────────────────────────────────────────┬───────────┬──────────────┐
│ Key fields                                   │ Predicted │ Confidence   │
├──────────────────────────────────────────────┼───────────┼──────────────┤
│ ...                                          │ failure   │ 0.97         │
└──────────────────────────────────────────────┴───────────┴──────────────┘
```

**For regression/forecast models:**
```
=== Scoring Results: <MODEL_NAME> v<VERSION> ===
Model type:     <regression | forecast>
Rows scored:    <SCORED_COUNT>

Predictions:
┌──────────────────┬────────────┬──────────────────────────┐
│ Timestamp / Key  │ Predicted  │ Confidence Interval      │
├──────────────────┼────────────┼──────────────────────────┤
│ ...              │ 1,234.5    │ [1,100.2 — 1,368.8]      │
└──────────────────┴────────────┴──────────────────────────┘
```

All model types end with:
```
Score Run ID:  <SCORE_RUN_ID>

Next steps:
- List all models:     /ml:model:list
- Retrain model:       /ml:model:train <new description>
- Gateway health:      /ml:gateway:status
```
