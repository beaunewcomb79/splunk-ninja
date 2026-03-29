Trigger a feedback review of recent ML findings and execute recommended actions: $ARGUMENTS

## Parse Arguments

- **--since <time>** (optional): Review findings since this time expression (default: `-1h`)
- **--modules <list>** (optional): Comma-separated list of modules to include (default: all — `drift,data_quality,es,ml_lifecycle,feedback`)
- **--auto-approve** (optional flag): Skip interactive approval and apply all recommended actions automatically

Examples:
- `/ml:feedback:review`
- `/ml:feedback:review --since -4h`
- `/ml:feedback:review --modules es,drift --since -24h`
- `/ml:feedback:review --auto-approve`

## Steps

### Step 1: Fetch Recent Findings from KV Store

Use `mcp__splunk__splunk_run_query` to read all recent findings across the requested modules:

```spl
| inputlookup ninja_ml_findings
| where detected_at >= relative_time(now(), "<SINCE>")
<IF --modules>| where module IN (<QUOTED_MODULE_LIST>)</IF>
| eval age=now()-strptime(detected_at, "%Y-%m-%dT%H:%M:%S")
| eval age_label=case(age<3600, round(age/60,0)." min ago", age<86400, round(age/3600,1)." hr ago", true(), round(age/86400,1)." days ago")
| sort -detected_at
| table finding_id, module, severity, index, sourcetype, entity, rule_name, ml_risk_score, detected_at, age_label, check_type
```

If no findings are returned:
```
No findings in the last <SINCE> for modules: <MODULES>.

All clear — no automated feedback actions needed.
```
and stop.

### Step 2: POST to Gateway for Correlation and Recommended Actions

Use a Bash call to submit the findings list to the gateway's feedback hook:

```bash
curl -sk -X POST https://localhost:8443/hooks/feedback \
  -H "Content-Type: application/json" \
  -d '{
    "findings": <JSON_ENCODED_FINDINGS_ARRAY>,
    "since": "<SINCE>",
    "modules": [<QUOTED_MODULE_LIST>],
    "requested_by": "claude-code"
  }' 2>&1
```

Capture from the response:
- `correlated_groups` — groups of related findings (same entity, overlapping time, same module)
- `recommended_actions` — list of recommended automated actions, each with:
  - `action_id` — unique identifier
  - `type` — action type: `retrain`, `alert_urgency_update`, `baseline_refresh`, `quality_baseline_update`, `notify`
  - `description` — human-readable description
  - `target` — what the action applies to (model name, notable ID, entity, etc.)
  - `confidence` — how confident the recommendation is (0.0–1.0)
  - `auto_approvable` — whether the action is safe to auto-approve
- `review_id` — identifier for this review session

If the gateway is unreachable:
```
Gateway is not reachable at https://localhost:8443.
Start it with: /ml:gateway:start

Showing raw findings without correlation or recommendations.
```
Display raw findings summary and stop.

### Step 3: Display Correlated Findings and Recommendations

Present the correlated findings and recommended action plan:

```
=== ML Feedback Review ===
Review ID:  <REVIEW_ID>
Window:     last <SINCE>
Modules:    <MODULES>

Findings Summary:
  Total findings:  <N>
  By severity:     CRITICAL: <N>  HIGH: <N>  MEDIUM: <N>  LOW: <N>
  By module:       <module>: <N>  <module>: <N>  ...

Correlated Finding Groups:
┌───────────────────────────────────────────────────────────────────────────────────────┐
│ Group 1: <entity or pattern>                                                          │
│  Findings: <N>   Modules: <list>   Severity: <highest>                                │
│  Summary:  <brief description of what the correlated group represents>                │
├───────────────────────────────────────────────────────────────────────────────────────┤
│ Group 2: <entity or pattern>                                                          │
│  Findings: <N>   Modules: <list>   Severity: <highest>                                │
│  Summary:  <brief description>                                                        │
└───────────────────────────────────────────────────────────────────────────────────────┘

Recommended Action Plan (<N> actions):
┌──────┬────────────────────────────────────────────────────────────┬──────────────┬───────────┐
│  #   │ Action                                                     │ Confidence   │ Auto-OK?  │
├──────┼────────────────────────────────────────────────────────────┼──────────────┼───────────┤
│  1   │ Retrain detect_anomalous_logins (v3 — 4 HIGH findings)     │ 0.92         │ yes       │
│  2   │ Refresh baseline for user=bob (3 deviations detected)      │ 0.87         │ yes       │
│  3   │ Update urgency on notable ABC123 (ML: critical)            │ 0.74         │ no        │
│  4   │ Refresh data quality baseline for _internal/splunkd        │ 0.65         │ yes       │
└──────┴────────────────────────────────────────────────────────────┴──────────────┴───────────┘
```

