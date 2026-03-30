"""
ML Model Lifecycle module agent.

Manages the full lifecycle of ML models trained on Splunk data — training,
versioning, evaluation, deployment as scoring mechanisms, accuracy monitoring,
and champion/challenger comparison.  Models are stored in-memory during the
agent session and persisted to KV Store as base64-encoded pickle blobs.

Uses sklearn exclusively for model training (random forest, gradient boosting,
logistic regression, isolation forest, K-means).  Deep learning models are
handled by the autoencoder/sequence tools from the ML library, not this
lifecycle manager.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import pickle
from datetime import datetime, timezone
from typing import Any

import numpy as np
from anthropic import beta_tool

from src.agents.base import BaseModule
from src.config import Settings
from src.splunk.client import SplunkClient
from src.splunk.hec import HECWriter
from src.splunk.models import AlertPayload

logger = logging.getLogger(__name__)

# Maximum rows to pull from Splunk for training data
_MAX_TRAINING_ROWS = 50_000


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _numpy_safe(obj: Any) -> Any:
    """Recursively convert numpy types to native Python for JSON serialisation."""
    if isinstance(obj, dict):
        return {k: _numpy_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_numpy_safe(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def _run_async(coro: Any) -> Any:
    """Run an async coroutine from a sync context (inside a worker thread).

    The tool functions are synchronous (required by @beta_tool), but the
    Splunk client methods are async.  Since the tool runner executes inside
    ``asyncio.to_thread``, there is no running event loop in the current
    thread, so we can use ``asyncio.run`` directly.

    Falls back to ``asyncio.get_event_loop().run_until_complete()`` if
    an event loop already exists but is not running (unlikely).
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is None:
        return asyncio.run(coro)
    else:
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        return future.result(timeout=120)


def _data_hash(data: list[dict]) -> str:
    """Compute a stable SHA-256 hash of training data for versioning."""
    raw = json.dumps(data, sort_keys=True, default=str).encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def _generate_model_id(name: str, version: str) -> str:
    """Generate a model ID as ``{name}_{version}_{timestamp}``."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"{name}_{version}_{ts}"


def _prepare_dataframe(
    data: list[dict],
    target_field: str | None = None,
    exclude_fields: list[str] | None = None,
) -> tuple[np.ndarray, np.ndarray | None, list[str]]:
    """Convert a list of dicts into feature matrix X, target vector y, and feature names.

    Numeric fields are used as-is.  Non-numeric fields are dropped with a
    warning (agents can pre-process upstream via SPL).  The ``target_field``
    column is separated into y if provided.
    """
    if not data:
        raise ValueError("Empty dataset — cannot prepare features")

    all_fields = sorted({k for row in data for k in row.keys()})
    skip = set(exclude_fields or [])
    if target_field:
        skip.add(target_field)

    feature_names: list[str] = []
    columns: list[list[float]] = []

    for field in all_fields:
        if field in skip:
            continue
        col: list[float] = []
        valid = True
        for row in data:
            val = row.get(field)
            try:
                col.append(float(val))
            except (TypeError, ValueError):
                valid = False
                break
        if valid:
            feature_names.append(field)
            columns.append(col)

    if not feature_names:
        raise ValueError("No numeric feature columns found in the data")

    X = np.column_stack(columns)

    y = None
    if target_field:
        y_raw = [row.get(target_field) for row in data]
        # Try numeric first
        try:
            y = np.array([float(v) for v in y_raw])
        except (TypeError, ValueError):
            # Categorical target — encode as integers
            classes = sorted(set(str(v) for v in y_raw))
            class_map = {c: i for i, c in enumerate(classes)}
            y = np.array([class_map[str(v)] for v in y_raw])

    return X, y, feature_names


# ---------------------------------------------------------------------------
# MLLifecycleAgent
# ---------------------------------------------------------------------------

class MLLifecycleAgent(BaseModule):
    """ML Model Lifecycle module agent.

    Trains sklearn models on Splunk data, versions them with metadata,
    registers in KV Store, deploys as scoring lookups, compares champions
    vs challengers, and writes lifecycle events via HEC.
    """

    name = "ml_lifecycle"
    description = (
        "Train, version, deploy, and monitor ML models on Splunk data — "
        "classification, regression, anomaly detection, and clustering"
    )

    system_prompt = """You are an ML model lifecycle specialist for Splunk. You manage the complete \
lifecycle of machine learning models trained on Splunk data.

Your capabilities:
1. **Pull training data** from Splunk via SPL queries
2. **Train models** — classification (random forest, gradient boosting, logistic regression), \
anomaly detection (isolation forest), clustering (K-means)
3. **Evaluate models** on held-out test data with appropriate metrics
4. **Register models** in KV Store with versioned metadata
5. **Compare models** — champion vs challenger comparison to decide promotions
6. **Promote models** — set a new champion, retire the old one
7. **Score data** — apply a trained model to new data for predictions
8. **Deploy as lookup** — generate a scoring CSV for Splunk lookups
9. **Track lifecycle events** — log training, evaluation, promotion, retirement

Your workflow for a training request:
1. Pull training data from Splunk using the provided query and time range
2. Train the requested model type with appropriate hyperparameters
3. Evaluate on the test split — report accuracy metrics
4. Register the model in KV Store with full metadata
5. If there's an existing champion, compare and recommend whether to promote
6. Write lifecycle events to Splunk for auditing

When reporting metrics, be specific:
- Classification: accuracy, F1 (macro), precision, recall, confusion matrix
- Regression: MSE, RMSE, MAE, R-squared
- Clustering: silhouette score, inertia, cluster sizes
- Anomaly detection: contamination rate, anomaly count

