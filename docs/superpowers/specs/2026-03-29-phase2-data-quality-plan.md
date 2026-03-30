# Phase 2: Data Quality Monitor — Implementation Plan

## Context

Phase 2 adds structural pipeline health monitoring on top of the Phase 1 drift detection infrastructure. While drift detection (Phase 1) monitors statistical distribution changes in field *values*, the data quality module monitors changes to the *shape* of the data pipeline itself: fields appearing or disappearing, type changes, null rate spikes, volume anomalies, and cardinality explosions.

The key motivating distinction from the module docstring: *"drift monitors statistical distribution changes in field values (e.g. 'auth failures changed pattern'), while data quality monitors structural pipeline health (e.g. 'the auth log stopped sending the src_ip field')."*

**Dependencies on Phase 1:**
- Reuses the same FastAPI gateway, hook router, `BaseModule` base class, and `AlertPayload`/`Finding` Pydantic models from Phase 1
- Reads/writes to the same KV Store collection (`ninja_ml_baselines`) used by the drift agent, namespaced under `quality:<report_id>` keys
- Reuses the `volume_drift` function from `src/ml/` and the `FieldProfile`/`compare_profiles`/`profile_fields`/`compute_field_hash` functions from `src/ml/features.py`
- Writes findings to the same `index=ml_analytics` via HEC, under the `ninja:quality:finding` sourcetype

---

## Architecture

The module follows the identical gateway pattern established in Phase 1:

```
Splunk Alert → POST /hooks/alert (module="data_quality") →
  HookRouter dispatches to DataQualityAgent →
    asyncio.to_thread runs Claude Agent SDK session →
      Claude calls tools (synchronous closures over SplunkClient + HECWriter) →
        Findings written via HEC; baseline updated via KV Store
```

