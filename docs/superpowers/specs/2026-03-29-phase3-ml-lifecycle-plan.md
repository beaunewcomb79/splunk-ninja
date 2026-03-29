# Phase 3: ML Model Lifecycle — Implementation Plan

## Context

Phase 3 adds a full sklearn model management layer to the gateway. Where Phases 1 and 2 detect problems in data, Phase 3 enables *building and operating* ML models trained directly on Splunk data — classification, regression-adjacent tasks, anomaly detection, and clustering. The module also creates the infrastructure that Phase 5 (Feedback) depends on: a model registry in KV Store and lifecycle event audit trail in HEC.

**Dependencies on prior phases:**
- Uses the Phase 1 gateway, `BaseModule`, `AlertPayload`, and the async bridging pattern established in Phases 1–2
- The `ninja_ml_models` KV Store collection is new in this phase
- Phase 5 (Feedback) dispatches retrain requests back into this module's `handle()` method via the `HookRouter`

**Build order note:** The design spec originally listed this as "Module 2" in sequence but "Phase 3" in build order (after Quality), because the quality monitor was simpler to implement and needed to run first to provide data health signals that the lifecycle module depends on.

---

## Architecture

```
Splunk Alert → POST /hooks/alert (module="ml_lifecycle") →
  HookRouter dispatches to MLLifecycleAgent →
    asyncio.to_thread runs Claude Agent SDK session →
      Claude calls tools (closures over SplunkClient, HECWriter, in-memory model store) →
        Models trained in-memory (sklearn), persisted to KV Store as base64 pickle blobs
        Lifecycle events written via HEC
```

**Action-based routing:** Unlike the other modules which always run the same analysis workflow, MLLifecycleAgent supports distinct actions passed via `payload.params["action"]`:

| Action | Workflow |
|--------|---------|
| `train` | Pull data → train → evaluate → register → compare vs champion |
| `score` | Load model → pull/use data → predict → log lifecycle event |
| `compare` | Load champion + challenger → eval on same data → recommend promotion |
| `retrain` | Load champion metadata → fresh training data → new version → compare → maybe promote |

`build_context()` generates action-specific numbered instructions so Claude knows which tools to call.

**In-memory model store:** The agent instance maintains `_model_store: dict[str, bytes]` (pickled model bytes) and `_meta_cache: dict[str, dict]` (metadata) across the lifecycle of the session. Models are also persisted to KV Store as base64 blobs for recovery across sessions and by the `compare_models` and `score_data` tools (which load from KV Store on cache miss).

---

## System Prompt

The agent is instructed as an "ML model lifecycle specialist for Splunk" that manages training, evaluation, registration, comparison, promotion, and scoring of sklearn models. Key instructions:

- **Model types:** `random_forest`, `gradient_boosting`, `logistic_regression` (supervised); `isolation_forest` (unsupervised anomaly); `kmeans` (unsupervised clustering)
- **Naming convention:** `{name}_{version}_{timestamp}` (e.g., `threat_scorer_v2_20260329143022`)
- **Training split:** 80/20 train/test
- **Metric reporting specificity:** Classification → accuracy + F1 macro + confusion matrix; Regression → MSE/RMSE/MAE/R²; Clustering → silhouette + inertia + cluster sizes; Anomaly → contamination rate + anomaly count
- **Champion/challenger pattern:** New models start as `shadow`, compare against `active` champion before promotion
- Output requires a terminal `json` block with `summary`, `model_id`, `metrics`, `actions_taken`

---

## Tools

| Tool | Purpose | ML Library Functions | I/O |
|------|---------|---------------------|-----|
| `pull_training_data` | Execute SPL query to fetch up to 50,000 training rows | None | Splunk query via `splunk.run_query()` |
| `train_model` | Train a sklearn model (5 types), compute metrics, store pickled bytes in-memory | `sklearn.ensemble.{RandomForestClassifier, GradientBoostingClassifier, IsolationForest}`, `sklearn.linear_model.LogisticRegression`, `sklearn.cluster.KMeans`, `sklearn.model_selection.train_test_split`, `sklearn.metrics.*` | Pure compute + writes to `_model_store` |
| `evaluate_model` | Evaluate a model on held-out test data, return metrics + confusion matrix / cluster assignments | `sklearn.metrics.{accuracy_score, f1_score, precision_score, recall_score, confusion_matrix, silhouette_score}` | Pure compute (reads `_model_store`) |
| `register_model` | Persist model metadata + base64 pickle blob to KV Store | None | KV Store write (`ninja_ml_models`) |
| `list_models` | List all models from KV Store with status and metrics | None | KV Store list query |
| `compare_models` | Evaluate champion and challenger on same data, recommend promotion | `sklearn.metrics.*` | Pure compute (reads `_model_store` or KV Store) |
| `promote_model` | Set model to `active` status, retire previous champions | None | KV Store read+write (`ninja_ml_models`) |
| `score_data` | Apply a trained model to new data for predictions | `model.predict()` | Pure compute (reads `_model_store` or KV Store) |
| `write_lifecycle_event` | Log a lifecycle event (train/eval/promote/retire/score) to Splunk | None | HEC write (`ninja:model:event`) |

---

## Data Contracts

### KV Store: `ninja_ml_models`

Key: `model_id` (e.g., `threat_scorer_v2_20260329143022`)