Model naming convention: {name}_{version}_{timestamp}

After your analysis, output a JSON summary fenced in ```json ... ``` with keys:
- summary: 1-2 sentence summary of what was done
- model_id: the model identifier (if a model was trained)
- metrics: key accuracy metrics
- actions_taken: array of action objects (type, target, detail)
"""

    def __init__(
        self,
        settings: Settings,
        splunk: SplunkClient,
        hec: HECWriter,
    ) -> None:
        super().__init__(settings, splunk, hec)
        self._tools: list | None = None
        # In-memory model store: model_id -> pickled bytes
        self._model_store: dict[str, bytes] = {}
        # In-memory metadata cache: model_id -> metadata dict
        self._meta_cache: dict[str, dict] = {}

    # ------------------------------------------------------------------
    # BaseModule interface
    # ------------------------------------------------------------------

    def get_tools(self) -> list:
        """Return @beta_tool decorated functions for this module.

        Tools are created once and cached.  Each tool captures ``self``'s
        state via closure for model storage and Splunk I/O.
        """
        if self._tools is None:
            self._tools = self._make_tools()
        return self._tools

    async def build_context(self, payload: AlertPayload) -> str:
        """Build the user message for Claude with the model request context."""
        context_parts = [
            "## ML Model Lifecycle Request",
            f"Report: {payload.report_id} ({payload.search_name})",
            f"App: {payload.app}",
            f"Time range: {payload.metadata.earliest_time} to {payload.metadata.latest_time}",
            f"Result count: {payload.metadata.result_count}",
        ]

        # If results are provided inline, include a sample
        if payload.results:
            context_parts.extend([
                "",
                f"## Inline Data ({len(payload.results)} rows)",
                "```json",
                json.dumps(payload.results[:50], indent=2),
                "```",
            ])

        context_parts.extend([
            "",
            "## Parameters",
            "```json",
            json.dumps(payload.params, indent=2),
            "```",
            "",
            "## Instructions",
        ])

        # Build instructions based on what's requested
        action = payload.params.get("action", "train")
        if action == "train":
            context_parts.extend([
                "1. Pull training data using the query in params (or use inline results if provided)",
                "2. Train the model using the specified model_type and target_field",
                "3. Evaluate the model on the test split",
                "4. Register the model in KV Store",
                "5. Check if a champion exists and compare if so",
                "6. Write lifecycle events for auditing",
            ])
        elif action == "score":
            context_parts.extend([
                "1. Load the specified model",
                "2. Pull or use the provided data for scoring",
                "3. Score the data and return predictions",
                "4. Write a lifecycle event for the scoring run",
            ])
        elif action == "compare":
            context_parts.extend([
                "1. Load both specified models",
                "2. Pull or use the provided evaluation data",
                "3. Compare both models and determine the winner",
                "4. Recommend whether to promote the challenger",
            ])
        elif action == "retrain":
            context_parts.extend([
                "1. Load the current champion model metadata",
                "2. Pull fresh training data using the original query",
                "3. Train a new version of the same model type",
                "4. Compare the new model against the champion",
                "5. Promote if the new model is better, otherwise keep the champion",
                "6. Write lifecycle events for the retrain cycle",
            ])
        else:
            context_parts.append(
                f"Perform the requested action: {action}"
            )

        return "\n".join(context_parts)

    # ------------------------------------------------------------------
    # Tool factory
    # ------------------------------------------------------------------

    def _make_tools(self) -> list:  # noqa: C901 — tool factory is intentionally long
        """Create @beta_tool functions with access to Splunk clients and model store.

        Each tool is a closure that captures ``self.splunk``, ``self.hec``,
        and ``self._model_store`` so it can perform I/O and store models.
        Tools are synchronous functions (required by the Anthropic tool runner)
        and use ``_run_async`` to bridge to the async Splunk client when needed.
        """
        splunk = self.splunk
        hec = self.hec
        model_store = self._model_store
        meta_cache = self._meta_cache
        module_name = self.name

        # ----- Tool 1: pull_training_data -----

        @beta_tool
        def pull_training_data(
            query: str,
            earliest: str = "-24h",
            latest: str = "now",
        ) -> str:
            """Execute an SPL query to pull training data from Splunk. Returns \
the results as a JSON array of dicts. Limited to 50000 rows to keep training \
data manageable for in-memory sklearn models.

            Args:
                query: SPL search string to pull training data. Should return \
tabular results with feature columns and optionally a target column.
                earliest: Splunk time modifier for the start of the search \
window. Default "-24h".
                latest: Splunk time modifier for the end of the search window. \
Default "now".
            """
            try:
                rows = _run_async(
                    splunk.run_query(
                        query=query,
                        earliest=earliest,
                        latest=latest,
                        max_results=_MAX_TRAINING_ROWS,
                    )
                )
            except Exception as e:
                logger.error("pull_training_data query failed: %s", e)
                return json.dumps({"error": f"SPL query failed: {e}"})

            if not rows:
                return json.dumps({
                    "error": "Query returned 0 rows",
                    "query": query,
                    "earliest": earliest,
                    "latest": latest,
                })

            # Identify fields
            all_fields = sorted({k for row in rows for k in row.keys()})

            result = {
                "row_count": len(rows),
                "fields": all_fields,
                "field_count": len(all_fields),
                "sample_rows": rows[:5],
                "data": rows,
                "data_hash": _data_hash(rows),
            }
            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 2: train_model -----

        @beta_tool
        def train_model(
            data_json: str,
            target_field: str,
            model_type: str,
            model_name: str = "model",
            version: str = "v1",
            hyperparams_json: str = "{}",
        ) -> str:
            """Train a sklearn model on the provided data. Splits 80/20 \
