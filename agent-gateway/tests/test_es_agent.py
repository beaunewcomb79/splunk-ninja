"""Tests for src/agents/es_agent.py (ESAgent).

Covers all 9 tools returned by _make_tools(), the build_context() method,
and agent registration metadata.  Uses mocked SplunkClient and HECWriter
so no live Splunk instance is required.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest

from src.agents.es_agent import (
    ESAgent,
    _ATTACK_STAGES,
    _BEHAVIOR_DIMENSIONS,
    _ENTITY_TYPES,
    _baseline_key,
    _clamp_risk,
    _compute_behavior_vector,
    _score_vector_against_baseline,
)
from src.splunk.models import AlertMetadata, AlertPayload


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_splunk():
    client = MagicMock()
    client.get_kv = AsyncMock(return_value=None)
    client.put_kv = AsyncMock(return_value=None)
    client.list_kv = AsyncMock(return_value=[])
    client.run_query = AsyncMock(return_value=[])
    return client


@pytest.fixture
def mock_hec():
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
    return ESAgent(mock_settings, mock_splunk, mock_hec)


@pytest.fixture
def tools(agent):
    return agent.get_tools()


def _tool_by_name(tools, name: str):
    for t in tools:
        if getattr(t, "__name__", "") == name:
            return t
    raise KeyError(f"No tool named '{name}'")


def _entity_behavior_rows() -> list[dict]:
    """Sample rows with behavior dimension fields."""
    return [
        {
            "login_frequency": "5",
            "data_volume_bytes": "1024",
            "unique_destinations": "3",
            "hour_of_day_entropy": "8",
            "geo_spread": "1",
            "failed_auth_rate": "0.01",
            "privileged_access_rate": "0.0",
            "new_process_rate": "0.5",
        },
        {
            "login_frequency": "7",
            "data_volume_bytes": "2048",
            "unique_destinations": "4",
            "hour_of_day_entropy": "10",
            "geo_spread": "2",
            "failed_auth_rate": "0.02",
            "privileged_access_rate": "0.1",
            "new_process_rate": "0.3",
        },
    ]


def _baseline_stats() -> dict:
    """Baseline dimension_stats for scoring tests."""
    return {
        dim: {"mean": 5.0, "std": 2.0, "count": 30}
        for dim in _BEHAVIOR_DIMENSIONS
    }


# ---------------------------------------------------------------------------
# Registration & metadata
# ---------------------------------------------------------------------------


class TestRegistration:
    def test_module_name(self, agent):
        assert agent.name == "es"

    def test_module_description(self, agent):
        assert "enterprise security" in agent.description.lower() or "threat" in agent.description.lower()

    def test_system_prompt_mentions_mitre(self, agent):
        assert "MITRE" in agent.system_prompt


# ---------------------------------------------------------------------------
# get_tools()
# ---------------------------------------------------------------------------


class TestGetTools:
    def test_tool_count(self, tools):
        """ESAgent exposes exactly 9 tools."""
        assert len(tools) == 9

    def test_tool_names(self, tools):
        names = {t.__name__ for t in tools}
        expected = {
            "build_entity_baseline",
            "score_entity",
            "detect_behavior_anomaly",
            "enrich_notable",
            "analyze_attack_sequence",
            "suggest_threshold_adjustment",
            "get_threat_intel_context",
            "write_es_finding",
            "update_risk_score",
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
    async def test_basic_context(self, agent):
        payload = AlertPayload(
            module="es",
            report_id="es-001",
            search_name="Anomaly Correlation",
            results=[{"user": "jsmith", "action": "login"}],
            params={"request_type": "score_entities", "entity_type": "user", "entity_id": "jsmith"},
            metadata=AlertMetadata(earliest_time="-24h", latest_time="now", result_count=1),
        )
        ctx = await agent.build_context(payload)

        assert "Enterprise Security" in ctx
        assert "jsmith" in ctx
        assert "user" in ctx

    @pytest.mark.asyncio
    async def test_context_attack_sequence(self, agent):
        payload = AlertPayload(
            module="es",
            report_id="es-002",
            search_name="Kill Chain Detection",
            params={"request_type": "attack_sequence"},
        )
        ctx = await agent.build_context(payload)
        assert "attack" in ctx.lower() or "sequence" in ctx.lower()

    @pytest.mark.asyncio
    async def test_context_threshold_tuning(self, agent):
        payload = AlertPayload(
            module="es",
            report_id="es-003",
            search_name="FP Analysis",
            params={"request_type": "tune_thresholds", "correlation_search": "Auth - Brute Force"},
        )
        ctx = await agent.build_context(payload)
        assert "Auth - Brute Force" in ctx

    @pytest.mark.asyncio
    async def test_context_mitre_reference(self, agent):
        payload = AlertPayload(
            module="es",
            report_id="es-004",
            search_name="Mitre Test",
            params={"mitre_technique": "T1078"},
        )
        ctx = await agent.build_context(payload)
        assert "T1078" in ctx


# ---------------------------------------------------------------------------
# Tool: build_entity_baseline
# ---------------------------------------------------------------------------


class TestBuildEntityBaseline:
    def test_invalid_entity_type(self, tools):
        fn = _tool_by_name(tools, "build_entity_baseline")
        out = json.loads(fn(entity_type="firewall", entity_id="fw01"))
        assert "error" in out

    def test_no_data_found(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[])
        fn = _tool_by_name(tools, "build_entity_baseline")
        out = json.loads(fn(entity_type="user", entity_id="jsmith"))
        assert out["status"] == "no_data"

    def test_successful_baseline(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=_entity_behavior_rows())
        fn = _tool_by_name(tools, "build_entity_baseline")
        out = json.loads(fn(entity_type="user", entity_id="jsmith"))

        assert out["status"] == "ok"
        assert out["entity_id"] == "jsmith"
        assert "behavior_vector" in out
        mock_splunk.put_kv.assert_awaited_once()

    def test_kv_write_failure_still_returns_data(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=_entity_behavior_rows())
        mock_splunk.put_kv = AsyncMock(side_effect=RuntimeError("KV write failed"))
        fn = _tool_by_name(tools, "build_entity_baseline")
        out = json.loads(fn(entity_type="host", entity_id="web-01"))

        assert "error" in out
        assert out["baseline_computed"] is True


# ---------------------------------------------------------------------------
# Tool: score_entity
# ---------------------------------------------------------------------------


class TestScoreEntity:
    def test_invalid_entity_type(self, tools):
        fn = _tool_by_name(tools, "score_entity")
        out = json.loads(fn(entity_type="router", entity_id="r1"))
        assert "error" in out

    def test_no_baseline(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        fn = _tool_by_name(tools, "score_entity")
        out = json.loads(fn(entity_type="user", entity_id="unknown_user"))
        assert out["status"] == "no_baseline"

    def test_score_with_current_behavior(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "dimension_stats": _baseline_stats(),
            "built_at": "2024-01-01T00:00:00",
            "data_points": 30,
        })

        current = {dim: 5.0 for dim in _BEHAVIOR_DIMENSIONS}
        fn = _tool_by_name(tools, "score_entity")
        out = json.loads(fn(
            entity_type="user",
            entity_id="jsmith",
            current_behavior_json=json.dumps(current),
        ))

        assert "risk_score" in out
        assert 0 <= out["risk_score"] <= 100
        assert "severity" in out

    def test_highly_anomalous_entity(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "dimension_stats": _baseline_stats(),
            "built_at": "2024-01-01T00:00:00",
            "data_points": 30,
        })

        # Values far from the baseline mean of 5.0
        current = {dim: 100.0 for dim in _BEHAVIOR_DIMENSIONS}
        fn = _tool_by_name(tools, "score_entity")
        out = json.loads(fn(
            entity_type="user",
            entity_id="jsmith",
            current_behavior_json=json.dumps(current),
        ))

        assert out["risk_score"] > 50
        assert out["severity"] in ("medium", "high", "critical")


# ---------------------------------------------------------------------------
# Tool: detect_behavior_anomaly
# ---------------------------------------------------------------------------


class TestDetectBehaviorAnomaly:
    def test_too_few_entities(self, tools):
        fn = _tool_by_name(tools, "detect_behavior_anomaly")
        out = json.loads(fn(behaviors_json=json.dumps([
            {"entity_type": "user", "entity_id": "u1", "login_frequency": 5},
        ])))
        assert "error" in out

    def test_batch_detection(self, tools):
        rng = np.random.default_rng(42)
        behaviors = []
        for i in range(10):
            b = {"entity_type": "user", "entity_id": f"u{i}"}
            for dim in _BEHAVIOR_DIMENSIONS:
                b[dim] = float(rng.normal(5, 1))
            behaviors.append(b)

        # Make one entity very anomalous
        for dim in _BEHAVIOR_DIMENSIONS:
            behaviors[0][dim] = 100.0

        fn = _tool_by_name(tools, "detect_behavior_anomaly")
        out = json.loads(fn(behaviors_json=json.dumps(behaviors)))

        assert out["total_entities"] == 10
        assert out["anomalies_detected"] >= 1

    def test_invalid_json(self, tools):
        fn = _tool_by_name(tools, "detect_behavior_anomaly")
        out = json.loads(fn(behaviors_json="not-json"))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: enrich_notable
# ---------------------------------------------------------------------------


class TestEnrichNotable:
    def test_auto_detect_user_entity(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        notable = {
            "rule_name": "Auth - Brute Force",
            "urgency": "high",
            "user": "jsmith",
        }
        fn = _tool_by_name(tools, "enrich_notable")
        out = json.loads(fn(notable_json=json.dumps(notable)))

        assert out["entity_type"] == "user"
        assert out["entity_id"] == "jsmith"

    def test_no_entity_detected(self, tools):
        notable = {"rule_name": "Generic Alert", "urgency": "medium"}
        fn = _tool_by_name(tools, "enrich_notable")
        out = json.loads(fn(notable_json=json.dumps(notable)))

        assert "error" in out

    def test_enrich_without_baseline(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        notable = {"user": "newuser", "urgency": "medium"}
        fn = _tool_by_name(tools, "enrich_notable")
        out = json.loads(fn(notable_json=json.dumps(notable)))

        assert out["baseline_available"] is False
        assert out["ml_risk_score"] == 50

    def test_enrich_with_baseline(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "dimension_stats": _baseline_stats(),
            "built_at": "2024-01-01T00:00:00",
            "data_points": 30,
        })
        notable = {
            "user": "jsmith",
            "urgency": "medium",
            "login_frequency": "5",
        }
        fn = _tool_by_name(tools, "enrich_notable")
        out = json.loads(fn(
            notable_json=json.dumps(notable),
            entity_type="user",
            entity_id="jsmith",
        ))

        assert out["baseline_available"] is True
        assert "ml_risk_score" in out
        assert "ml_recommended_urgency" in out


# ---------------------------------------------------------------------------
# Tool: analyze_attack_sequence
# ---------------------------------------------------------------------------


class TestAnalyzeAttackSequence:
    def test_too_few_events(self, tools):
        fn = _tool_by_name(tools, "analyze_attack_sequence")
        out = json.loads(fn(events_json=json.dumps([
            {"_time": "1700000000", "action": "scan"},
        ])))
        assert out["pattern_detected"] is False

    def test_no_stage_match(self, tools):
        events = [
            {"_time": "1700000001", "action": "normal_activity"},
            {"_time": "1700000002", "action": "another_normal_thing"},
        ]
        fn = _tool_by_name(tools, "analyze_attack_sequence")
        out = json.loads(fn(events_json=json.dumps(events)))
        assert out["pattern_detected"] is False

    def test_multi_stage_detected(self, tools):
        events = [
            {"_time": "1700000001", "action": "scan", "category": "reconnaissance"},
            {"_time": "1700000002", "action": "brute force", "mitre_technique": "T1110"},
            {"_time": "1700000003", "action": "psexec", "category": "lateral_movement"},
            {"_time": "1700000004", "action": "exfiltration upload", "mitre_technique": "T1041"},
        ]
        fn = _tool_by_name(tools, "analyze_attack_sequence")
        out = json.loads(fn(events_json=json.dumps(events)))

        assert out["pattern_detected"] is True
        assert out["stage_count"] >= 2
        assert out["confidence"] > 0.3

    def test_invalid_json(self, tools):
        fn = _tool_by_name(tools, "analyze_attack_sequence")
        out = json.loads(fn(events_json="bad"))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: suggest_threshold_adjustment
# ---------------------------------------------------------------------------


class TestSuggestThresholdAdjustment:
    def test_high_fp_rate(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[{
            "total_notables": "100",
            "false_positives": "60",
            "true_positives": "20",
            "avg_risk_score": "45",
            "std_risk_score": "10",
            "min_risk_score": "20",
            "max_risk_score": "80",
        }])
        fn = _tool_by_name(tools, "suggest_threshold_adjustment")
        out = json.loads(fn(correlation_search="Auth - Brute Force"))

        assert out["action"] == "tighten"
        assert out["false_positive_rate"] > 0.5

    def test_well_calibrated(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[{
            "total_notables": "50",
            "false_positives": "5",
            "true_positives": "30",
            "avg_risk_score": "60",
            "std_risk_score": "15",
            "min_risk_score": "30",
            "max_risk_score": "90",
        }])
        fn = _tool_by_name(tools, "suggest_threshold_adjustment")
        out = json.loads(fn(correlation_search="Good Search"))

        assert out["action"] == "keep"

    def test_no_data(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[])
        fn = _tool_by_name(tools, "suggest_threshold_adjustment")
        out = json.loads(fn(correlation_search="Empty Search"))

        assert out["status"] == "no_data"


# ---------------------------------------------------------------------------
# Tool: get_threat_intel_context
# ---------------------------------------------------------------------------


class TestGetThreatIntelContext:
    def test_invalid_type(self, tools):
        fn = _tool_by_name(tools, "get_threat_intel_context")
        out = json.loads(fn(indicator="1.2.3.4", indicator_type="url"))
        assert "error" in out

    def test_no_intel_found(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[])
        fn = _tool_by_name(tools, "get_threat_intel_context")
        out = json.loads(fn(indicator="8.8.8.8", indicator_type="ip"))
        assert out["found"] is False

    def test_intel_found(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[
            {"ip": "1.2.3.4", "threat_key": "apt29", "weight": "8",
             "threat_category": "apt", "description": "Known C2 IP"},
        ])
        fn = _tool_by_name(tools, "get_threat_intel_context")
        out = json.loads(fn(indicator="1.2.3.4", indicator_type="ip"))

        assert out["found"] is True
        assert out["threat_severity"] == "critical"
        assert out["max_weight"] == 8


# ---------------------------------------------------------------------------
# Tool: write_es_finding
# ---------------------------------------------------------------------------


class TestWriteEsFinding:
    def test_successful_write(self, tools, mock_hec):
        finding = {
            "type": "behavior_anomaly",
            "entity_type": "user",
            "entity_id": "jsmith",
            "severity": "high",
            "description": "Anomalous login pattern detected",
            "evidence": {"z_score": 4.2},
            "recommendation": "Investigate account",
        }
        fn = _tool_by_name(tools, "write_es_finding")
        out = json.loads(fn(finding_json=json.dumps(finding)))

        assert out["status"] == "ok"
        mock_hec.send_event.assert_awaited_once()

    def test_missing_required_keys(self, tools):
        fn = _tool_by_name(tools, "write_es_finding")
        out = json.loads(fn(finding_json=json.dumps({"type": "test"})))
        assert "error" in out

    def test_risk_sourcetype(self, tools, mock_hec):
        finding = {
            "type": "entity_risk",
            "severity": "medium",
            "description": "Risk update",
        }
        fn = _tool_by_name(tools, "write_es_finding")
        fn(finding_json=json.dumps(finding))
        call_kwargs = mock_hec.send_event.call_args[1]
        assert call_kwargs["sourcetype"] == "ninja:es:risk"


# ---------------------------------------------------------------------------
# Tool: update_risk_score
# ---------------------------------------------------------------------------


class TestUpdateRiskScore:
    def test_valid_risk_update(self, tools, mock_hec):
        fn = _tool_by_name(tools, "update_risk_score")
        out = json.loads(fn(
            risk_object="jsmith",
            risk_object_type="user",
            risk_score=75.0,
            risk_message="Anomalous behavior detected",
            mitre_technique="T1078 - Valid Accounts",
        ))

        assert out["status"] == "ok"
        assert out["risk_score"] == 75.0
        mock_hec.send_event.assert_awaited_once()

    def test_invalid_risk_object_type(self, tools):
        fn = _tool_by_name(tools, "update_risk_score")
        out = json.loads(fn(
            risk_object="1.2.3.4",
            risk_object_type="network",
            risk_score=50.0,
            risk_message="Test",
        ))
        assert "error" in out

    def test_risk_score_clamped(self, tools, mock_hec):
        fn = _tool_by_name(tools, "update_risk_score")
        out = json.loads(fn(
            risk_object="host-01",
            risk_object_type="system",
            risk_score=150.0,
            risk_message="Test clamping",
        ))
        assert out["risk_score"] == 100.0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class TestHelpers:
    def test_clamp_risk_within_range(self):
        assert _clamp_risk(50.0) == 50.0

    def test_clamp_risk_below_zero(self):
        assert _clamp_risk(-10.0) == 0.0

    def test_clamp_risk_above_hundred(self):
        assert _clamp_risk(200.0) == 100.0

    def test_baseline_key_format(self):
        key = _baseline_key("user", "jsmith")
        assert key == "es:user:jsmith"

    def test_compute_behavior_vector(self):
        rows = _entity_behavior_rows()
        vector = _compute_behavior_vector(rows)

        assert set(vector.keys()) == set(_BEHAVIOR_DIMENSIONS)
        assert vector["login_frequency"] == pytest.approx(6.0)

    def test_score_vector_normal_behavior(self):
        current = {dim: 5.0 for dim in _BEHAVIOR_DIMENSIONS}
        baseline = _baseline_stats()
        score, dim_scores, explanations = _score_vector_against_baseline(current, baseline)

        assert 0 <= score <= 100
        # With current == mean, z-scores should be 0, so score should be low
        assert score < 20

    def test_score_vector_anomalous_behavior(self):
        # Current is 20 std devs above the mean
        current = {dim: 45.0 for dim in _BEHAVIOR_DIMENSIONS}
        baseline = _baseline_stats()
        score, dim_scores, explanations = _score_vector_against_baseline(current, baseline)

        assert score > 50
        assert len(explanations) > 0

    def test_attack_stages_are_ordered(self):
        """MITRE stages should have a known ordering for progression detection."""
        assert _ATTACK_STAGES.index("reconnaissance") < _ATTACK_STAGES.index("exfiltration")
        assert _ATTACK_STAGES.index("initial_access") < _ATTACK_STAGES.index("lateral_movement")

    def test_entity_types(self):
        assert "user" in _ENTITY_TYPES
        assert "host" in _ENTITY_TYPES
        assert "ip" in _ENTITY_TYPES
