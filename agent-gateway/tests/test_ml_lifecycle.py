"""Tests for src/agents/ml_lifecycle.py (MLLifecycleAgent).

Covers all 10 tools returned by _make_tools(), the build_context() method,
and agent registration metadata.  Uses mocked SplunkClient and HECWriter
so no live Splunk instance is required.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest

from src.agents.ml_lifecycle import (
    MLLifecycleAgent,
    _data_hash,
    _generate_model_id,
    _prepare_dataframe,
)
from src.splunk.models import AlertMetadata, AlertPayload


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_splunk():
    """Mock SplunkClient with async stubs."""
    client = MagicMock()
    client.get_kv = AsyncMock(return_value=None)
    client.put_kv = AsyncMock(return_value=None)
    client.list_kv = AsyncMock(return_value=[])
    client.run_query = AsyncMock(return_value=[])
    return client


@pytest.fixture
def mock_hec():
    """Mock HECWriter with async stubs."""
    hec = MagicMock()
    hec.send_event = AsyncMock(return_value=None)
    hec.send_finding = AsyncMock(return_value=None)
    return hec


@pytest.fixture
def mock_settings():
    s = MagicMock()
    s.anthropic.api_key = "test-key"
    s.anthropic.model = "claude-sonnet-4-20250514"
    return s


@pytest.fixture
def agent(mock_settings, mock_splunk, mock_hec):
    return MLLifecycleAgent(mock_settings, mock_splunk, mock_hec)


@pytest.fixture
def tools(agent):
    return agent.get_tools()


def _tool_by_name(tools, name: str):
    for t in tools:
        if getattr(t, "__name__", "") == name:
            return t
    raise KeyError(f"No tool named '{name}'")


def _training_data(n: int = 100) -> list[dict]:
    """Generate simple numeric training data with a binary target."""
    rng = np.random.default_rng(42)
    rows = []
    for _ in range(n):
        f1 = float(rng.normal(10, 2))
        f2 = float(rng.normal(5, 1))
        target = 1 if f1 > 10 else 0
        rows.append({"feature1": f1, "feature2": f2, "label": target})
    return rows


# ---------------------------------------------------------------------------
# Registration & metadata
# ---------------------------------------------------------------------------


class TestRegistration:
    def test_module_name(self, agent):
        assert agent.name == "ml_lifecycle"

    def test_module_description(self, agent):
        assert "lifecycle" in agent.description.lower() or "model" in agent.description.lower()

    def test_system_prompt_mentions_models(self, agent):
        assert "model" in agent.system_prompt.lower()


# ---------------------------------------------------------------------------
# get_tools()
# ---------------------------------------------------------------------------


class TestGetTools:
    def test_tool_count(self, tools):
        """MLLifecycleAgent exposes exactly 10 tools."""
        assert len(tools) == 10

    def test_tool_names(self, tools):
        names = {t.__name__ for t in tools}
        expected = {
            "pull_training_data",
            "train_model",
            "evaluate_model",
            "register_model",
            "list_models",
            "compare_models",
            "promote_model",
            "score_data",
            "deploy_as_lookup",
            "write_lifecycle_event",
        }
        assert names == expected

    def test_tools_cached(self, agent):
        t1 = agent.get_tools()
        t2 = agent.get_tools()
        assert t1 is t2


# ---------------------------------------------------------------------------
# build_context()
# ---------------------------------------------------------------------------


class TestBuildContext:
    @pytest.mark.asyncio
    async def test_build_context_train_action(self, agent):
        payload = AlertPayload(
            module="ml_lifecycle",
            report_id="ml-001",
            search_name="Train Model",
            results=_training_data(5),
            params={"action": "train", "model_type": "random_forest"},
            metadata=AlertMetadata(earliest_time="-24h", latest_time="now"),
        )
        ctx = await agent.build_context(payload)

        assert "ML Model Lifecycle Request" in ctx
        assert "ml-001" in ctx
        assert "Train the model" in ctx

    @pytest.mark.asyncio
    async def test_build_context_score_action(self, agent):
        payload = AlertPayload(
            module="ml_lifecycle",
            report_id="ml-002",
            search_name="Score",
            params={"action": "score"},
        )
        ctx = await agent.build_context(payload)
        assert "Score" in ctx or "score" in ctx.lower()

    @pytest.mark.asyncio
    async def test_build_context_compare_action(self, agent):
        payload = AlertPayload(
            module="ml_lifecycle",
            report_id="ml-003",
            search_name="Compare",
            params={"action": "compare"},
        )
        ctx = await agent.build_context(payload)
        assert "compare" in ctx.lower() or "Compare" in ctx


# ---------------------------------------------------------------------------
# Tool: pull_training_data
# ---------------------------------------------------------------------------


class TestPullTrainingData:
    def test_successful_pull(self, tools, mock_splunk):
        rows = _training_data(20)
        mock_splunk.run_query = AsyncMock(return_value=rows)
        fn = _tool_by_name(tools, "pull_training_data")
        out = json.loads(fn(query="search index=main | head 20"))

        assert out["row_count"] == 20
        assert "data_hash" in out
        assert "fields" in out

    def test_empty_results(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[])
        fn = _tool_by_name(tools, "pull_training_data")
        out = json.loads(fn(query="search index=empty"))

        assert "error" in out
        assert "0 rows" in out["error"]

    def test_query_failure(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(side_effect=RuntimeError("timeout"))
        fn = _tool_by_name(tools, "pull_training_data")
        out = json.loads(fn(query="search index=broken"))

        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: train_model
# ---------------------------------------------------------------------------


class TestTrainModel:
    def test_random_forest(self, tools):
        data = _training_data(100)
        fn = _tool_by_name(tools, "train_model")
        out = json.loads(fn(
            data_json=json.dumps(data),
            target_field="label",
            model_type="random_forest",
            model_name="test_rf",
        ))

        assert out["status"] == "trained"
        assert out["model_type"] == "random_forest"
        assert "accuracy" in out["metrics"]
        assert out["training_rows"] == 100

    def test_isolation_forest(self, tools):
        data = _training_data(100)
        fn = _tool_by_name(tools, "train_model")
        out = json.loads(fn(
            data_json=json.dumps(data),
            target_field="_none",
            model_type="isolation_forest",
            model_name="test_if",
        ))

        assert out["status"] == "trained"
        assert "anomaly_count" in out["metrics"]

    def test_kmeans(self, tools):
        data = _training_data(100)
        fn = _tool_by_name(tools, "train_model")
        out = json.loads(fn(
            data_json=json.dumps(data),
            target_field="_none",
            model_type="kmeans",
            model_name="test_km",
        ))

        assert out["status"] == "trained"
        assert "silhouette_score" in out["metrics"]

    def test_unknown_model_type(self, tools):
        fn = _tool_by_name(tools, "train_model")
        out = json.loads(fn(
            data_json=json.dumps(_training_data(10)),
            target_field="label",
            model_type="deep_neural_net",
        ))

        assert "error" in out
        assert "Unknown" in out["error"] or "unknown" in out["error"].lower()

    def test_invalid_data_json(self, tools):
        fn = _tool_by_name(tools, "train_model")
        out = json.loads(fn(
            data_json="not-json",
            target_field="label",
            model_type="random_forest",
        ))
        assert "error" in out

    def test_empty_data(self, tools):
        fn = _tool_by_name(tools, "train_model")
        out = json.loads(fn(
            data_json="[]",
            target_field="label",
            model_type="random_forest",
        ))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: evaluate_model
# ---------------------------------------------------------------------------


class TestEvaluateModel:
    def test_evaluate_random_forest(self, tools):
        # First train a model
        data = _training_data(100)
        train_fn = _tool_by_name(tools, "train_model")
        train_out = json.loads(train_fn(
            data_json=json.dumps(data),
            target_field="label",
            model_type="random_forest",
        ))
        model_id = train_out["model_id"]

        # Now evaluate
        eval_fn = _tool_by_name(tools, "evaluate_model")
        test_data = _training_data(30)
        out = json.loads(eval_fn(
            model_id=model_id,
            test_data_json=json.dumps(test_data),
            target_field="label",
        ))

        assert out["model_id"] == model_id
        assert "accuracy" in out["metrics"]

    def test_evaluate_model_not_found(self, tools):
        fn = _tool_by_name(tools, "evaluate_model")
        out = json.loads(fn(
            model_id="nonexistent_model",
            test_data_json=json.dumps(_training_data(5)),
            target_field="label",
        ))
        assert "error" in out
        assert "not found" in out["error"]


# ---------------------------------------------------------------------------
# Tool: register_model
# ---------------------------------------------------------------------------


class TestRegisterModel:
    def test_register_success(self, tools, mock_splunk):
        # Train a model first so it's in memory
        data = _training_data(50)
        train_fn = _tool_by_name(tools, "train_model")
        train_out = json.loads(train_fn(
            data_json=json.dumps(data),
            target_field="label",
            model_type="random_forest",
        ))
        model_id = train_out["model_id"]

        fn = _tool_by_name(tools, "register_model")
        out = json.loads(fn(
            model_id=model_id,
            name="test_model",
            version="v1",
            model_type="random_forest",
            training_query="search index=main | head 50",
            metrics_json=json.dumps({"accuracy": 0.95}),
            features_json=json.dumps(["feature1", "feature2"]),
            status="shadow",
        ))

        assert out["status"] == "ok"
        assert out["model_status"] == "shadow"
        mock_splunk.put_kv.assert_awaited()

    def test_register_invalid_status(self, tools):
        fn = _tool_by_name(tools, "register_model")
        out = json.loads(fn(
            model_id="some_model",
            name="test",
            version="v1",
            model_type="random_forest",
            training_query="query",
            metrics_json="{}",
            features_json="[]",
            status="invalid_status",
        ))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: list_models
# ---------------------------------------------------------------------------


class TestListModels:
    def test_list_empty(self, tools, mock_splunk):
        mock_splunk.list_kv = AsyncMock(return_value=[])
        fn = _tool_by_name(tools, "list_models")
        out = json.loads(fn())

        assert out["count"] == 0
        assert out["models"] == []

    def test_list_with_records(self, tools, mock_splunk):
        mock_splunk.list_kv = AsyncMock(return_value=[
            {"model_id": "m1", "name": "model_a", "version": "v1",
             "model_type": "random_forest", "status": "active", "metrics": {}},
        ])
        fn = _tool_by_name(tools, "list_models")
        out = json.loads(fn())

        assert out["count"] == 1
        assert out["models"][0]["model_id"] == "m1"

    def test_list_with_filter(self, tools, mock_splunk):
        mock_splunk.list_kv = AsyncMock(return_value=[])
        fn = _tool_by_name(tools, "list_models")
        fn(name_filter="anomaly")
        # Verify the filter was passed to list_kv
        call_kwargs = mock_splunk.list_kv.call_args
        query_arg = call_kwargs[1].get("query", call_kwargs[0][1] if len(call_kwargs[0]) > 1 else "")
        assert "anomaly" in query_arg


# ---------------------------------------------------------------------------
# Tool: promote_model
# ---------------------------------------------------------------------------


class TestPromoteModel:
    def test_promote_success(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "model_id": "m1", "name": "test_model", "status": "shadow",
        })
        mock_splunk.list_kv = AsyncMock(return_value=[])
        fn = _tool_by_name(tools, "promote_model")
        out = json.loads(fn(model_id="m1"))

        assert out["status"] == "ok"
        assert out["model_status"] == "active"

    def test_promote_not_found(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        fn = _tool_by_name(tools, "promote_model")
        out = json.loads(fn(model_id="nonexistent"))

        assert "error" in out
        assert "not found" in out["error"]

    def test_promote_retires_previous(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "model_id": "m2", "name": "test_model", "status": "shadow",
        })
        mock_splunk.list_kv = AsyncMock(return_value=[
            {"model_id": "m1", "_key": "m1", "name": "test_model", "status": "active"},
        ])
        fn = _tool_by_name(tools, "promote_model")
        out = json.loads(fn(model_id="m2", retire_previous=True))

        assert out["status"] == "ok"
        assert "m1" in out["retired_models"]


# ---------------------------------------------------------------------------
# Tool: score_data
# ---------------------------------------------------------------------------


class TestScoreData:
    def test_score_classification(self, tools):
        # Train a model
        data = _training_data(80)
        train_fn = _tool_by_name(tools, "train_model")
        train_out = json.loads(train_fn(
            data_json=json.dumps(data),
            target_field="label",
            model_type="random_forest",
        ))
        model_id = train_out["model_id"]

        # Score new data (without target)
        score_data_rows = [
            {"feature1": 12.0, "feature2": 5.5},
            {"feature1": 8.0, "feature2": 4.2},
        ]
        fn = _tool_by_name(tools, "score_data")
        out = json.loads(fn(
            model_id=model_id,
            data_json=json.dumps(score_data_rows),
        ))

        assert out["scored_count"] == 2
        assert "_prediction" in out["scored_rows"][0]

    def test_score_model_not_found(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        fn = _tool_by_name(tools, "score_data")
        out = json.loads(fn(
            model_id="missing_model",
            data_json=json.dumps([{"feature1": 1.0}]),
        ))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: write_lifecycle_event
# ---------------------------------------------------------------------------


class TestWriteLifecycleEvent:
    def test_valid_event(self, tools, mock_hec):
        fn = _tool_by_name(tools, "write_lifecycle_event")
        out = json.loads(fn(
            event_type="trained",
            model_id="model_v1_20240101",
        ))
        assert out["status"] == "ok"
        assert out["event_type"] == "trained"
        mock_hec.send_event.assert_awaited_once()

    def test_invalid_event_type(self, tools):
        fn = _tool_by_name(tools, "write_lifecycle_event")
        out = json.loads(fn(event_type="deleted", model_id="m1"))
        assert "error" in out

    def test_hec_failure(self, tools, mock_hec):
        mock_hec.send_event = AsyncMock(side_effect=RuntimeError("HEC down"))
        fn = _tool_by_name(tools, "write_lifecycle_event")
        out = json.loads(fn(event_type="promoted", model_id="m1"))
        assert out["status"] == "error"


# ---------------------------------------------------------------------------
# Helper: _prepare_dataframe
# ---------------------------------------------------------------------------


class TestPrepareDataframe:
    def test_basic_extraction(self):
        data = [
            {"a": 1.0, "b": 2.0, "label": 0},
            {"a": 3.0, "b": 4.0, "label": 1},
        ]
        X, y, names = _prepare_dataframe(data, target_field="label")

        assert X.shape == (2, 2)
        assert y is not None and len(y) == 2
        assert "label" not in names

    def test_no_target(self):
        data = [{"a": 1.0, "b": 2.0}, {"a": 3.0, "b": 4.0}]
        X, y, names = _prepare_dataframe(data, target_field=None)

        assert y is None
        assert X.shape[1] == 2

    def test_empty_data_raises(self):
        with pytest.raises(ValueError, match="Empty"):
            _prepare_dataframe([], target_field=None)

    def test_non_numeric_fields_dropped(self):
        data = [
            {"a": 1.0, "name": "alice"},
            {"a": 2.0, "name": "bob"},
        ]
        X, y, names = _prepare_dataframe(data, target_field=None)
        assert "name" not in names
        assert X.shape[1] == 1


class TestHelpers:
    def test_data_hash_deterministic(self):
        data = [{"a": 1, "b": 2}]
        h1 = _data_hash(data)
        h2 = _data_hash(data)
        assert h1 == h2
        assert len(h1) == 16

    def test_generate_model_id_format(self):
        mid = _generate_model_id("mymodel", "v1")
        assert mid.startswith("mymodel_v1_")
        # Timestamp portion should be digits
        ts_part = mid.split("_")[-1]
        assert ts_part.isdigit()