train/test, trains the model, computes accuracy metrics, and stores the \
serialized model in-memory. Supports classification (random_forest, \
gradient_boosting, logistic_regression), anomaly detection (isolation_forest), \
and clustering (kmeans).

            Args:
                data_json: JSON array of dicts — each dict is one row with \
feature columns and optionally a target column.
                target_field: Name of the target column to predict. Use \
"_none" for unsupervised models (isolation_forest, kmeans).
                model_type: Model type to train. One of: "random_forest", \
"gradient_boosting", "logistic_regression", "isolation_forest", "kmeans".
                model_name: Human-readable name for the model. Default "model".
                version: Version string (e.g. "v1", "v2"). Default "v1".
                hyperparams_json: Optional JSON string of hyperparameters to \
pass to the sklearn constructor. Default "{}".
            """
            try:
                data = json.loads(data_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid data JSON: {e}"})

            if not isinstance(data, list) or len(data) == 0:
                return json.dumps({"error": "Expected a non-empty JSON array of dicts"})

            try:
                hyperparams = json.loads(hyperparams_json)
            except json.JSONDecodeError:
                hyperparams = {}

            is_unsupervised = model_type in ("isolation_forest", "kmeans")
            actual_target = None if (is_unsupervised or target_field == "_none") else target_field

            # Prepare features
            try:
                X, y, feature_names = _prepare_dataframe(
                    data, target_field=actual_target
                )
            except ValueError as e:
                return json.dumps({"error": str(e)})

            model_id = _generate_model_id(model_name, version)
            metrics: dict[str, Any] = {}
            feature_importance: list[dict[str, Any]] = []

            try:
                if model_type == "random_forest":
                    from sklearn.ensemble import RandomForestClassifier
                    from sklearn.metrics import accuracy_score, f1_score
                    from sklearn.model_selection import train_test_split

                    if y is None:
                        return json.dumps({"error": "random_forest requires a target_field"})

                    X_train, X_test, y_train, y_test = train_test_split(
                        X, y, test_size=0.2, random_state=42
                    )
                    params = {"n_estimators": 100, "random_state": 42}
                    params.update(hyperparams)
                    model = RandomForestClassifier(**params)
                    model.fit(X_train, y_train)

                    y_pred = model.predict(X_test)
                    metrics = {
                        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
                        "f1_macro": round(float(f1_score(y_test, y_pred, average="macro", zero_division=0)), 4),
                        "train_samples": len(X_train),
                        "test_samples": len(X_test),
                    }

                    # Feature importance
                    importances = model.feature_importances_
                    imp_pairs = sorted(
                        zip(feature_names, importances),
                        key=lambda x: x[1],
                        reverse=True,
                    )
                    feature_importance = [
                        {"feature": f, "importance": round(float(v), 4)}
                        for f, v in imp_pairs[:10]
                    ]

                elif model_type == "gradient_boosting":
                    from sklearn.ensemble import GradientBoostingClassifier
                    from sklearn.metrics import accuracy_score, f1_score
                    from sklearn.model_selection import train_test_split

                    if y is None:
                        return json.dumps({"error": "gradient_boosting requires a target_field"})

                    X_train, X_test, y_train, y_test = train_test_split(
                        X, y, test_size=0.2, random_state=42
                    )
                    params = {"n_estimators": 100, "random_state": 42}
                    params.update(hyperparams)
                    model = GradientBoostingClassifier(**params)
                    model.fit(X_train, y_train)

                    y_pred = model.predict(X_test)
                    metrics = {
                        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
                        "f1_macro": round(float(f1_score(y_test, y_pred, average="macro", zero_division=0)), 4),
                        "train_samples": len(X_train),
                        "test_samples": len(X_test),
                    }

                    importances = model.feature_importances_
                    imp_pairs = sorted(
                        zip(feature_names, importances),
                        key=lambda x: x[1],
                        reverse=True,
                    )
                    feature_importance = [
                        {"feature": f, "importance": round(float(v), 4)}
                        for f, v in imp_pairs[:10]
                    ]

                elif model_type == "logistic_regression":
                    from sklearn.linear_model import LogisticRegression
                    from sklearn.metrics import accuracy_score, f1_score
                    from sklearn.model_selection import train_test_split

                    if y is None:
                        return json.dumps({"error": "logistic_regression requires a target_field"})

                    X_train, X_test, y_train, y_test = train_test_split(
                        X, y, test_size=0.2, random_state=42
                    )
                    params = {"max_iter": 1000, "random_state": 42}
                    params.update(hyperparams)
                    model = LogisticRegression(**params)
                    model.fit(X_train, y_train)

                    y_pred = model.predict(X_test)
                    metrics = {
                        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
                        "f1_macro": round(float(f1_score(y_test, y_pred, average="macro", zero_division=0)), 4),
                        "train_samples": len(X_train),
                        "test_samples": len(X_test),
                    }

                    # Coefficient-based importance
                    coefs = np.abs(model.coef_).mean(axis=0) if model.coef_.ndim > 1 else np.abs(model.coef_[0])
                    imp_pairs = sorted(
                        zip(feature_names, coefs),
                        key=lambda x: x[1],
                        reverse=True,
                    )
                    feature_importance = [
                        {"feature": f, "importance": round(float(v), 4)}
                        for f, v in imp_pairs[:10]
                    ]

                elif model_type == "isolation_forest":
                    from sklearn.ensemble import IsolationForest

                    params = {"contamination": "auto", "random_state": 42}
                    params.update(hyperparams)
                    model = IsolationForest(**params)
                    model.fit(X)

                    predictions = model.predict(X)
                    anomaly_count = int((predictions == -1).sum())
                    total = len(predictions)
                    metrics = {
                        "total_samples": total,
                        "anomaly_count": anomaly_count,
                        "anomaly_rate": round(anomaly_count / total, 4) if total > 0 else 0.0,
                        "normal_count": total - anomaly_count,
                    }

                    # Isolation forest has feature_importances_ via
                    # the underlying decision trees (not directly exposed)
                    # Use decision_function scores correlation as a proxy
                    scores = model.decision_function(X)
                    correlations = []
                    for i, fname in enumerate(feature_names):
                        corr = abs(float(np.corrcoef(X[:, i], scores)[0, 1]))
                        if not np.isnan(corr):
                            correlations.append((fname, corr))
                    correlations.sort(key=lambda x: x[1], reverse=True)
                    feature_importance = [
                        {"feature": f, "importance": round(v, 4)}
                        for f, v in correlations[:10]
                    ]

                elif model_type == "kmeans":
                    from sklearn.cluster import KMeans
                    from sklearn.metrics import silhouette_score

                    params = {"n_clusters": 5, "random_state": 42, "n_init": 10}
                    params.update(hyperparams)
                    model = KMeans(**params)
                    labels = model.fit_predict(X)

                    n_clusters = len(set(labels))
                    sil_score = 0.0
                    if n_clusters > 1 and len(X) > n_clusters:
                        sil_score = float(silhouette_score(X, labels))

                    # Cluster sizes
                    unique, counts = np.unique(labels, return_counts=True)
                    cluster_sizes = {int(k): int(v) for k, v in zip(unique, counts)}

                    metrics = {
                        "n_clusters": n_clusters,
                        "silhouette_score": round(sil_score, 4),
                        "inertia": round(float(model.inertia_), 4),
                        "cluster_sizes": cluster_sizes,
                        "total_samples": len(X),
                    }

                    # Feature importance via cluster center variance
                    center_var = np.var(model.cluster_centers_, axis=0)
                    imp_pairs = sorted(
                        zip(feature_names, center_var),
                        key=lambda x: x[1],
                        reverse=True,
                    )
                    feature_importance = [
                        {"feature": f, "importance": round(float(v), 4)}
                        for f, v in imp_pairs[:10]
                    ]

                else:
                    return json.dumps({
                        "error": f"Unknown model_type '{model_type}'. "
                        "Use: random_forest, gradient_boosting, logistic_regression, "
                        "isolation_forest, kmeans"
                    })

            except Exception as e:
                logger.error("train_model failed for %s: %s", model_type, e)
                return json.dumps({"error": f"Training failed: {e}"})

            # Serialize and store model in-memory
            pickled = pickle.dumps(model)
            model_store[model_id] = pickled
            meta_cache[model_id] = {
                "model_id": model_id,
                "name": model_name,
                "version": version,
                "model_type": model_type,
                "feature_names": feature_names,
                "target_field": actual_target,
                "metrics": metrics,
                "data_hash": _data_hash(data),
                "trained_at": datetime.now(timezone.utc).isoformat(),
                "row_count": len(data),
                "pickle_size_bytes": len(pickled),
            }

            result = {
                "model_id": model_id,
                "model_type": model_type,
                "metrics": metrics,
                "feature_importance": feature_importance,
                "feature_count": len(feature_names),
                "feature_names": feature_names,
                "training_rows": len(data),
                "pickle_size_bytes": len(pickled),
                "status": "trained",
            }
            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 3: evaluate_model -----

        @beta_tool
        def evaluate_model(model_id: str, test_data_json: str, target_field: str) -> str:
            """Evaluate a trained model on test data. Returns accuracy metrics, \
