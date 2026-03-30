Enrich a specific notable event with ML context: $ARGUMENTS

## Parse Arguments

- **notable_event_id** (required): The `event_id` of the notable event to enrich

If no ID is provided, ask the user:
```
Error: A notable event ID is required.

Usage: /ml:es:enrich <notable_event_id>

Example:
- /ml:es:enrich 3A4B5C6D7E8F9A0B@@notable@@search

To find notable event IDs:
  index=notable | table event_id, rule_name, src, user, urgency | head 20
```
and stop.

Examples:
- `/ml:es:enrich 3A4B5C6D7E8F9A0B@@notable@@search`
- `/ml:es:enrich ABC123DEF456@@notable@@ad_hoc`

## Steps

### Step 1: Pull the Notable Event

Use `mcp__splunk__splunk_run_query` to retrieve the notable event details:

```spl
index=notable event_id="<NOTABLE_EVENT_ID>" | head 1 | table event_id, rule_name, rule_title, src, dest, user, urgency, status, owner, _time, orig_sourcetype, orig_index, composite_risk_score
```

Use `earliest_time: "-7d"` and `latest_time: "now"`.

If no event is found:
```
Error: Notable event "<NOTABLE_EVENT_ID>" not found in index=notable (last 7 days).

Verify the event ID or try a wider time range.
```
and stop.

Extract: `rule_name`, `rule_title`, `src`, `dest`, `user`, `urgency`, `status`, `owner`, `_time`, `orig_sourcetype`, `composite_risk_score` (may be null).

### Step 2: Pull Risk Events for the Associated Entity

If `user` is present, query risk events for that user:

```spl
index=risk risk_object="<USER>" | stats sum(risk_score) as total_risk_score, count as risk_event_count, values(source) as risk_sources by risk_object, risk_object_type | head 1
```

If `src` is present (and no user), query risk events for that IP:

```spl
index=risk risk_object="<SRC>" | stats sum(risk_score) as total_risk_score, count as risk_event_count, values(source) as risk_sources by risk_object, risk_object_type | head 1
```

Use `earliest_time: "-24h"`.

Capture: `total_risk_score`, `risk_event_count`, `risk_sources`.

### Step 3: POST to Gateway for ML Enrichment

Use a Bash call to submit the notable to the gateway's ES enrichment hook:

```bash
curl -sk -X POST https://localhost:8443/hooks/es \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "<NOTABLE_EVENT_ID>",
    "rule_name": "<RULE_NAME>",
    "src": "<SRC>",
    "dest": "<DEST>",
    "user": "<USER>",
    "urgency": "<URGENCY>",
    "orig_sourcetype": "<ORIG_SOURCETYPE>",
    "composite_risk_score": <COMPOSITE_RISK_SCORE>,
    "risk_score_24h": <TOTAL_RISK_SCORE>,
    "risk_event_count_24h": <RISK_EVENT_COUNT>,
    "module": "es",
    "requested_by": "claude-code"
  }' 2>&1
```

Capture from the response:
- `ml_risk_score` — ML-computed risk score (0.0–1.0)
- `explanation` — natural language explanation of the risk assessment
- `baseline_deviation` — how far the entity deviates from its behavioral baseline
- `recommended_urgency` — suggested urgency: `critical`, `high`, `medium`, `low`
- `contributing_factors` — list of factors driving the score
- `similar_past_events` — count of similar events in the historical baseline

If the gateway is unreachable, note it and continue with the data already gathered (partial enrichment).

### Step 4: Store Enrichment to KV Store

Use `mcp__splunk__splunk_run_query` to persist the enrichment:

```spl
| makeresults
| eval enrichment_id=md5("<NOTABLE_EVENT_ID>".now())
| eval module="es"
| eval event_id="<NOTABLE_EVENT_ID>"
| eval rule_name="<RULE_NAME>"
| eval entity="<USER_OR_SRC>"
| eval ml_risk_score=<ML_RISK_SCORE>
| eval baseline_deviation=<BASELINE_DEVIATION>
| eval recommended_urgency="<RECOMMENDED_URGENCY>"
| eval severity=case(ml_risk_score>=0.8, "critical", ml_risk_score>=0.6, "high", ml_risk_score>=0.4, "medium", true(), "low")
| eval detected_at=strftime(now(), "%Y-%m-%dT%H:%M:%S")
| outputlookup ninja_ml_findings append=true
```

### Step 5: Display Enrichment Results

```
=== Notable Event Enrichment ===

Event ID:       <NOTABLE_EVENT_ID>
Rule:           <RULE_TITLE> (<RULE_NAME>)
Time:           <_TIME>
Entity:         <USER_OR_SRC>
Current urgency: <URGENCY>

--- ML Enrichment ---
ML Risk Score:      <ML_RISK_SCORE> / 1.0
Baseline Deviation: <BASELINE_DEVIATION>x above normal
Recommended Urgency: <RECOMMENDED_URGENCY>

Explanation:
  <EXPLANATION>

Contributing Factors:
  1. <factor>
  2. <factor>
  3. <factor>
  ...

Risk Context:
  Risk events (last 24h):   <RISK_EVENT_COUNT>
  Total risk score (24h):   <TOTAL_RISK_SCORE>
  Risk sources:             <RISK_SOURCES>
  Similar past events:      <SIMILAR_PAST_EVENTS>

<If recommended_urgency != current_urgency:>
Urgency Recommendation:
  Current:     <URGENCY>
  Recommended: <RECOMMENDED_URGENCY>
  Reason:      <EXPLANATION EXCERPT>

  To update this notable's urgency in ES, run:
  curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
    https://localhost:8089/servicesNS/nobody/SplunkEnterpriseSecuritySuite/notable_update \
    -d event_id="<NOTABLE_EVENT_ID>" -d urgency="<RECOMMENDED_URGENCY>"
</If>

Next steps:
- Build entity baseline:   /ml:es:baseline <user|host|ip> <value>
- Review all findings:     /ml:feedback:review
- Gateway health:          /ml:gateway:status
```
