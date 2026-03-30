"""Tests for src/agents/feedback.py (FeedbackAgent).

Covers all 8 tools returned by _make_tools(), the build_context() method,
set_router(), and agent registration metadata.  Uses mocked SplunkClient,
HECWriter, and HookRouter so no live Splunk instance is required.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.agents.feedback import FeedbackAgent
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
    # For create_saved_search REST API call path
    client._client = MagicMock()
    client._client.post = AsyncMock(return_value=None)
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
def mock_router():
    router = MagicMock()
    router.dispatch = AsyncMock(return_value="task-001")
    return router


@pytest.fixture
def agent(mock_settings, mock_splunk, mock_hec, mock_router):
    a = FeedbackAgent(mock_settings, mock_splunk, mock_hec)
    a.set_router(mock_router)
    return a


@pytest.fixture
def agent_no_router(mock_settings, mock_splunk, mock_hec):
    """Agent without a router configured."""
    return FeedbackAgent(mock_settings, mock_splunk, mock_hec)


@pytest.fixture
def tools(agent):
    return agent.get_tools()


@pytest.fixture
def tools_no_router(agent_no_router):
    return agent_no_router.get_tools()


def _tool_by_name(tools, name: str):
    for t in tools:
        if getattr(t, "__name__", "") == name:
            return t
    raise KeyError(f"No tool named '{name}'")


def _sample_grouped_findings() -> dict:
    """Simulate the output of query_recent_findings (grouped structure)."""
    return {
        "total_findings": 5,
        "time_range": "-24h",
        "min_severity": "medium",
        "module_filter": "all",
        "severity_counts": {"medium": 3, "high": 2},
        "grouped_findings": {
            "drift": {
                "report-http-status": [
                    {
                        "module": "drift",
                        "report_id": "report-http-status",
                        "finding_type": "distribution_drift",
                        "field": "status_code",
                        "severity": "medium",
                        "description": "Status code distribution shifted",
                    },
                    {
                        "module": "drift",
                        "report_id": "report-http-status",
                        "finding_type": "mean_shift",
                        "field": "response_time",
                        "severity": "high",
                        "description": "Response time mean increased",
                    },
                ],
            },
            "data_quality": {
                "report-http-status": [
                    {
                        "module": "data_quality",
                        "report_id": "report-http-status",
                        "finding_type": "null_rate_spike",
                        "field": "src_ip",
                        "severity": "high",
                        "description": "src_ip null rate jumped",
                    },
                ],
            },
        },
    }


# ---------------------------------------------------------------------------
# Registration & metadata
# ---------------------------------------------------------------------------


class TestRegistration:
    def test_module_name(self, agent):
        assert agent.name == "feedback"

    def test_module_description(self, agent):
        assert "meta-agent" in agent.description.lower() or "feedback" in agent.description.lower()

    def test_system_prompt_mentions_immune_system(self, agent):
        assert "immune" in agent.system_prompt.lower() or "feedback" in agent.system_prompt.lower()


# ---------------------------------------------------------------------------
# set_router()
# ---------------------------------------------------------------------------


class TestSetRouter:
    def test_set_router_clears_tool_cache(self, agent_no_router, mock_router):
        """Setting a router forces tools to be rebuilt on next get_tools()."""
        tools_before = agent_no_router.get_tools()
        agent_no_router.set_router(mock_router)
        tools_after = agent_no_router.get_tools()
        # Should be new list objects since cache was cleared
        assert tools_before is not tools_after


# ---------------------------------------------------------------------------
# get_tools()
# ---------------------------------------------------------------------------


class TestGetTools:
    def test_tool_count(self, tools):
        """FeedbackAgent exposes exactly 8 tools."""
        assert len(tools) == 8

    def test_tool_names(self, tools):
        names = {t.__name__ for t in tools}
        expected = {
            "query_recent_findings",
            "correlate_findings",
            "trigger_model_retrain",
            "pause_model",
            "update_watch_config",
            "create_action_plan",
            "execute_action",
            "write_feedback_event",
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
            module="feedback",
            report_id="fb-001",
            search_name="Feedback Review",
            params={"time_range": "-12h", "min_severity": "low"},
        )
        ctx = await agent.build_context(payload)

        assert "Feedback Loop Review" in ctx
        assert "-12h" in ctx

    @pytest.mark.asyncio
    async def test_context_with_dry_run(self, agent):
        payload = AlertPayload(
            module="feedback",
            report_id="fb-002",
            search_name="Dry Run",
            params={"dry_run": True},
        )
        ctx = await agent.build_context(payload)
        assert "dry_run" in ctx.lower()

    @pytest.mark.asyncio
    async def test_context_with_force_actions(self, agent):
        payload = AlertPayload(
            module="feedback",
            report_id="fb-003",
            search_name="Force",
            params={"force_actions": True},
        )
        ctx = await agent.build_context(payload)
        assert "force_actions" in ctx.lower()

    @pytest.mark.asyncio
    async def test_context_with_module_filter(self, agent):
        payload = AlertPayload(
            module="feedback",
            report_id="fb-004",
            search_name="Filter",
            params={"module_filter": "drift"},
        )
        ctx = await agent.build_context(payload)
        assert "drift" in ctx


# ---------------------------------------------------------------------------
# Tool: query_recent_findings
# ---------------------------------------------------------------------------


class TestQueryRecentFindings:
    def test_successful_query(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[
            {"module": "drift", "report_id": "rpt-1", "severity": "medium",
             "finding_type": "distribution_drift", "field": "status"},
        ])
        fn = _tool_by_name(tools, "query_recent_findings")
        out = json.loads(fn())

        assert out["total_findings"] == 1

    def test_query_failure(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(side_effect=RuntimeError("Splunk down"))
        fn = _tool_by_name(tools, "query_recent_findings")
        out = json.loads(fn())

        assert "error" in out

    def test_custom_time_range(self, tools, mock_splunk):
        mock_splunk.run_query = AsyncMock(return_value=[])
        fn = _tool_by_name(tools, "query_recent_findings")
        out = json.loads(fn(time_range="-7d", min_severity="high"))

        assert out["time_range"] == "-7d"
        assert out["min_severity"] == "high"


# ---------------------------------------------------------------------------
# Tool: correlate_findings
# ---------------------------------------------------------------------------


class TestCorrelateFindings:
    def test_cross_module_correlation(self, tools):
        fn = _tool_by_name(tools, "correlate_findings")
        out = json.loads(fn(findings_json=json.dumps(_sample_grouped_findings())))

        assert out["total_correlations"] >= 1
        # Should detect a pipeline_problem pattern (drift + data_quality)
        patterns = [c["pattern"] for c in out["correlations"]]
        assert "pipeline_problem" in patterns

    def test_no_correlations(self, tools):
        data = {
            "grouped_findings": {
                "drift": {
                    "rpt-1": [
                        {"module": "drift", "severity": "medium",
                         "finding_type": "distribution_drift", "field": "x"},
                    ],
                },
            },
        }
        fn = _tool_by_name(tools, "correlate_findings")
        out = json.loads(fn(findings_json=json.dumps(data)))

        # Single-module single-report with few findings should yield 0 correlations
        assert out["total_correlations"] == 0

    def test_multi_field_drift_pattern(self, tools):
        """3+ drifted fields in same report triggers upstream_change pattern."""
        data = {
            "grouped_findings": {
                "drift": {
                    "rpt-1": [
                        {"module": "drift", "finding_type": "distribution_drift",
                         "field": f"field_{i}", "severity": "medium"}
                        for i in range(4)
                    ],
                },
            },
        }
        fn = _tool_by_name(tools, "correlate_findings")
        out = json.loads(fn(findings_json=json.dumps(data)))

        patterns = [c["pattern"] for c in out["correlations"]]
        assert "upstream_change" in patterns

    def test_noisy_threshold_pattern(self, tools):
        """5+ findings mostly info/low triggers noisy_threshold pattern."""
        data = {
            "grouped_findings": {
                "drift": {
                    "rpt-1": [
                        {"module": "drift", "finding_type": "volume_drift",
                         "field": f"f{i}", "severity": "info"}
                        for i in range(6)
                    ],
                },
            },
        }
        fn = _tool_by_name(tools, "correlate_findings")
        out = json.loads(fn(findings_json=json.dumps(data)))

        patterns = [c["pattern"] for c in out["correlations"]]
        assert "noisy_threshold" in patterns

    def test_invalid_json(self, tools):
        fn = _tool_by_name(tools, "correlate_findings")
        out = json.loads(fn(findings_json="not-json"))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: trigger_model_retrain
# ---------------------------------------------------------------------------


class TestTriggerModelRetrain:
    def test_successful_dispatch(self, tools, mock_router):
        fn = _tool_by_name(tools, "trigger_model_retrain")
        out = json.loads(fn(
            model_id="anomaly_v1",
            reason="Training data drift detected",
        ))

        assert out["status"] == "ok"
        assert out["action"] == "retrain_dispatched"
        assert out["task_id"] == "task-001"
        mock_router.dispatch.assert_awaited_once()

    def test_no_router(self, tools_no_router):
        fn = _tool_by_name(tools_no_router, "trigger_model_retrain")
        out = json.loads(fn(model_id="m1", reason="test"))

        assert out["status"] == "error"
        assert "Router not available" in out["error"]

    def test_dispatch_failure(self, tools, mock_router):
        mock_router.dispatch = AsyncMock(side_effect=RuntimeError("dispatch failed"))
        fn = _tool_by_name(tools, "trigger_model_retrain")
        out = json.loads(fn(model_id="m1", reason="test"))

        assert out["status"] == "error"


# ---------------------------------------------------------------------------
# Tool: pause_model
# ---------------------------------------------------------------------------


class TestPauseModel:
    def test_successful_pause(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "model_id": "m1", "name": "test_model", "status": "active",
        })
        fn = _tool_by_name(tools, "pause_model")
        out = json.loads(fn(model_id="m1", reason="Data quality issue"))

        assert out["status"] == "ok"
        assert out["action"] == "model_paused"
        assert out["previous_status"] == "active"
        mock_splunk.put_kv.assert_awaited_once()

    def test_model_not_found(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        fn = _tool_by_name(tools, "pause_model")
        out = json.loads(fn(model_id="nonexistent", reason="test"))

        assert out["status"] == "error"
        assert "not found" in out["error"]

    def test_kv_read_failure(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(side_effect=RuntimeError("KV down"))
        fn = _tool_by_name(tools, "pause_model")
        out = json.loads(fn(model_id="m1", reason="test"))

        assert out["status"] == "error"


# ---------------------------------------------------------------------------
# Tool: update_watch_config
# ---------------------------------------------------------------------------


class TestUpdateWatchConfig:
    def test_successful_update(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "report_id": "rpt-1",
            "_key": "rpt-1",
            "threshold": 0.5,
        })
        fn = _tool_by_name(tools, "update_watch_config")
        out = json.loads(fn(
            report_id="rpt-1",
            changes_json=json.dumps({"threshold": 0.8, "notes": "Raised to reduce FPs"}),
        ))

        assert out["status"] == "ok"
        assert out["changes_applied"]["threshold"] == 0.8

    def test_disallowed_fields(self, tools):
        fn = _tool_by_name(tools, "update_watch_config")
        out = json.loads(fn(
            report_id="rpt-1",
            changes_json=json.dumps({"dangerous_field": "bad_value"}),
        ))
        assert "error" in out
        assert "Disallowed" in out["error"]

    def test_new_config_created(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value=None)
        fn = _tool_by_name(tools, "update_watch_config")
        out = json.loads(fn(
            report_id="new-watch",
            changes_json=json.dumps({"enabled": True}),
        ))

        assert out["status"] == "ok"
        mock_splunk.put_kv.assert_awaited_once()

    def test_invalid_json(self, tools):
        fn = _tool_by_name(tools, "update_watch_config")
        out = json.loads(fn(report_id="rpt-1", changes_json="not-json"))
        assert "error" in out


# ---------------------------------------------------------------------------
# Tool: create_action_plan
# ---------------------------------------------------------------------------


class TestCreateActionPlan:
    def test_plan_from_correlations(self, tools):
        corr_data = {
            "correlations": [
                {
                    "correlation_id": "corr_rpt1_pipeline_problem",
                    "report_id": "rpt-1",
                    "pattern": "pipeline_problem",
                    "modules_involved": ["drift", "data_quality"],
                    "finding_count": 3,
                    "combined_severity": "high",
                    "recommended_action": "retrain_model",
                    "explanation": "Pipeline problem detected",
                },
            ],
        }
        fn = _tool_by_name(tools, "create_action_plan")
        out = json.loads(fn(correlations_json=json.dumps(corr_data)))

        assert out["total_actions"] >= 1
        action_types = [a["action_type"] for a in out["action_plan"]]
        assert "retrain_model" in action_types

    def test_empty_correlations(self, tools):
        fn = _tool_by_name(tools, "create_action_plan")
        out = json.loads(fn(correlations_json=json.dumps({"correlations": []})))

        assert out["action_plan"] == []

    def test_pipeline_problem_adds_pause(self, tools):
        """High severity pipeline_problem should add both pause and retrain."""
        corr_data = {
            "correlations": [
                {
                    "correlation_id": "c1",
                    "report_id": "rpt-1",
                    "pattern": "pipeline_problem",
                    "combined_severity": "high",
                    "recommended_action": "retrain_model",
                    "explanation": "Pipeline broken",
                    "finding_count": 3,
                    "modules_involved": ["drift", "data_quality"],
                },
            ],
        }
        fn = _tool_by_name(tools, "create_action_plan")
        out = json.loads(fn(correlations_json=json.dumps(corr_data)))

        action_types = [a["action_type"] for a in out["action_plan"]]
        assert "pause_model" in action_types
        assert "retrain_model" in action_types

    def test_priority_ordering(self, tools):
        """Actions should be sorted by priority (1 = highest)."""
        corr_data = {
            "correlations": [
                {
                    "correlation_id": "c1",
                    "report_id": "rpt-1",
                    "pattern": "noisy_threshold",
                    "combined_severity": "low",
                    "recommended_action": "adjust_threshold",
                    "explanation": "Noisy",
                    "finding_count": 1,
                    "modules_involved": ["drift"],
                },
                {
                    "correlation_id": "c2",
                    "report_id": "rpt-2",
                    "pattern": "pipeline_problem",
                    "combined_severity": "critical",
                    "recommended_action": "retrain_model",
                    "explanation": "Critical issue",
                    "finding_count": 5,
                    "modules_involved": ["drift", "data_quality"],
                },
            ],
        }
        fn = _tool_by_name(tools, "create_action_plan")
        out = json.loads(fn(correlations_json=json.dumps(corr_data)))

        priorities = [a["priority"] for a in out["action_plan"]]
        assert priorities == sorted(priorities)


# ---------------------------------------------------------------------------
# Tool: execute_action
# ---------------------------------------------------------------------------


class TestExecuteAction:
    def test_execute_notify(self, tools, mock_hec):
        action = {
            "action_type": "notify",
            "target": "rpt-1",
            "params": {"severity": "medium", "modules_involved": ["drift"]},
            "justification": "Cross-module pattern detected",
        }
        fn = _tool_by_name(tools, "execute_action")
        out = json.loads(fn(action_json=json.dumps(action)))

        assert out["status"] == "ok"
        mock_hec.send_event.assert_awaited()

    def test_execute_unknown_action(self, tools):
        action = {
            "action_type": "delete_everything",
            "target": "rpt-1",
        }
        fn = _tool_by_name(tools, "execute_action")
        out = json.loads(fn(action_json=json.dumps(action)))

        assert out["status"] == "error"
        assert "Unknown" in out["outcome"]["error"] or "unknown" in out["outcome"]["error"].lower()

    def test_execute_missing_action_type(self, tools):
        fn = _tool_by_name(tools, "execute_action")
        out = json.loads(fn(action_json=json.dumps({"target": "rpt-1"})))
        assert "error" in out

    def test_execute_missing_target(self, tools):
        fn = _tool_by_name(tools, "execute_action")
        out = json.loads(fn(action_json=json.dumps({"action_type": "notify"})))
        assert "error" in out

    def test_execute_retrain(self, tools, mock_router):
        action = {
            "action_type": "retrain_model",
            "target": "model_v1",
            "justification": "Data drift detected",
        }
        fn = _tool_by_name(tools, "execute_action")
        out = json.loads(fn(action_json=json.dumps(action)))

        assert out["status"] == "ok"
        mock_router.dispatch.assert_awaited()

    def test_execute_pause(self, tools, mock_splunk):
        mock_splunk.get_kv = AsyncMock(return_value={
            "model_id": "m1", "status": "active",
        })
        action = {
            "action_type": "pause_model",
            "target": "m1",
            "justification": "Quality issue",
        }
        fn = _tool_by_name(tools, "execute_action")
        out = json.loads(fn(action_json=json.dumps(action)))

        assert out["status"] == "ok"


# ---------------------------------------------------------------------------
# Tool: write_feedback_event
# ---------------------------------------------------------------------------


class TestWriteFeedbackEvent:
    def test_successful_write(self, tools, mock_hec):
        fn = _tool_by_name(tools, "write_feedback_event")
        out = json.loads(fn(
            trigger_findings_json=json.dumps({"report_id": "rpt-1", "severity": "high"}),
            action_taken="Dispatched retrain for model_v2",
            result_summary="Task dispatched, task_id=task-001",
        ))

        assert out["status"] == "ok"
        assert out["event_written"] is True
        mock_hec.send_event.assert_awaited()

    def test_plain_text_trigger(self, tools, mock_hec):
        """Non-JSON trigger_findings should be accepted as raw text."""
        fn = _tool_by_name(tools, "write_feedback_event")
        out = json.loads(fn(
            trigger_findings_json="Some plain text about findings",
            action_taken="Notified team",
            result_summary="Notification sent",
        ))
        assert out["status"] == "ok"

    def test_hec_failure(self, tools, mock_hec):
        mock_hec.send_event = AsyncMock(side_effect=RuntimeError("HEC down"))
        fn = _tool_by_name(tools, "write_feedback_event")
        out = json.loads(fn(
            trigger_findings_json="{}",
            action_taken="test",
            result_summary="test",
        ))
        assert out["status"] == "error"