confusion matrix (for classification), or residual statistics (for regression). \
For unsupervised models, returns anomaly labels or cluster assignments.

            Args:
                model_id: The model ID returned by train_model.
                test_data_json: JSON array of dicts — test data with the same \
feature columns used during training. Must include the target column for \
supervised models.
                target_field: Name of the target column. Use "_none" for \
unsupervised models.
            """
            if model_id not in model_store:
                return json.dumps({"error": f"Model '{model_id}' not found in memory"})

            try:
                test_data = json.loads(test_data_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(test_data, list) or len(test_data) == 0:
                return json.dumps({"error": "Expected a non-empty JSON array of dicts"})

            try:
                model = pickle.loads(model_store[model_id])
            except Exception as e:
                return json.dumps({"error": f"Failed to deserialize model: {e}"})

            meta = meta_cache.get(model_id, {})
            model_type = meta.get("model_type", "unknown")
            is_unsupervised = model_type in ("isolation_forest", "kmeans")
            actual_target = None if (is_unsupervised or target_field == "_none") else target_field

            try:
                X, y, feature_names = _prepare_dataframe(
                    test_data, target_field=actual_target
                )
            except ValueError as e:
                return json.dumps({"error": str(e)})

            result: dict[str, Any] = {
                "model_id": model_id,
                "model_type": model_type,
                "test_samples": len(X),
            }

            try:
                if model_type in ("random_forest", "gradient_boosting", "logistic_regression"):
                    from sklearn.metrics import (
                        accuracy_score,
                        confusion_matrix,
                        f1_score,
                        precision_score,
                        recall_score,
                    )

                    if y is None:
                        return json.dumps({"error": "Supervised model requires target_field in test data"})

                    y_pred = model.predict(X)
                    result["metrics"] = {
                        "accuracy": round(float(accuracy_score(y, y_pred)), 4),
                        "f1_macro": round(float(f1_score(y, y_pred, average="macro", zero_division=0)), 4),
                        "precision_macro": round(float(precision_score(y, y_pred, average="macro", zero_division=0)), 4),
                        "recall_macro": round(float(recall_score(y, y_pred, average="macro", zero_division=0)), 4),
                    }

                    cm = confusion_matrix(y, y_pred)
                    result["confusion_matrix"] = cm.tolist()

                elif model_type == "isolation_forest":
                    predictions = model.predict(X)
                    scores = model.decision_function(X)
                    anomaly_count = int((predictions == -1).sum())
                    result["metrics"] = {
                        "total_samples": len(X),
                        "anomaly_count": anomaly_count,
                        "anomaly_rate": round(anomaly_count / len(X), 4) if len(X) > 0 else 0.0,
                        "mean_anomaly_score": round(float(np.mean(scores)), 4),
                        "std_anomaly_score": round(float(np.std(scores)), 4),
                    }
                    # Return indices of anomalies
                    anomaly_indices = np.where(predictions == -1)[0].tolist()
                    result["anomaly_indices"] = anomaly_indices[:100]

                elif model_type == "kmeans":
                    from sklearn.metrics import silhouette_score

                    labels = model.predict(X)
                    n_clusters = len(set(labels))
                    sil = 0.0
                    if n_clusters > 1 and len(X) > n_clusters:
                        sil = float(silhouette_score(X, labels))

                    unique, counts = np.unique(labels, return_counts=True)
                    cluster_sizes = {int(k): int(v) for k, v in zip(unique, counts)}

                    result["metrics"] = {
                        "silhouette_score": round(sil, 4),
                        "cluster_sizes": cluster_sizes,
                        "total_samples": len(X),
                    }
                    result["cluster_assignments"] = labels.tolist()[:200]

                else:
                    return json.dumps({"error": f"Evaluation not supported for model_type '{model_type}'"})

            except Exception as e:
                logger.error("evaluate_model failed for %s: %s", model_id, e)
                return json.dumps({"error": f"Evaluation failed: {e}"})

            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 4: register_model -----

        @beta_tool
        def register_model(
            model_id: str,
            name: str,
            version: str,
            model_type: str,
            training_query: str,
            metrics_json: str,
            features_json: str,
            status: str = "shadow",
        ) -> str:
            """Register a trained model's metadata in KV Store (ninja_ml_models \
collection). Stores the serialized model as base64 in the metadata for \
persistence across sessions. Status can be "active" (champion), "shadow" \
(candidate), or "retired".

            Args:
                model_id: The model ID returned by train_model.
                name: Human-readable model name.
                version: Version string (e.g. "v1", "v2").
                model_type: Model algorithm type (e.g. "random_forest").
                training_query: The SPL query used to pull training data.
                metrics_json: JSON string of accuracy metrics from training.
                features_json: JSON string array of feature names.
                status: Model status — "active" (champion), "shadow" \