**Trigger:** A Splunk scheduled search fires, the TA-Splunk_Ninja alert action POSTs to the gateway with `module: "data_quality"`. The payload includes the search results (up to 100 rows are passed to Claude's context), plus optional `critical_fields` and `null_threshold` parameters.

**Data flow:**
1. Claude receives results JSON and step-by-step instructions via `build_context()`
2. Claude calls `profile_schema` → computes current field profiles (pure compute, no I/O)
3. Claude calls `get_schema_baseline` → reads baseline from KV Store
4. Claude calls `detect_schema_changes`, `check_null_rates`, `check_volume`, `check_cardinality` → pure compute comparisons against baseline
5. Claude calls `write_quality_finding` one or more times for each significant issue → HEC write
6. Claude calls `update_schema_baseline` → KV Store write, rolling volume history maintained

---

## System Prompt

The agent is instructed to act as a "data quality monitoring specialist" focused on *structural* issues only (not statistical drift). The 6 issue categories it detects are:

- **Schema drift**: New or disappearing fields
- **Type drift**: Numeric-to-string type changes (upstream format change signal)
- **Null rate spikes**: Field null rate increasing by more than a configurable threshold (default 10 percentage points)
- **Volume anomalies**: Drops are treated as more severe than spikes; drops >80% = critical
- **Cardinality explosions**: >3x increase in unique values (often a parsing error or field concatenation artifact)
- **Cardinality collapses**: >50% decrease in unique values (loss of data diversity)

The prompt enforces specific, actionable finding descriptions and a 5-level severity scale (info/low/medium/high/critical). It requires a terminal `json` code block with keys `severity`, `summary`, `findings`, and `actions_taken`.

---

## Tools

| Tool | Purpose | ML Library Functions | I/O |
|------|---------|---------------------|-----|
| `profile_schema` | Compute field profiles from result rows — types, coverage, cardinality, stats | `profile_fields()`, `compute_field_hash()` from `src/ml/features.py` | Pure compute |
| `get_schema_baseline` | Fetch previous schema snapshot from KV Store | None | Splunk KV read (`ninja_ml_baselines`) |
| `detect_schema_changes` | Compare baseline vs current profiles, find new/missing fields and type changes | `compare_profiles()` from `src/ml/features.py` | Pure compute |
| `check_null_rates` | Compare null rates field-by-field, flag fields exceeding the threshold_pp delta | None (arithmetic) | Pure compute |
| `check_volume` | Z-score based volume drift test; quality-specific severity (drops > spikes) | `volume_drift()` from `src/ml/` | Pure compute |
| `check_cardinality` | Detect cardinality explosions (>3x) and collapses (>50% decrease) | None (ratio arithmetic) | Pure compute |
| `write_quality_finding` | Write a structured finding event to Splunk | None | HEC write (`ninja:quality:finding`) |
| `update_schema_baseline` | Persist current schema as new baseline; maintains 30-run volume history | None | KV Store read+write (`ninja_ml_baselines`) |

---

## Data Contracts

### KV Store: `ninja_ml_baselines`

Key format: `quality:<report_id>`

Schema stored per record:
```json
{
  "report_id": "quality:<report_id>",
  "updated_at": "<ISO timestamp>",
  "event_count": 1500,
  "field_hash": "<16-char SHA256 prefix>",
  "total_fields": 12,
  "profiles": [<FieldProfile dicts>],
  "field_summary": [{"name": "...", "null_rate": 0.02, "cardinality": 45, ...}],
  "run_count": 7,
  "previous_updated_at": "<ISO timestamp>",
  "volume_history": [1400, 1500, 1480, ...]
}
```

The `volume_history` array tracks the last 30 run event counts for `check_volume`'s std computation.

### HEC: `index=ml_analytics`

**Sourcetype: `ninja:quality:finding`**

Written once per finding via `hec.send_finding()`. Fields: `type`, `field`, `severity`, `description`, `evidence` (dict), `recommendation`, `module`, `report_id`.

Finding `type` values: `schema_drift`, `null_rate_spike`, `type_change`, `volume_drop`, `volume_spike`, `cardinality_explosion`, `cardinality_collapse`, `missing_field`, `new_field`.

### Alert Payload Parameters

| Key | Type | Purpose |
|-----|------|---------|
| `critical_fields` | list | Fields that escalate severity if affected |
| `null_threshold` | float | Override for null rate spike threshold (default 10 percentage points) |

---

## Key Implementation Decisions

### Closures over `@beta_tool`

The Anthropic `@beta_tool` decorator cannot accept `self` as a parameter — it requires plain functions with typed signatures. All 8 tools are defined as nested functions inside `_make_tools()`, capturing `self.splunk`, `self.hec`, and `self.name` via closure. The tool list is cached after first creation (`self._tools`), so closure capture happens only once per agent instance lifetime.

### Sync/async bridging via `_run_async`

All tool functions are synchronous (required by the tool runner), but `SplunkClient` methods are async. The agent's `handle()` method (inherited from `BaseModule`) runs inside `asyncio.to_thread()`, which means there is no running event loop in the worker thread. This makes `asyncio.run(coro)` safe to call directly. The `_run_async()` helper detects this case and falls back to `asyncio.run_coroutine_threadsafe()` if a running loop is somehow present.

### numpy serialization guard

`profile_schema` and other tools return data with numpy scalar types (`np.int64`, `np.float32`, etc.) that are not JSON-serialisable by default. The `_numpy_safe()` recursive converter handles all numpy scalars, arrays, and booleans before any `json.dumps()` call.

### Volume severity asymmetry

`check_volume` uses the shared `volume_drift()` function but applies quality-specific severity logic on top: drops are more alarming than spikes because a volume drop likely means a broken forwarder or log source (data loss), while a spike might just be a noisy day. A drop >80% is critical; a spike >500% is only high.

### Baseline key namespacing

The quality module writes to the same `ninja_ml_baselines` KV collection as the drift module, but prefixes keys with `quality:` to avoid collisions. `get_schema_baseline` and `update_schema_baseline` both auto-apply this prefix if not already present.

### `build_context` instruction injection

Rather than hard-coding the analysis workflow in the system prompt, `build_context()` generates numbered step-by-step instructions in the user message, with the exact `report_id` and `result_count` values injected. This keeps the system prompt short and generic while the user message is specific to each invocation.

---

## Files

| File | Lines | Role |
|------|-------|------|
| `agent-gateway/src/agents/data_quality.py` | 772 | Full module implementation — agent class, all 8 tools, factory function |

The module depends on (but does not modify):
- `agent-gateway/src/agents/base.py` — `BaseModule` base class
- `agent-gateway/src/ml/features.py` — `FieldProfile`, `profile_fields`, `compare_profiles`, `compute_field_hash`
- `agent-gateway/src/ml/__init__.py` — `volume_drift` export
- `agent-gateway/src/splunk/models.py` — `AlertPayload`, `Finding`
- `agent-gateway/src/splunk/hec.py` — `HECWriter.send_finding()`
- `agent-gateway/src/splunk/client.py` — `SplunkClient.get_kv()`, `put_kv()`

---

## Verification

**Unit test the pure-compute tools:**
```bash
cd agent-gateway && pytest tests/test_data_quality.py -v
```

Specifically test: `profile_schema` on known data, `check_null_rates` at boundary conditions, `check_volume` with zero std baseline, `check_cardinality` at exactly 3x (explosion boundary).

**End-to-end test:**
1. Create a Splunk saved search that returns tabular data (e.g., `index=_internal | head 500 | stats count by sourcetype`)
2. Attach the `ninja_ml_gateway` alert action with `module=data_quality`
3. Run the search manually — first run should store a baseline and return no findings
4. Modify the search to drop a field and run again — expect a `missing_field` finding
5. Verify in Splunk: `index=ml_analytics sourcetype=ninja:quality:finding`
6. Verify KV Store: `| inputlookup ninja_ml_baselines | search report_id="quality:*"`

**Null rate spike test:**
Modify the search to return results where a previously populated field is now mostly null. Expect a `null_rate_spike` finding with the correct percentage point delta.
