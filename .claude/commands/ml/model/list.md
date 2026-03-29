List all registered ML models from KV Store: $ARGUMENTS

## Parse Arguments

- **--status <status>** (optional): Filter by model status: `active`, `shadow`, `retired` (default: all)
- **--type <type>** (optional): Filter by model type: `anomaly`, `classification`, `regression`, `forecast`
- **--name <name>** (optional): Filter by model name (partial match)

Examples:
- `/ml:model:list`
- `/ml:model:list --status active`
- `/ml:model:list --type anomaly`
- `/ml:model:list --name login`

## Steps

### Step 1: Read Models from KV Store

Use `mcp__splunk__splunk_run_query` to read all registered models:

```spl
| inputlookup ninja_ml_models
<IF --status>| where status="<STATUS>"</IF>
<IF --type>| where model_type="<TYPE>"</IF>
<IF --name>| where like(model_name, "*<NAME>*")</IF>
| eval age=now()-strptime(trained_at, "%Y-%m-%dT%H:%M:%S")
| eval trained_age=case(age<3600, round(age/60,0)." min ago", age<86400, round(age/3600,1)." hr ago", true(), round(age/86400,1)." days ago")
| sort -trained_at
| table model_id, model_name, model_type, description, version, status, accuracy, trained_age, trained_by
```

If no models are returned, tell the user:
```
No models registered yet.

To train a new model: /ml:model:train <description>
```
and stop.

### Step 2: Identify Champion Models

For each unique `model_name`, find the champion — the `active` model with the highest accuracy. Flag it as `CHAMPION` in the display.

If a model name has both `active` and `shadow` versions, note the shadow is a candidate for promotion.

### Step 3: Check Gateway Health

Run a Bash call to check the gateway for model registry sync:

```bash
curl -sk --max-time 5 https://localhost:8443/health 2>&1 || echo "UNREACHABLE"
```

Parse the JSON response for the `ml_lifecycle` module status. If gateway is offline, note that model status may not reflect the live registry.

### Step 4: Display Model List

Format the model list as a table, grouping by model name and highlighting the champion:

```
=== Registered ML Models ===
Gateway: <OK | OFFLINE>   Models: <N> total  (<N> active, <N> shadow, <N> retired)
<Filters applied: status=<STATUS>, type=<TYPE>, name=<NAME> — if any>

┌──────────────────────────────┬──────────────────┬──────────┬───────────────┬─────────┬────────────────────┐
│ Model Name                   │ Type             │ Version  │ Status        │ Accuracy│ Trained            │
├──────────────────────────────┼──────────────────┼──────────┼───────────────┼─────────┼────────────────────┤
│ detect_anomalous_logins ★   │ anomaly          │ v3       │ active        │ 0.94    │ 2.3 hr ago         │
│ detect_anomalous_logins      │ anomaly          │ v2       │ shadow        │ 0.91    │ 1 days ago         │
│ detect_anomalous_logins      │ anomaly          │ v1       │ retired       │ 0.87    │ 5 days ago         │
├──────────────────────────────┼──────────────────┼──────────┼───────────────┼─────────┼────────────────────┤
│ forecast_ingest_volume ★    │ forecast         │ v1       │ active        │ 0.89    │ 3 days ago         │
└──────────────────────────────┴──────────────────┴──────────┴───────────────┴─────────┴────────────────────┘

★ = Champion (highest accuracy active model for that name)

Next steps:
- Score data:       /ml:model:score <model_name> "<spl_query>"
- Train new model:  /ml:model:train <description>
- Gateway health:   /ml:gateway:status
```

If `--status retired` or all statuses are shown, add a note:
```
Retired models are kept for audit purposes and cannot be used for scoring.
```