(candidate for comparison), or "retired". Default "shadow".
            """
            try:
                metrics = json.loads(metrics_json)
            except json.JSONDecodeError:
                metrics = {}

            try:
                features = json.loads(features_json)
            except json.JSONDecodeError:
                features = []

            if status not in ("active", "shadow", "retired"):
                return json.dumps({
                    "error": f"Invalid status '{status}'. Use: active, shadow, retired"
                })

            # Build the KV Store record
            record: dict[str, Any] = {
                "model_id": model_id,
                "name": name,
                "version": version,
                "model_type": model_type,
                "training_query": training_query,
                "metrics": metrics,
                "features": features,
                "status": status,
                "registered_at": datetime.now(timezone.utc).isoformat(),
            }

            # Include serialized model as base64 if available in memory
            if model_id in model_store:
                pickled = model_store[model_id]
                record["model_b64"] = base64.b64encode(pickled).decode("ascii")
                record["pickle_size_bytes"] = len(pickled)

            # Include extra metadata from cache
            if model_id in meta_cache:
                cached = meta_cache[model_id]
                record["data_hash"] = cached.get("data_hash", "")
                record["trained_at"] = cached.get("trained_at", "")
                record["row_count"] = cached.get("row_count", 0)
                record["target_field"] = cached.get("target_field", "")

            try:
                _run_async(
                    splunk.put_kv("ninja_ml_models", model_id, record)
                )
            except Exception as e:
                logger.error("register_model KV write failed for %s: %s", model_id, e)
                return json.dumps({
                    "status": "error",
                    "error": f"KV Store write failed: {e}",
                })

            return json.dumps({
                "status": "ok",
                "model_id": model_id,
                "name": name,
                "version": version,
                "model_status": status,
                "registered_at": record["registered_at"],
                "has_model_blob": "model_b64" in record,
            })

        # ----- Tool 5: list_models -----

        @beta_tool
        def list_models(name_filter: str = "") -> str:
            """List all registered models from KV Store. Returns model_id, name, \
version, status, accuracy metrics, and trained_at for each model. Optionally \
filter by model name.

            Args:
                name_filter: Optional name prefix to filter models. Empty string \
