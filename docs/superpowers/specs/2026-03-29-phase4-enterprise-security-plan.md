# Phase 4: Enterprise Security Agent — Implementation Plan

## Context

Phase 4 layers ML intelligence on top of an existing Splunk Enterprise Security deployment. It does not replace ES correlation searches, the risk framework, or the notable event pipeline — it augments them with behavioral baselines, anomaly scoring, multi-stage attack detection, and statistical threshold tuning.

**The core value proposition:** ES correlation searches fire on rule conditions. The ES agent answers the follow-up question: *"Is this alert anomalous for this specific entity, or is this normal behavior that triggered a noisy rule?"*

**Dependencies on prior phases:**
- Phase 1/2 infrastructure: gateway, `BaseModule`, `AlertPayload`, async bridging pattern
- Phase 2 data contract: `ninja_ml_baselines` KV Store collection (entity baselines use the same collection, namespaced under `es:<entity_type>:<entity_id>` keys)
- Phase 3 ML library: uses `isolation_forest()`, `descriptive_stats()`, `z_score_detect()`, `volume_drift()`, and `detect_changepoints()` from `src/ml/`

**Requirement:** Splunk Enterprise Security must be installed. The module queries `index=notable` and `index=risk` (ES-specific indexes).

---

## Architecture

```
ES Correlation Search fires → Notable event created →
  Splunk alert action (TA-Splunk_Ninja) → POST /hooks/alert (module="es") →
    HookRouter dispatches to ESAgent →
      asyncio.to_thread runs Claude Agent SDK session →
        Claude builds entity baselines, scores behavior, detects attack sequences →
          Enrichments + risk modifiers written via HEC
          Entity baselines updated in KV Store
```

**Four distinct request types** (detected from `payload.params["request_type"]`):

| Type | Trigger | What Claude Does |
|------|---------|-----------------|
| `enrich_notable` | A notable event needs ML context | Build/fetch entity baseline → compute ML risk score → add enrichment fields |
| `score_entities` | Batch entity scoring | Build baselines for each entity → score all → flag elevated risk entities |
| `attack_sequence` | Events for a suspicious entity | Map events to MITRE ATT&CK stages → check progression → compute confidence |
| `tune_thresholds` | Correlation search performance review | Pull notable events → compute FP rate → recommend tighter/looser threshold |
| `auto` (default) | General ES analysis | Run all four workflows in sequence for the provided results |

`build_context()` routes instructions based on `request_type`.

**Behavior dimensions:** Every entity baseline is expressed as an 8-dimensional behavior vector:
`login_frequency`, `data_volume_bytes`, `unique_destinations`, `hour_of_day_entropy`, `geo_spread`, `failed_auth_rate`, `privileged_access_rate`, `new_process_rate`

---

## System Prompt

The agent is instructed as an "Enterprise Security ML specialist" that enhances ES with behavioral baselines, risk scoring, notable event enrichment, and multi-stage attack detection.

Key behavioral guidelines:
- **Specificity requirement:** The prompt gives a BAD/GOOD example: "User is anomalous" is bad; "user jsmith logged in from 3 new countries in 24h (baseline: 1 country over 30 days). Login frequency 4.2 std devs above normal. Geographic spread increased 340%. This pattern is consistent with credential compromise (T1078)." is good.
- **Risk score scale (0-100, ES-compatible):** 0-20 = normal, 21-40 = monitor, 41-60 = investigate, 61-80 = prioritize, 81-100 = immediate response
- **Severity mapping** maps 1:1 to risk ranges: info/low/medium/high/critical
- **Always include:** statistical evidence (z-scores, deviations, p-values), MITRE ATT&CK technique references, specific recommended actions, context about what "normal" looks like

Output requires a terminal `json` block with `severity`, `summary`, `findings`, `actions_taken`.

---

## Tools

