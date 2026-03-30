"""Tests for src/agents/data_quality.py (DataQualityAgent).

Covers all 8 tools returned by _make_tools(), the build_context() method,
and agent registration metadata.  Uses mocked SplunkClient and HECWriter
so no live Splunk instance is required.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.agents.data_quality import DataQualityAgent, _numpy_safe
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
    """Minimal Settings mock."""
    s = MagicMock()
    s.anthropic.api_key = "test-key"
    s.anthropic.model = "claude-sonnet-4-20250514"
    return s


@pytest.fixture
def agent(mock_settings, mock_splunk, mock_hec):
    """Fully wired DataQualityAgent with mocked dependencies."""
    return DataQualityAgent(mock_settings, mock_splunk, mock_hec)


@pytest.fixture
def tools(agent):
    """Convenience: the tool list from _make_tools()."""
    return agent.get_tools()


def _tool_by_name(tools, name: str):
    """Find a tool function by its __name__."""
    for t in tools:
        if getattr(t, "__name__", "") == name:
            return t
    raise KeyError(f"No tool named '{name}' in {[t.__name__ for t in tools]}")


def _sample_results() -> list[dict]:
    """Minimal search result rows for schema profiling."""
    return [
        {"host": "web-01", "status": "200", "bytes": 1024, "response_time": 0.12},
        {"host": "web-02", "status": "404", "bytes": 512, "response_time": 0.45},
        {"host": "web-01", "status": "200", "bytes": 2048, "response_time": 0.08},
        {"host": "web-03", "status": "500", "bytes": 256, "response_time": 1.20},
        {"host": "web-02", "status": "200", "bytes": 768, "response_time": 0.33},
    ]


# ---------------------------------------------------------------------------
# Registration & metadata
# ---------------------------------------------------------------------------


class TestRegistration:
    def test_module_name(self, agent):
        assert agent.name == "data_quality"

    def test_module_description_not_empty(self, agent):
        assert len(agent.description) > 20

    def test_system_prompt_not_empty(self, agent):
        assert len(agent.system_prompt) > 100


# ---------------------------------------------------------------------------
# get_tools()
# ---------------------------------------------------------------------------


class TestGetTools:
    def test_tool_count(self, tools):
        """DataQualityAgent exposes exactly 8 tools."""
        assert len(tools) == 8

    def test_tool_names(self, tools):
        names = {t.__name__ for t in tools}
        expected = {
            "profile_schema",
            "get_schema_baseline",
            "detect_schema_changes",
            "check_null_rates",
            "check_volume",
            "check_cardinality",
            "write_quality_finding",
            "update_schema_baseline",
        }
        assert names == expected

    def test_tools_cached(self, agent):
        """Calling get_tools() twice returns the same list object."""
        t1 = agent.get_tools()
        t2 = agent.get_tools()
        assert t1 is t2


# ---------------------------------------------------------------------------
# build_context()
# ---------------------------------------------------------------------------


class TestBuildContext:
    @pytest.mark.asyncio
    async def test_build_context_basic(self, agent):
        payload = AlertPayload(
            module="data_quality",
            report_id="dq-001",
            search_name="Schema Monitor",
            results=_sample_results(),
            metadata=AlertMetadata(
                earliest_time="-1h",
                latest_time="now",
                result_count=5,
            ),
        )
        ctx = await agent.build_context(payload)

        assert "Data Quality Analysis Request" in ctx
        assert "dq-001" in ctx
        assert "Schema Monitor" in ctx

    @pytest.mark.asyncio
    async def test_build_context_critical_fields(self, agent):
        payload = AlertPayload(
            module="data_quality",
            report_id="dq-002",
            search_name="Monitor",
            params={"critical_fields": "src_ip,dest_ip"},
        )
        ctx = await agent.build_context(payload)
        assert "critical_fields" in ctx.lower() or "src_ip" in ctx

    @pytest.mark.asyncio
    async def test_build_context_null_threshold(self, agent):
        payload = AlertPayload(
            module="data_quality",
            report_id="dq-003",
            search_name="Monitor",
            params={"null_threshold": 15},
        )
        ctx = await agent.build_context(payload)
        assert "15" in ctx


# ---------------------------------------------------------------------------
# Tool: profile_schema
# ---------------------------------------------------------------------------


class TestProfileSchema:
    def test_profile_valid_results(self, tools):
        fn = _tool_by_name(tools, "profile_schema")
        out = json.loads(fn(results_json=json.dumps(_sample_results())))

        assert out["event_count"] == 5
        assert out["total_fields"] >= 4
        assert "field_hash" in out
        assert isinstance(out["field_summary"], list)

    def test_profile_empty_list(self, tools):
        fn = _tool_by_name(tools, "profile_schema")
        out = json.loads(fn(results_json="[]"))

        assert out["event_count"] == 0
        assert out["total_fields"] == 0

    def test_profile_invalid_json(self, tools):
        fn = _tool_by_name(tools, "profile_schema")
        out = json.loads(fn(results_json="not-json"))
        assert "error" in out

    def test_profile_non_list_json(self, tools):
        fn = _tool_by_name(tools, "profile_schema")
        out = json.loads(fn(results_json='{"key": "value"}'))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: get_schema_baseline
# ---------------------------------------------------------------------------


class TestGetSchemaBaseline:
    def test_baseline_not_found(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        fn = _tool_by_name(tools, "get_schema_baseline")
        out = json.loads(fn(report_id="dq-001"))

        assert out["exists"] is False
        assert "first run" in out.get("message", "").lower() or "no schema" in out.get("message", "").lower()

    def test_baseline_found(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "profiles": [{"name": "host"}],
            "event_count": 100,
        })
        fn = _tool_by_name(tools, "get_schema_baseline")
        out = json.loads(fn(report_id="dq-001"))

        assert out["exists"] is True
        assert "profiles" in out

    def test_baseline_kv_error(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(side_effect=RuntimeError("connection refused"))
        fn = _tool_by_name(tools, "get_schema_baseline")
        out = json.loads(fn(report_id="dq-001"))

        assert out["exists"] is False
        assert "error" in out

    def test_baseline_auto_prefix(self, tools, mock_splunk):
        """Report ID without 'quality:' prefix gets it added automatically."""
        mock_splunk.get_kv = AsyncMock(return_value=None)
        fn = _tool_by_name(tools, "get_schema_baseline")
        fn(report_id="myreport")
        call_args = mock_splunk.get_kv.call_args
        assert call_args[0][1] == "quality:myreport"


# ---------------------------------------------------------------------------
# Tool: detect_schema_changes
# ---------------------------------------------------------------------------


class TestDetectSchemaChanges:
    def _baseline(self):
        return [
            {"name": "host", "field_type": "categorical", "count": 50,
             "null_count": 0, "null_rate": 0.0, "cardinality": 3},
            {"name": "bytes", "field_type": "numeric", "count": 50,
             "null_count": 0, "null_rate": 0.0, "cardinality": 0},
        ]

    def _current_with_new_field(self):
        base = self._baseline()
        base.append({
            "name": "new_field", "field_type": "text", "count": 50,
            "null_count": 0, "null_rate": 0.0, "cardinality": 10,
        })
        return base

    def test_no_changes(self, tools):
        fn = _tool_by_name(tools, "detect_schema_changes")
        b = json.dumps(self._baseline())
        out = json.loads(fn(baseline_json=b, current_json=b))

        assert out["summary"]["total_issues"] == 0

    def test_new_field_detected(self, tools):
        fn = _tool_by_name(tools, "detect_schema_changes")
        out = json.loads(fn(
            baseline_json=json.dumps(self._baseline()),
            current_json=json.dumps(self._current_with_new_field()),
        ))

        assert "new_field" in out["new_fields"]

    def test_missing_field_detected(self, tools):
        fn = _tool_by_name(tools, "detect_schema_changes")
        current = [p for p in self._baseline() if p["name"] != "bytes"]
        out = json.loads(fn(
            baseline_json=json.dumps(self._baseline()),
            current_json=json.dumps(current),
        ))

        assert "bytes" in out["missing_fields"]

    def test_invalid_json(self, tools):
        fn = _tool_by_name(tools, "detect_schema_changes")
        out = json.loads(fn(baseline_json="bad", current_json="bad"))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: check_null_rates
# ---------------------------------------------------------------------------


class TestCheckNullRates:
    def test_no_flags_when_stable(self, tools):
        base = [{"name": "host", "null_rate": 0.02}]
        curr = [{"name": "host", "null_rate": 0.03}]
        fn = _tool_by_name(tools, "check_null_rates")
        out = json.loads(fn(
            baseline_json=json.dumps(base),
            current_json=json.dumps(curr),
        ))

        assert out["fields_flagged"] == 0

    def test_flag_when_spike(self, tools):
        base = [{"name": "src_ip", "null_rate": 0.02}]
        curr = [{"name": "src_ip", "null_rate": 0.50}]
        fn = _tool_by_name(tools, "check_null_rates")
        out = json.loads(fn(
            baseline_json=json.dumps(base),
            current_json=json.dumps(curr),
        ))

        assert out["fields_flagged"] >= 1
        assert out["flagged_fields"][0]["field"] == "src_ip"

    def test_custom_threshold(self, tools):
        base = [{"name": "x", "null_rate": 0.0}]
        curr = [{"name": "x", "null_rate": 0.06}]  # 6pp increase
        fn = _tool_by_name(tools, "check_null_rates")

        out_default = json.loads(fn(
            baseline_json=json.dumps(base),
            current_json=json.dumps(curr),
            threshold_pp=10.0,
        ))
        assert out_default["fields_flagged"] == 0

        out_strict = json.loads(fn(
            baseline_json=json.dumps(base),
            current_json=json.dumps(curr),
            threshold_pp=5.0,
        ))
        assert out_strict["fields_flagged"] == 1


# ---------------------------------------------------------------------------
# Tool: check_volume
# ---------------------------------------------------------------------------


class TestCheckVolume:
    def test_normal_volume(self, tools):
        fn = _tool_by_name(tools, "check_volume")
        out = json.loads(fn(baseline_count=1000, current_count=1050, baseline_std=100.0))

        assert out["quality_severity"] == "info"
        assert out["is_drop"] is False

    def test_critical_drop(self, tools):
        fn = _tool_by_name(tools, "check_volume")
        out = json.loads(fn(baseline_count=1000, current_count=100, baseline_std=50.0))

        assert out["quality_severity"] in ("critical", "high")
        assert out["is_drop"] is True

    def test_volume_spike(self, tools):
        fn = _tool_by_name(tools, "check_volume")
        out = json.loads(fn(baseline_count=100, current_count=1000, baseline_std=10.0))

        assert out["is_drop"] is False
        assert out["pct_change"] > 0

    def test_zero_baseline_std(self, tools):
        fn = _tool_by_name(tools, "check_volume")
        out = json.loads(fn(baseline_count=1000, current_count=500, baseline_std=0.0))
        # Should not crash; severity should be "info" because drift is not detected
        # when std==0
        assert "quality_severity" in out


# ---------------------------------------------------------------------------
# Tool: check_cardinality
# ---------------------------------------------------------------------------


class TestCheckCardinality:
    def test_explosion(self, tools):
        base = [{"name": "host", "cardinality": 5}]
        curr = [{"name": "host", "cardinality": 50}]
        fn = _tool_by_name(tools, "check_cardinality")
        out = json.loads(fn(
            baseline_json=json.dumps(base),
            current_json=json.dumps(curr),
        ))

        assert out["explosion_count"] >= 1

    def test_collapse(self, tools):
        base = [{"name": "host", "cardinality": 100}]
        curr = [{"name": "host", "cardinality": 10}]
        fn = _tool_by_name(tools, "check_cardinality")
        out = json.loads(fn(
            baseline_json=json.dumps(base),
            current_json=json.dumps(curr),
        ))

        assert out["collapse_count"] >= 1

    def test_stable_cardinality(self, tools):
        base = [{"name": "status", "cardinality": 5}]
        curr = [{"name": "status", "cardinality": 6}]
        fn = _tool_by_name(tools, "check_cardinality")
        out = json.loads(fn(
            baseline_json=json.dumps(base),
            current_json=json.dumps(curr),
        ))

        assert out["explosion_count"] == 0
        assert out["collapse_count"] == 0

    def test_zero_baseline_cardinality_skipped(self, tools):
        base = [{"name": "x", "cardinality": 0}]
        curr = [{"name": "x", "cardinality": 5}]
        fn = _tool_by_name(tools, "check_cardinality")
        out = json.loads(fn(
            baseline_json=json.dumps(base),
            current_json=json.dumps(curr),
        ))
        # Field with 0 baseline cardinality is skipped
        assert out["fields_checked"] == 0


# ---------------------------------------------------------------------------
# Tool: write_quality_finding
# ---------------------------------------------------------------------------


class TestWriteQualityFinding:
    def test_successful_write(self, tools, mock_hec):
        fn = _tool_by_name(tools, "write_quality_finding")
        finding = {
            "type": "null_rate_spike",
            "field": "src_ip",
            "severity": "high",
            "description": "Null rate jumped from 2% to 44%",
            "evidence": {"baseline_null": 0.02, "current_null": 0.44},
            "recommendation": "Check forwarder config",
        }
        out = json.loads(fn(finding_json=json.dumps(finding)))

        assert out["status"] == "ok"
        assert out["severity"] == "high"
        mock_hec.send_finding.assert_awaited_once()

    def test_missing_required_keys(self, tools):
        fn = _tool_by_name(tools, "write_quality_finding")
        out = json.loads(fn(finding_json=json.dumps({"type": "test"})))
        assert "error" in out
        assert "Missing" in out["error"]

    def test_hec_failure(self, tools, mock_hec):
        mock_hec.send_finding = AsyncMock(side_effect=RuntimeError("HEC down"))
        fn = _tool_by_name(tools, "write_quality_finding")
        finding = {
            "type": "schema_drift",
            "field": "host",
            "severity": "medium",
            "description": "New field appeared",
        }
        out = json.loads(fn(finding_json=json.dumps(finding)))
        assert out["status"] == "error"


# ---------------------------------------------------------------------------
# Tool: update_schema_baseline
# ---------------------------------------------------------------------------


class TestUpdateSchemaBaseline:
    def test_first_run(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        fn = _tool_by_name(tools, "update_schema_baseline")
        schema = {
            "profiles": [{"name": "host"}],
            "event_count": 50,
            "field_hash": "abc123",
            "total_fields": 1,
        }
        out = json.loads(fn(report_id="dq-001", schema_json=json.dumps(schema)))

        assert out["status"] == "ok"
        assert out["run_count"] == 1
        mock_splunk.put_kv.assert_awaited_once()

    def test_subsequent_run_increments_count(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "profiles": [{"name": "host"}],
            "run_count": 5,
            "updated_at": "2024-01-01T00:00:00",
            "volume_history": [100, 110, 105],
        })
        fn = _tool_by_name(tools, "update_schema_baseline")
        schema = {
            "profiles": [{"name": "host"}],
            "event_count": 120,
            "field_hash": "def456",
            "total_fields": 1,
        }
        out = json.loads(fn(report_id="dq-001", schema_json=json.dumps(schema)))

        assert out["status"] == "ok"
        assert out["run_count"] == 6

    def test_kv_write_failure(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        mock_splunk.put_kv = AsyncMock(side_effect=RuntimeError("write failed"))
        fn = _tool_by_name(tools, "update_schema_baseline")
        out = json.loads(fn(
            report_id="dq-001",
            schema_json=json.dumps({"profiles": [], "event_count": 0}),
        ))
        assert out["status"] == "error"


# ---------------------------------------------------------------------------
# Helper: _numpy_safe
# ---------------------------------------------------------------------------


class TestNumpySafe:
    def test_nested_dict(self):
        import numpy as np
        data = {"a": np.int64(42), "b": [np.float64(1.5)]}
        result = _numpy_safe(data)
        assert result == {"a": 42, "b": [1.5]}
        assert type(result["a"]) is int
        assert type(result["b"][0]) is float

    def test_ndarray_to_list(self):
        import numpy as np
        result = _numpy_safe(np.array([1, 2, 3]))
        assert result == [1, 2, 3]
        assert isinstance(result, list)