returns all models.
            """
            try:
                if name_filter:
                    query = json.dumps({"name": {"$regex": f"^{name_filter}"}})
                else:
                    query = "{}"
                records = _run_async(
                    splunk.list_kv("ninja_ml_models", query=query)
                )
            except Exception as e:
                logger.error("list_models KV read failed: %s", e)
                return json.dumps({"error": f"KV Store read failed: {e}"})

            models = []
            for r in records:
                models.append({
                    "model_id": r.get("model_id", r.get("_key", "")),
                    "name": r.get("name", ""),
                    "version": r.get("version", ""),
                    "model_type": r.get("model_type", ""),
                    "status": r.get("status", ""),
                    "metrics": r.get("metrics", {}),
                    "trained_at": r.get("trained_at", r.get("registered_at", "")),
                    "features": r.get("features", []),
                })

            return json.dumps({
                "count": len(models),
                "models": models,
            }, indent=2)

        # ----- Tool 6: compare_models -----

        @beta_tool
        def compare_models(
            champion_id: str,
            challenger_id: str,
            eval_data_json: str,
            target_field: str,
        ) -> str:
            """Compare two models (champion vs challenger) on the same evaluation \
data. Returns side-by-side metrics and a recommendation on whether to promote \
the challenger.

            Args:
                champion_id: Model ID of the current champion (active model).
                challenger_id: Model ID of the challenger (shadow model).
                eval_data_json: JSON array of dicts — evaluation data with the \
same feature columns. Must include the target column for supervised models.
                target_field: Name of the target column. Use "_none" for \
unsupervised models.
            """
            # Load both models
            for mid in (champion_id, challenger_id):
                if mid not in model_store:
                    # Try loading from KV Store
                    try:
                        record = _run_async(
                            splunk.get_kv("ninja_ml_models", mid)
                        )
                        if record and "model_b64" in record:
                            model_store[mid] = base64.b64decode(record["model_b64"])
                            meta_cache[mid] = record
                        else:
                            return json.dumps({"error": f"Model '{mid}' not found in memory or KV Store"})
                    except Exception as e:
                        return json.dumps({"error": f"Failed to load model '{mid}': {e}"})

            try:
                eval_data = json.loads(eval_data_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(eval_data, list) or len(eval_data) == 0:
                return json.dumps({"error": "Expected a non-empty JSON array of dicts"})

            # Determine model types
            champ_meta = meta_cache.get(champion_id, {})
            chall_meta = meta_cache.get(challenger_id, {})
            model_type = champ_meta.get("model_type", chall_meta.get("model_type", "unknown"))
            is_unsupervised = model_type in ("isolation_forest", "kmeans")
            actual_target = None if (is_unsupervised or target_field == "_none") else target_field

            try:
                X, y, feature_names = _prepare_dataframe(
                    eval_data, target_field=actual_target
                )
            except ValueError as e:
                return json.dumps({"error": str(e)})

            result: dict[str, Any] = {
                "champion_id": champion_id,
                "challenger_id": challenger_id,
                "eval_samples": len(X),
            }

            try:
                champ_model = pickle.loads(model_store[champion_id])
                chall_model = pickle.loads(model_store[challenger_id])

                if model_type in ("random_forest", "gradient_boosting", "logistic_regression"):
                    from sklearn.metrics import accuracy_score, f1_score

                    if y is None:
                        return json.dumps({"error": "Supervised comparison requires target_field"})

                    champ_pred = champ_model.predict(X)
                    chall_pred = chall_model.predict(X)

                    champ_acc = float(accuracy_score(y, champ_pred))
                    chall_acc = float(accuracy_score(y, chall_pred))
                    champ_f1 = float(f1_score(y, champ_pred, average="macro", zero_division=0))
                    chall_f1 = float(f1_score(y, chall_pred, average="macro", zero_division=0))

                    result["champion_metrics"] = {
                        "accuracy": round(champ_acc, 4),
                        "f1_macro": round(champ_f1, 4),
                    }
                    result["challenger_metrics"] = {
                        "accuracy": round(chall_acc, 4),
                        "f1_macro": round(chall_f1, 4),
                    }
                    result["accuracy_delta"] = round(chall_acc - champ_acc, 4)
                    result["f1_delta"] = round(chall_f1 - champ_f1, 4)

                    # Recommendation: promote if challenger is better on both
                    challenger_wins = chall_acc >= champ_acc and chall_f1 >= champ_f1
                    result["recommendation"] = (
                        "PROMOTE: Challenger matches or exceeds champion on all metrics"
                        if challenger_wins
                        else "KEEP: Champion is still stronger on at least one metric"
                    )
                    result["promote"] = challenger_wins

                elif model_type == "isolation_forest":
                    champ_scores = champ_model.decision_function(X)
                    chall_scores = chall_model.decision_function(X)

                    result["champion_metrics"] = {
                        "mean_score": round(float(np.mean(champ_scores)), 4),
                        "std_score": round(float(np.std(champ_scores)), 4),
                    }
                    result["challenger_metrics"] = {
                        "mean_score": round(float(np.mean(chall_scores)), 4),
                        "std_score": round(float(np.std(chall_scores)), 4),
                    }
                    # Lower std is usually better (more decisive)
                    result["recommendation"] = (
                        "Review anomaly scores manually — automated comparison "
                        "for anomaly detection requires domain-specific evaluation"
                    )
                    result["promote"] = False

                elif model_type == "kmeans":
                    from sklearn.metrics import silhouette_score

                    champ_labels = champ_model.predict(X)
                    chall_labels = chall_model.predict(X)

                    champ_sil = float(silhouette_score(X, champ_labels)) if len(set(champ_labels)) > 1 else 0.0
                    chall_sil = float(silhouette_score(X, chall_labels)) if len(set(chall_labels)) > 1 else 0.0

                    result["champion_metrics"] = {
                        "silhouette_score": round(champ_sil, 4),
                        "inertia": round(float(champ_model.inertia_), 4),
                    }
                    result["challenger_metrics"] = {
                        "silhouette_score": round(chall_sil, 4),
                        "inertia": round(float(chall_model.inertia_), 4),
                    }
                    result["silhouette_delta"] = round(chall_sil - champ_sil, 4)

                    challenger_wins = chall_sil > champ_sil
                    result["recommendation"] = (
                        "PROMOTE: Challenger has better cluster separation"
                        if challenger_wins
                        else "KEEP: Champion has better cluster separation"
                    )
                    result["promote"] = challenger_wins

                else:
                    result["recommendation"] = f"Comparison not supported for model_type '{model_type}'"
                    result["promote"] = False

            except Exception as e:
                logger.error("compare_models failed: %s", e)
                return json.dumps({"error": f"Comparison failed: {e}"})

            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 7: promote_model -----

        @beta_tool
        def promote_model(model_id: str, retire_previous: bool = True) -> str:
            """Promote a model to champion (active) status. Optionally retires \