### Step 4: Get User Approval (unless --auto-approve)

If `--auto-approve` is NOT set, prompt the user:

```
Enter your decision:
  all     — apply all recommended actions
  auto    — apply only auto-approvable actions (marked "yes" above)
  <nums>  — apply specific actions (e.g., "1 2 4")
  skip    — record review but take no actions
  cancel  — abort without recording anything
```

Wait for the user's response.

If `--auto-approve` is set, automatically select `auto` (only auto-approvable actions).

### Step 5: Execute Approved Actions

For each approved action, execute based on its type:

**`retrain`:** POST to gateway `/hooks/retrain`:
```bash
curl -sk -X POST https://localhost:8443/hooks/retrain \
  -H "Content-Type: application/json" \
  -d '{"model_name": "<TARGET>", "trigger": "feedback_review", "review_id": "<REVIEW_ID>"}' 2>&1
```

**`baseline_refresh`:** POST to gateway `/hooks/es` with `operation=build_baseline`:
```bash
curl -sk -X POST https://localhost:8443/hooks/es \
  -H "Content-Type: application/json" \
  -d '{"operation": "build_baseline", "entity": "<TARGET>", "trigger": "feedback_review"}' 2>&1
```

**`quality_baseline_update`:** POST to gateway `/hooks/quality`:
```bash
curl -sk -X POST https://localhost:8443/hooks/quality \
  -H "Content-Type: application/json" \
  -d '{"operation": "update_baseline", "index": "<INDEX>", "sourcetype": "<SOURCETYPE>", "trigger": "feedback_review"}' 2>&1
```

**`alert_urgency_update`:** Use Splunk REST API directly:
```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/servicesNS/nobody/SplunkEnterpriseSecuritySuite/notable_update \
  -d event_id="<NOTABLE_ID>" -d urgency="<NEW_URGENCY>" -d comment="ML feedback review: <EXPLANATION>" 2>&1
```

**`notify`:** Log to KV Store (no external action):
```spl
| makeresults | eval message="<DESCRIPTION>" | eval review_id="<REVIEW_ID>" | outputlookup ninja_ml_feedback_log append=true
```

Track the result (success/failure) for each action.

### Step 6: Record Review and Display Results

Use `mcp__splunk__splunk_run_query` to store the review record:

```spl
| makeresults
| eval review_id="<REVIEW_ID>"
| eval since="<SINCE>"
| eval modules="<MODULES>"
| eval finding_count=<FINDING_COUNT>
| eval actions_recommended=<ACTIONS_RECOMMENDED_COUNT>
| eval actions_approved=<ACTIONS_APPROVED_COUNT>
| eval actions_executed=<ACTIONS_EXECUTED_COUNT>
| eval actions_failed=<ACTIONS_FAILED_COUNT>
| eval reviewed_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| eval reviewed_by="claude-code"
| outputlookup ninja_ml_feedback_reviews append=true
```

Display final summary:

```
=== Feedback Review Complete ===

Review ID:          <REVIEW_ID>
Actions approved:   <N> of <N_RECOMMENDED>
Actions executed:   <N_EXECUTED> succeeded, <N_FAILED> failed

Executed Actions:
  [OK]   Retrain detect_anomalous_logins — job queued (job_id: <ID>)
  [OK]   Refresh baseline for user=bob — complete
  [SKIP] Update urgency on notable ABC123 — not approved
  [FAIL] Refresh data quality baseline — gateway error: <reason>

Next steps:
- Check model training:    /ml:model:list
- Check quality status:    /ml:quality:status
- Check drift monitors:    /ml:drift:status
- Gateway health:          /ml:gateway:status
```