| Tool | Purpose | ML Library Functions | I/O |
|------|---------|---------------------|-----|
| `build_entity_baseline` | Pull 30 days of history for a user/host/IP, compute 8-dimensional behavior vector with per-dimension stats | `descriptive_stats()` from `src/ml/` | Splunk query (`index=notable OR index=risk`) + KV Store write (`ninja_ml_baselines`) |
| `score_entity` | Score an entity's current (24h) behavior against its baseline via per-dimension z-scores; combined as 0.6*max + 0.4*mean | `z_score_detect()` (inline logic) | Splunk query (optional, if no current_behavior_json) + KV Store read |
| `detect_behavior_anomaly` | Batch Isolation Forest on multiple entity behavior vectors; identify most anomalous entities | `isolation_forest()` from `src/ml/` | Pure compute |
| `enrich_notable` | Given a notable event dict, auto-detect entity, fetch baseline, compute ML risk score and deviation, return enrichment fields | `_score_vector_against_baseline()` (module-level helper) | KV Store read |
| `analyze_attack_sequence` | Map events to MITRE ATT&CK kill chain stages via keyword matching, detect forward stage progression, compute confidence score | `detect_changepoints()` from `src/ml/` (for phase detection) | Pure compute |
| `suggest_threshold_adjustment` | Query `index=notable` for a correlation search's FP/TP rates, recommend tighten/loosen/keep with statistical justification | `descriptive_stats()` (inline arithmetic on risk score stats) | Splunk query |
| `get_threat_intel_context` | Query Splunk threat intel KV stores / lookup tables for an IP, domain, or hash | None | Splunk query / KV Store read |
| `write_es_finding` | Write an ES enrichment or risk scoring finding to Splunk | None | HEC write (`ninja:es:enrichment` or `ninja:es:risk`) |
| `update_risk_score` | Write a risk modifier event to ES risk index via HEC | None | HEC write (`ninja:es:risk`) |

---

## Data Contracts

### KV Store: `ninja_ml_baselines`

Key format: `es:<entity_type>:<entity_id>` (e.g., `es:user:jsmith`, `es:ip:10.0.1.45`)

Entity baseline schema:
```json
{
  "entity_type": "user",
  "entity_id": "jsmith",
  "lookback_days": 30,
  "data_points": 720,
  "built_at": "2026-03-29T14:00:00Z",
  "behavior_vector": {
    "login_frequency": 12.4,
    "data_volume_bytes": 45000.0,
    "unique_destinations": 3.2,
    "hour_of_day_entropy": 8.0,
    "geo_spread": 1.1,
    "failed_auth_rate": 0.02,
    "privileged_access_rate": 0.0,
    "new_process_rate": 0.0
  },
  "dimension_stats": {
    "login_frequency": {"mean": 12.4, "std": 3.1, "count": 30},
    "data_volume_bytes": {"mean": 45000.0, "std": 8000.0, "count": 30}
  }
}
```

The `dimension_stats` dict (mean + std + count per dimension) is what `score_entity` and `enrich_notable` use for z-score computation.

### HEC: `index=ml_analytics`

**Sourcetype: `ninja:es:enrichment`** — ML enrichment fields added to notable events. Keys: `entity_type`, `entity_id`, `rule_name`, `original_urgency`, `ml_risk_score`, `ml_explanation`, `ml_baseline_deviation`, `ml_recommended_urgency`, `ml_dimension_scores`, `baseline_available`.

**Sourcetype: `ninja:es:risk`** — Risk score modification events. Written to feed back into ES risk framework.

### Alert Payload Parameters

| Key | Type | Purpose |
|-----|------|---------|
| `request_type` | str | `enrich_notable`, `score_entities`, `attack_sequence`, `tune_thresholds`, `auto` |
| `entity_type` | str | `user`, `host`, `ip` — entity focus |
| `entity_id` | str | Entity identifier |
| `threat_category` | str | Optional threat category hint |
| `mitre_technique` | str | Optional MITRE technique reference |
| `correlation_search` | str | For `tune_thresholds`: the correlation search name |
| `sensitivity` | str | Adjust risk thresholds: `high`, `medium`, `low` |

---

## Key Implementation Decisions

### Module-level behavior vector helpers

Three module-level helper functions (not tools) handle the behavior vector math:
- `_compute_behavior_vector(rows)` — averages the 8 dimensions across all SPL result rows
- `_compute_dimension_stats(rows)` — computes mean/std/count per dimension across rows for baseline building
- `_score_vector_against_baseline(current, baseline)` — z-score per dimension, then combined as `0.6 * max_dimension_score + 0.4 * mean_dimension_score`

This weighting formula (60% max, 40% mean) is a deliberate design choice: one extreme dimension should be enough to raise the overall score substantially, but a single outlier dimension should not be able to push the score to 100 on its own.

### Z-score edge case: zero variance baseline