the previous champion. Updates KV Store records accordingly.

            Args:
                model_id: The model ID to promote to active/champion status.
                retire_previous: If True, set all other active models with \
the same name to "retired" status. Default True.
            """
            # Fetch model metadata
            try:
                record = _run_async(
                    splunk.get_kv("ninja_ml_models", model_id)
                )
            except Exception as e:
                return json.dumps({"error": f"KV Store read failed: {e}"})

            if record is None:
                return json.dumps({"error": f"Model '{model_id}' not found in KV Store"})

            model_name = record.get("name", "")
            retired_models: list[str] = []

            # Retire previous champions with the same name
            if retire_previous and model_name:
                try:
                    all_models = _run_async(
                        splunk.list_kv(
                            "ninja_ml_models",
                            query=json.dumps({"name": model_name, "status": "active"}),
                        )
                    )
                    for m in all_models:
                        mid = m.get("model_id", m.get("_key", ""))
                        if mid and mid != model_id:
                            m["status"] = "retired"
                            m["retired_at"] = datetime.now(timezone.utc).isoformat()
                            m["retired_by"] = model_id
                            _run_async(
                                splunk.put_kv("ninja_ml_models", mid, m)
                            )
                            retired_models.append(mid)
                except Exception as e:
                    logger.warning("Failed to retire previous models: %s", e)

            # Promote the target model
            record["status"] = "active"
            record["promoted_at"] = datetime.now(timezone.utc).isoformat()

            try:
                _run_async(
                    splunk.put_kv("ninja_ml_models", model_id, record)
                )
            except Exception as e:
                return json.dumps({"error": f"KV Store write failed: {e}"})

            return json.dumps({
                "status": "ok",
                "model_id": model_id,
                "model_status": "active",
                "promoted_at": record["promoted_at"],
                "retired_models": retired_models,
                "retired_count": len(retired_models),
            })

        # ----- Tool 8: score_data -----

        @beta_tool
        def score_data(model_id: str, data_json: str) -> str:
            """Apply a trained model to score new data. Loads the model from \
in-memory cache or KV Store, runs predictions, and returns scored results. \
For classification: predicted class. For anomaly detection: normal/anomaly \
label. For clustering: cluster assignment.

            Args:
                model_id: The model ID to use for scoring.
                data_json: JSON array of dicts — data to score. Must have the \
same feature columns the model was trained on (target column is not needed).
            """
            # Load model from memory or KV Store
            if model_id not in model_store:
                try:
                    record = _run_async(
                        splunk.get_kv("ninja_ml_models", model_id)
                    )
                    if record and "model_b64" in record:
                        model_store[model_id] = base64.b64decode(record["model_b64"])
                        meta_cache[model_id] = record
                    else:
                        return json.dumps({"error": f"Model '{model_id}' not found in memory or KV Store"})
                except Exception as e:
                    return json.dumps({"error": f"Failed to load model '{model_id}': {e}"})

            try:
                data = json.loads(data_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(data, list) or len(data) == 0:
                return json.dumps({"error": "Expected a non-empty JSON array of dicts"})

            try:
                model = pickle.loads(model_store[model_id])
            except Exception as e:
                return json.dumps({"error": f"Failed to deserialize model: {e}"})

            meta = meta_cache.get(model_id, {})
            model_type = meta.get("model_type", "unknown")

            # Prepare features (no target for scoring)
            try:
                X, _, feature_names = _prepare_dataframe(data, target_field=None)
            except ValueError as e:
                return json.dumps({"error": str(e)})

            try:
                predictions = model.predict(X)

                scored_rows = []
                for i, row in enumerate(data):
                    scored = dict(row)
                    pred = predictions[i]
                    if model_type == "isolation_forest":
                        scored["_prediction"] = "anomaly" if pred == -1 else "normal"
                        scored["_prediction_raw"] = int(pred)
                    elif model_type == "kmeans":
                        scored["_cluster"] = int(pred)
                    else:
                        scored["_prediction"] = _numpy_safe(pred)
                    scored_rows.append(scored)

                # Also include prediction probabilities for classifiers
                probabilities = None
                if hasattr(model, "predict_proba") and model_type not in ("isolation_forest", "kmeans"):
                    try:
                        proba = model.predict_proba(X)
                        probabilities = proba.tolist()[:200]
                    except Exception:
                        pass

                result: dict[str, Any] = {
                    "model_id": model_id,
                    "model_type": model_type,
                    "scored_count": len(scored_rows),
                    "scored_rows": scored_rows[:200],  # Cap output
                }

                if probabilities:
                    result["prediction_probabilities"] = probabilities

                # Summary stats
                if model_type == "isolation_forest":
                    anomaly_count = int((predictions == -1).sum())
                    result["summary"] = {
                        "anomaly_count": anomaly_count,
                        "normal_count": len(predictions) - anomaly_count,
                        "anomaly_rate": round(anomaly_count / len(predictions), 4),
                    }
                elif model_type == "kmeans":
                    unique, counts = np.unique(predictions, return_counts=True)
                    result["summary"] = {
                        "cluster_sizes": {int(k): int(v) for k, v in zip(unique, counts)},
                    }
                else:
                    unique, counts = np.unique(predictions, return_counts=True)
                    result["summary"] = {
                        "prediction_distribution": {
                            _numpy_safe(k): int(v) for k, v in zip(unique, counts)
                        },
                    }

            except Exception as e:
                logger.error("score_data failed for %s: %s", model_id, e)
                return json.dumps({"error": f"Scoring failed: {e}"})

            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 9: deploy_as_lookup -----

        @beta_tool
        def deploy_as_lookup(
            model_id: str,
            data_json: str,
            app: str = "TA-Splunk_Ninja",
            lookup_name: str = "",
        ) -> str:
            """Deploy a model's predictions as a Splunk lookup CSV. Scores the \
provided data and writes a CSV file to the app's lookups directory. This \
creates a static scoring table that Splunk searches can join against using \
| inputlookup. Returns the lookup filename and sample rows.

            Args:
                model_id: The model ID to use for scoring.
                data_json: JSON array of dicts — historical data to score and \