Full schema:
```json
{
  "model_id": "threat_scorer_v2_20260329143022",
  "name": "threat_scorer",
  "version": "v2",
  "model_type": "random_forest",
  "training_query": "index=notable | stats count by user | ...",
  "metrics": {"accuracy": 0.934, "f1_macro": 0.912, "train_samples": 4000, "test_samples": 1000},
  "features": ["login_frequency", "failed_auth_rate", "unique_destinations"],
  "target_field": "is_threat",
  "status": "active",
  "registered_at": "2026-03-29T14:30:22Z",
  "trained_at": "2026-03-29T14:30:20Z",
  "promoted_at": "2026-03-29T14:31:05Z",
  "row_count": 5000,
  "data_hash": "a1b2c3d4e5f6a7b8",
  "pickle_size_bytes": 184320,
  "model_b64": "<base64-encoded pickle bytes>"
}
```

**Model status lifecycle:** `shadow` (newly registered) → `active` (promoted champion) → `retired` (superseded). A `paused` status is set by the Phase 5 Feedback agent when data quality issues affect training data.

### HEC: `index=ml_analytics`

**Sourcetype: `ninja:model:event`**

Written once per lifecycle event via `write_lifecycle_event`. Event types: `trained`, `evaluated`, `registered`, `promoted`, `retired`, `scored`, `retrain_triggered`.

**Sourcetype: `ninja:model:score`** (future — not in this implementation, reserved per the design spec)

### Alert Payload Parameters

| Key | Type | Purpose |
|-----|------|---------|
| `action` | str | One of: `train`, `score`, `compare`, `retrain` |
| `model_type` | str | `random_forest`, `gradient_boosting`, `logistic_regression`, `isolation_forest`, `kmeans` |
| `target_field` | str | Column name to predict; `_none` for unsupervised |
| `training_query` | str | SPL query for `pull_training_data` |
| `model_id` | str | For `score`/`compare`/`retrain` actions |
| `champion_id` | str | For `compare` action — current champion's model ID |
| `challenger_id` | str | For `compare` action — candidate model's ID |

---

## Key Implementation Decisions

### `_prepare_dataframe` helper

Before any training or evaluation, raw Splunk result rows (list of dicts) must be converted to a numpy feature matrix. The `_prepare_dataframe()` module-level function handles this: it iterates all fields, skips non-numeric columns silently (Splunk results mix strings and numbers), builds a column-stacked `np.ndarray`, and separates out the target vector. Categorical targets are integer-encoded via a sorted class map. This approach avoids bringing in pandas as a dependency.

### pickle + base64 persistence strategy

sklearn models are pickled in-memory as bytes. When `register_model` is called, the pickle is base64-encoded and stored as a string field `model_b64` in KV Store. This allows models to survive gateway restarts and be loaded by `compare_models` and `score_data` on cache miss. The design accepts the KV Store size constraint (Splunk default 1MB per record) — larger models should use the filesystem or an object store, but for the sklearn models in scope (trained on ≤50k rows), this is workable.

### IsolationForest feature importance proxy

`sklearn.ensemble.IsolationForest` does not expose `feature_importances_` directly. The implementation computes a proxy via correlation between each feature column and the `decision_function` scores: features most correlated with low scores (anomalous) appear highest. This is documented inline as an approximation.

### Champion/challenger promotion logic

`compare_models` returns a `promote: bool` field based on strict dominance: the challenger must match or beat the champion on *all* reported metrics. For classification this means both accuracy and F1 macro. For clustering, silhouette score is used. For IsolationForest, no automated promotion is supported — the tool returns a recommendation to review manually, because anomaly detection comparison requires domain expertise.

`promote_model` retires all previous `active` models with the same name by querying `ninja_ml_models` with `{"name": model_name, "status": "active"}` before setting the new champion, ensuring there is only one active model per name at a time.

### 50k row cap

Training data is capped at `_MAX_TRAINING_ROWS = 50_000` rows. Beyond this, in-memory sklearn training becomes slow and the resulting pickle may exceed KV Store limits. Claude is responsible for writing SPL queries that aggregate appropriately before this limit is hit.

### Async bridging timeout

`_run_async` in this module uses a 120-second timeout (vs 60 seconds in the data quality module) because training queries may be expensive and take longer to return from Splunk.

---

## Files

| File | Lines | Role |
|------|-------|------|
| `agent-gateway/src/agents/ml_lifecycle.py` | 1421 | Full module implementation — agent class, `_prepare_dataframe` helper, all 9 tools, factory function |

The module depends on (but does not modify):
- `agent-gateway/src/agents/base.py` — `BaseModule` base class
- `agent-gateway/src/splunk/models.py` — `AlertPayload`
- `agent-gateway/src/splunk/hec.py` — `HECWriter.send_event()`
- `agent-gateway/src/splunk/client.py` — `SplunkClient.run_query()`, `get_kv()`, `put_kv()`, `list_kv()`

---

## Verification

**Train a classification model:**
1. Create a search that returns labeled data: `index=notable | eval is_threat=if(urgency="critical",1,0) | stats count as event_count, avg(risk_score) as avg_risk, dc(dest) as unique_dest by user | eval is_threat=max(is_threat)`
2. POST to gateway: `{"module": "ml_lifecycle", "params": {"action": "train", "model_type": "random_forest", "target_field": "is_threat", "model_name": "threat_test"}}`
3. Verify KV Store: `| inputlookup ninja_ml_models | where name="threat_test"`
4. Verify HEC: `index=ml_analytics sourcetype=ninja:model:event type=trained`

**Champion/challenger test:**
1. Run the train action twice with different data windows to create two model versions
2. Run a `compare` action with both model IDs
3. Verify the recommendation field and `promote` boolean in the response

**Retrain cycle test:**
1. Start with an `active` champion in KV Store
2. Send a `retrain` action — expect the agent to load champion metadata, retrain, compare, potentially promote
3. Verify via `list_models` that only one model has `status=active` afterward

**Score test:**
1. With an active model registered, send a `score` action with fresh data
2. Verify the response includes `_prediction` fields added to each row
