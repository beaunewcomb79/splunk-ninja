Interactive ML model training session: $ARGUMENTS

## Parse Arguments

- **description** (optional): Natural language description of what to predict (e.g., "predict user churn", "detect anomalous login times")

If no description is provided, ask the user to describe what they want to predict before proceeding.

Examples:
- `/ml:model:train predict whether a login is anomalous`
- `/ml:model:train forecast index ingestion volume`
- `/ml:model:train`

## Steps

### Step 1: Clarify the Training Goal

If a description was provided, confirm it back to the user. If not, ask:

```
What would you like the model to predict or detect?

Examples:
- "Detect anomalous authentication behavior for users"
- "Predict ingestion volume 1 hour ahead"
- "Classify events as error or non-error based on field patterns"
- "Score entities by risk based on behavioral signals"

Enter a description:
```

Once a description is obtained, ask the user to confirm three things (can be a single multi-part question):

1. **Target variable / label**: What field or outcome should the model predict?
   - Example: `action=failure` (classification), `bytes_out` (regression), or `is_anomaly` (anomaly detection)

2. **Data source**: What SPL query should produce the training data?
   - Example: `index=_audit sourcetype=audittrail | stats count by user, src, action`

3. **Model type**: Which algorithm family?
   - `anomaly` — Unsupervised anomaly detection (no labels needed)
   - `classification` — Binary or multi-class classification (requires a label field)
   - `regression` — Numeric value prediction
   - `forecast` — Time-series forecasting

Present these as a structured prompt:

```
Training Spec:

Goal:         <DESCRIPTION>

Please confirm or adjust these parameters:

1. Target variable:
   <SUGGESTED_TARGET or "unknown — please specify">

2. Training SPL query:
   <SUGGESTED_QUERY or "unknown — please provide a query">

3. Model type:
   [ ] anomaly        — No labels needed, detects outliers
   [ ] classification — Requires a binary/multi-class label field
   [ ] regression     — Predicts a numeric value
   [ ] forecast       — Time-series future prediction

Enter your answers (or type "ok" to accept the suggested values):
```

### Step 2: Validate the Training Query

Once the SPL query is confirmed, test it via MCP to ensure it returns data:

```spl
<TRAINING_QUERY> | head 1000 | fieldsummary | table field count distinct_count
```

Use `earliest_time: "-7d"` and `latest_time: "now"`.

If no results: tell the user the query returned no data and ask them to revise it.

Report the number of fields and estimated record count. Confirm the target variable field exists in the results.

### Step 3: Confirm Training Spec

Display the confirmed training spec and ask for final approval:

```
=== Training Spec Summary ===
Description:    <DESCRIPTION>
Model type:     <TYPE>
Target field:   <TARGET>
Training query: <QUERY>
Time window:    last 7 days
Est. records:   ~<N> (from fieldsummary sample)
Fields:         <FIELD_COUNT>

Type "train" to start training, or modify any field above:
```

Wait for explicit "train" confirmation before proceeding.

### Step 4: POST Training Request to Gateway

Use a Bash call to submit the training job to the gateway:

```bash
curl -sk -X POST https://localhost:8443/hooks/retrain \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "<SLUGIFIED_DESCRIPTION>",
    "model_type": "<TYPE>",
    "target_field": "<TARGET>",
    "training_query": "<QUERY>",
    "earliest_time": "-7d",
    "latest_time": "now",
    "description": "<DESCRIPTION>",
    "requested_by": "claude-code"
  }' 2>&1
```

Slugify the description for `model_name`: lowercase, replace spaces with underscores, remove special characters. Example: "detect anomalous logins" → `detect_anomalous_logins`.

Capture the response. Extract:
- `job_id` — training job identifier
- `status` — `queued`, `running`, `complete`, `error`
- `estimated_duration_seconds` — if provided

If the gateway is unreachable, tell the user:
```
Gateway is not reachable at https://localhost:8443.
Start it with: /ml:gateway:start

Your training spec has been recorded. Run /ml:model:train again once the gateway is online.
```
and stop.

### Step 5: Wait for Completion

Poll the gateway for job status until complete (or timeout after 5 minutes):

```bash
curl -sk "https://localhost:8443/jobs/<JOB_ID>" 2>&1
```

Poll every 10 seconds. Show a progress indicator:
```
Training in progress... [job_id: <JOB_ID>]
  Status: running   Elapsed: 00:00:23
```

If the job completes with `status: complete`, extract:
- `model_id` — registered model identifier
- `accuracy` / `f1_score` / `rmse` / `mae` — metrics depending on model type
- `feature_importance` — top contributing fields
- `version` — model version number

If the job errors, display the error message and stop.

### Step 6: Register Model in KV Store

Use `mcp__splunk__splunk_run_query` to record the trained model:

```spl
| makeresults
| eval model_id="<MODEL_ID>"
| eval model_name="<MODEL_NAME>"
| eval model_type="<TYPE>"
| eval description="<DESCRIPTION>"
| eval target_field="<TARGET>"
| eval training_query="<QUERY>"
| eval version="<VERSION>"
| eval status="active"
| eval accuracy=<ACCURACY_METRIC>
| eval trained_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| eval trained_by="claude-code"
| outputlookup ninja_ml_models append=true
```

### Step 7: Display Results

```
=== Model Training Complete ===

Model ID:       <MODEL_ID>
Model name:     <MODEL_NAME>
Type:           <TYPE>
Version:        v<VERSION>
Status:         active

Performance:
  <Metric name>: <VALUE>
  <Feature importance top 5>:
    1. <field> — <importance %>
    2. <field> — <importance %>
    3. <field> — <importance %>
    ...

Next steps:
- Score new data:     /ml:model:score <MODEL_NAME> "<YOUR_QUERY>"
- List all models:    /ml:model:list
- Gateway health:     /ml:gateway:status
```