When a baseline dimension has `std=0` (the entity always exhibited exactly the same value), any deviation at all is treated as a 5.0 std z-score. This is a sentinel value — it means "no variance was observed historically, so this deviation is unexplained." A z=5.0 maps to a risk contribution of 100 on that dimension.

### Risk score clamping

`_clamp_risk(score)` ensures all risk scores stay in [0, 100] via `max(0.0, min(100.0, float(score)))`. ES expects risk scores in this range.

### MITRE ATT&CK mapping via keyword heuristics

`analyze_attack_sequence` maps events to MITRE stages using a keyword dict (`stage_keywords`) that contains both plain text keywords and MITRE technique IDs. For each event, a `search_text` is assembled from `action`, `category`, `signature`, `mitre_technique`, `rule_name`, and `tag` fields. The stage with the most keyword matches wins. Confidence is `min(1.0, matches / 3.0)`.

Progression confidence uses changepoint detection (`detect_changepoints()` from Phase 1's ML library) on the sequence of stage indices to identify how many distinct attack phases are present. For ≥3 unique stages with forward progression, confidence is `min(0.95, 0.4 + stage_count * 0.15)`.

### Entity-specific SPL templates

`build_entity_baseline` generates three different SPL templates depending on entity type (user, host, IP), each targeting the appropriate ES fields and aggregating behavior at daily granularity (`by _time span=1d`). This means the baseline reflects day-level behavioral patterns rather than individual events.

### Threshold tuning: FP rate boundaries

`suggest_threshold_adjustment` uses hard-coded FP rate thresholds: >50% → `tighten` (high urgency), >30% → `tighten_slightly` (medium), <5 notables total with high TP rate → `loosen` (low urgency), otherwise `keep`. The suggested threshold formula is `mean ± k*std` of historical risk scores.

### `enrich_notable` auto-entity detection

If `entity_type` and `entity_id` are not provided, the tool tries to detect the entity from the notable event fields in priority order: `user` → `dest` → `src_ip`. Common "unknown" strings (`"-"`, `"N/A"`, `"unknown"`) are treated as missing. If no entity can be detected, the tool returns an error rather than silently producing no enrichment.

---

## Files

| File | Lines | Role |
|------|-------|------|
| `agent-gateway/src/agents/es_agent.py` | 1511 | Full module implementation — agent class, module-level behavior vector helpers, 9 tools, factory function |

Module-level constants:
- `_ENTITY_TYPES = ("user", "host", "ip")` — enforced in `build_entity_baseline` and `score_entity`
- `_BEHAVIOR_DIMENSIONS` — 8-element tuple defining the behavior vector shape
- `_ATTACK_STAGES` — 13-element list of MITRE kill chain stages in progression order

The module imports from `src/ml/`:
- `descriptive_stats` — used in `_compute_dimension_stats`
- `detect_changepoints` — used in `analyze_attack_sequence` for attack phase detection
- `isolation_forest` — used in `detect_behavior_anomaly`
- `volume_drift` — available (imported but used indirectly)
- `z_score_detect` — available (imported; core z-score logic is inline for the behavior vector pattern)

---

## Verification

**Build entity baseline test:**
```splunk
| rest /services/apps/local | where label="Splunk Enterprise Security"
```
Verify ES is installed, then:
1. POST to gateway with `request_type=score_entities`, `entity_type=user`, and a list of users from `index=notable`
2. Verify KV Store: `| inputlookup ninja_ml_baselines | search report_id="es:user:*"`
3. Risk score for each user should be in [0, 100]

**Notable enrichment test:**
1. Trigger a real ES correlation search to generate a notable event
2. POST the notable event fields to the gateway: `request_type=enrich_notable`
3. Verify `index=ml_analytics sourcetype=ninja:es:enrichment` contains: `ml_risk_score`, `ml_explanation`, `ml_recommended_urgency`
4. If ES risk score changed: `index=ml_analytics sourcetype=ninja:es:risk`

**Attack sequence test:**
1. Build a synthetic event sequence spanning 3+ MITRE stages (e.g., a scan event + brute force + lateral movement)
2. POST with `request_type=attack_sequence`
3. Verify `pattern_detected=true`, `confidence > 0.4`, `unique_stages` contains expected stage names

**Threshold tuning test:**
1. POST with `request_type=tune_thresholds`, `correlation_search="<your high-noise search name>"`
2. Verify the response contains `false_positive_rate`, `suggested_threshold`, and `action` (tighten/keep/loosen)