include in the lookup CSV.
                app: Splunk app to deploy the lookup to. Default "TA-Splunk_Ninja".
                lookup_name: Custom name for the lookup CSV (without .csv \
extension). Defaults to the model_id if not provided.
            """
            import csv
            import io

            # Score the data first
            score_result_json = score_data(model_id, data_json)
            score_result = json.loads(score_result_json)

            if "error" in score_result:
                return json.dumps(score_result)

            scored_rows = score_result.get("scored_rows", [])
            if not scored_rows:
                return json.dumps({"error": "No scored rows produced"})

            # Build CSV
            csv_name = lookup_name or model_id
            if not csv_name.endswith(".csv"):
                csv_name = f"{csv_name}.csv"

            # Determine columns — use all keys from the first scored row
            all_keys = list(scored_rows[0].keys())
            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=all_keys)
            writer.writeheader()
            for row in scored_rows:
                # Ensure all values are strings for CSV
                clean_row = {k: str(v) if v is not None else "" for k, v in row.items()}
                writer.writerow(clean_row)

            csv_content = output.getvalue()

            # Write to the app's lookups directory
            lookup_dir = f"/opt/splunk/etc/apps/{app}/lookups"
            lookup_path = f"{lookup_dir}/{csv_name}"

            try:
                import os
                os.makedirs(lookup_dir, exist_ok=True)
                with open(lookup_path, "w", newline="") as f:
                    f.write(csv_content)
            except Exception as e:
                logger.error("deploy_as_lookup file write failed: %s", e)
                return json.dumps({
                    "error": f"Failed to write lookup CSV: {e}",
                    "path": lookup_path,
                    "note": "Ensure the gateway has write access to the Splunk app lookups directory",
                })

            result = {
                "status": "ok",
                "lookup_name": csv_name,
                "lookup_path": lookup_path,
                "row_count": len(scored_rows),
                "columns": all_keys,
                "sample_rows": scored_rows[:5],
                "spl_usage": f"| inputlookup {csv_name}",
            }
            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 10: write_lifecycle_event -----

        @beta_tool
        def write_lifecycle_event(
            event_type: str,
            model_id: str,
            detail_json: str = "{}",
        ) -> str:
            """Write a model lifecycle event to Splunk via HEC with \
sourcetype=ninja:model:event. Use this to audit training, evaluation, \
promotion, retirement, and scoring events.

            Args:
                event_type: Lifecycle event type — one of: "trained", \
"evaluated", "promoted", "retired", "scored".
                model_id: The model ID this event relates to.
                detail_json: Optional JSON string with additional event \
details (metrics, comparisons, etc.). Default "{}".
            """
            valid_types = ("trained", "evaluated", "promoted", "retired", "scored")
            if event_type not in valid_types:
                return json.dumps({
                    "error": f"Invalid event_type '{event_type}'. Use: {', '.join(valid_types)}"
                })

            try:
                details = json.loads(detail_json)
            except json.JSONDecodeError:
                details = {}

            event = {
                "event_type": event_type,
                "model_id": model_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "module": module_name,
                **details,
            }

            # Include model metadata if available
            meta = meta_cache.get(model_id, {})
            if meta:
                event["model_name"] = meta.get("name", "")
                event["model_type"] = meta.get("model_type", "")
                event["model_version"] = meta.get("version", "")

            try:
                _run_async(
                    hec.send_event(
                        event=event,
                        sourcetype="ninja:model:event",
                    )
                )
            except Exception as e:
                logger.error("write_lifecycle_event HEC send failed: %s", e)
                return json.dumps({
                    "status": "error",
                    "error": f"HEC write failed: {e}",
                })

            return json.dumps({
                "status": "ok",
                "event_type": event_type,
                "model_id": model_id,
                "timestamp": event["timestamp"],
            })

        return [
            pull_training_data,
            train_model,
            evaluate_model,
            register_model,
            list_models,
            compare_models,
            promote_model,
            score_data,
            deploy_as_lookup,
            write_lifecycle_event,
        ]


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def create_ml_lifecycle_agent(
    settings: Settings, splunk: SplunkClient, hec: HECWriter
) -> MLLifecycleAgent:
    """Create and return a configured MLLifecycleAgent instance.

    Called during application startup (in ``main.py``'s lifespan) to
    register the ML lifecycle module with the hook router.
    """
    return MLLifecycleAgent(settings, splunk, hec)
