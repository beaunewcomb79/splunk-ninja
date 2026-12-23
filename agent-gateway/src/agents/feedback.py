"""
Feedback Loop module agent.

The meta-agent that reads findings from ALL other modules and orchestrates
automated responses.  This is the "immune system" of the suite: when drift
is detected it triggers model retraining; when quality issues appear it
pauses affected models; when ES thresholds are too noisy it recommends
adjustments.

Inherits from :class:`~src.agents.base.BaseModule` and follows the
tool-runner pattern: Claude drives the analysis, calling tools to query
findings, correlate issues, build action plans, and execute responses.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from anthropic import beta_tool

from src.agents.base import BaseModule
from src.config import Settings
from src.splunk.client import SplunkClient
from src.splunk.hec import HECWriter
from src.splunk.models import AlertPayload

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run_async(coro: Any) -> Any:
    """Run an async coroutine from a sync context (inside a worker thread).

    The tool functions are synchronous (required by @beta_tool), but the
    Splunk client methods are async.  Since the tool runner executes inside
    ``asyncio.to_thread``, there is no running event loop in the current
    thread, so we can use ``asyncio.run`` directly.

    Falls back to ``asyncio.run_coroutine_threadsafe`` if an event loop
    already exists but is not running (unlikely).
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


def _utcnow_iso() -> str:
    """Return the current UTC time as an ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# FeedbackAgent
# ---------------------------------------------------------------------------

class FeedbackAgent(BaseModule):
    """Feedback Loop module agent.

    Reads findings from all other modules, correlates cross-module issues,
    builds action plans, and executes automated responses (retrain, pause,
    threshold adjustment, notification).
    """

    name = "feedback"
    description = (
        "Meta-agent that reads findings from all modules, correlates cross-module "
        "issues, and orchestrates automated responses (retrain, pause, adjust, notify)"
    )

    system_prompt = """\
You are a Feedback Loop specialist — the "immune system" of the ML analytics suite. \
You read findings from all other modules (drift, data_quality, ml_lifecycle, es) and \
decide what automated actions to take.

Your workflow:
1. Query recent findings from index=ml_analytics across all modules
2. Correlate findings to identify root causes:
   - Same report_id with drift AND quality issues = likely pipeline problem
   - Multiple fields drifting simultaneously = possible upstream schema change
   - ES anomalies coinciding with data quality drops = cascading impact
   - Repeated threshold violations on the same watch = noisy configuration
3. Create a structured action plan with prioritised actions
4. Execute actions conservatively:
   - Drift on training data -> trigger model retrain via gateway dispatch
   - Quality issue (field disappeared) -> pause affected ML models
   - ES threshold too noisy -> recommend threshold adjustment (don't auto-change critical thresholds)
   - Recurring pattern -> update monitoring configuration
5. Log every action to Splunk for audit trail

Decision principles:
- Be CONSERVATIVE: prefer recommendations over automatic actions for high-impact changes
- Be SPECIFIC: cite finding IDs, report IDs, and statistical evidence
- Be AUDITABLE: log every action taken and every action skipped with justification
- NEVER take destructive actions (delete models, disable monitoring) without overwhelming evidence
- For threshold adjustments on critical ES correlations, RECOMMEND only — do not auto-apply

Severity escalation:
- info: Log observation, no action needed
- low: Log and recommend — human should review
- medium: Execute safe automated actions (retrain, adjust non-critical thresholds)
- high: Pause affected models, notify operators, execute safe remediations
- critical: Pause all affected pipelines, escalate notification, create incident event

After your analysis, output a JSON summary fenced in ```json ... ``` with keys:
- severity: overall severity level
- summary: 1-2 sentence summary
- findings: array of finding objects (type, field, severity, description, evidence, recommendation)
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
        self._router: Any = None  # Set after registration via set_router()

    def set_router(self, router: Any) -> None:
        """Store a reference to the HookRouter for internal dispatch.

        Called from ``main.py`` after all modules are registered so the
        feedback agent can dispatch retrain requests to other modules.
        """
        self._router = router
        # Rebuild tools so closures capture the router reference.
        self._tools = None

    # ------------------------------------------------------------------
    # BaseModule interface
    # ------------------------------------------------------------------

    def get_tools(self) -> list:
        """Return @beta_tool decorated functions for this module.

        Tools are created once and cached.  Each tool captures ``self.splunk``,
        ``self.hec``, and ``self._router`` via closure so they can perform I/O
        without needing a ``self`` reference (which @beta_tool does not support).
        """
        if self._tools is None:
            self._tools = self._make_tools()
        return self._tools

    async def build_context(self, payload: AlertPayload) -> str:
        """Build the user message for Claude with review instructions."""
        context_parts = [
            "## Feedback Loop Review Request",
            f"Report: {payload.report_id} ({payload.search_name})",
            f"App: {payload.app}",
            "",
        ]

        # If results are provided, they may contain pre-fetched findings
        if payload.results:
            context_parts.extend([
                f"## Pre-fetched Findings ({len(payload.results)} rows)",
                "```json",
                json.dumps(payload.results[:200], indent=2),
                "```",
                "",
            ])

        time_range = payload.params.get("time_range", "-24h")
        min_severity = payload.params.get("min_severity", "medium")
        module_filter = payload.params.get("module_filter", "")

        context_parts.extend([
            "## Instructions",
            f"1. Query recent findings using query_recent_findings (time_range='{time_range}', "
            f"min_severity='{min_severity}'"
            f"{f', module_filter={module_filter!r}' if module_filter else ''})",
            "2. Correlate findings across modules using correlate_findings",
            "3. For each correlated group, create an action plan using create_action_plan",
            "4. Execute each action in priority order using execute_action",
            "5. Write a feedback event for each action taken using write_feedback_event",
            "",
            "Be conservative: for high-impact actions (pausing models, adjusting critical "
            "ES thresholds), recommend rather than auto-execute unless severity is high/critical.",
        ])

        if payload.params.get("force_actions"):
            context_parts.append(
                "\nNote: force_actions=true — you may execute actions that would "
                "normally require human approval."
            )

        if payload.params.get("dry_run"):
            context_parts.append(
                "\nNote: dry_run=true — create action plans but do NOT execute them. "
                "Only write feedback events describing what WOULD be done."
            )

        return "\n".join(context_parts)

    # ------------------------------------------------------------------
    # Tool factory
    # ------------------------------------------------------------------

    def _make_tools(self) -> list:
        """Create @beta_tool functions with access to Splunk clients and router.

        Each tool is a closure that captures ``self.splunk``, ``self.hec``,
        and ``self._router`` so it can perform I/O.  Tools are synchronous
        functions (required by the Anthropic tool runner) and use
        ``_run_async`` to bridge to the async Splunk client when needed.
        """
        splunk = self.splunk
        hec = self.hec
        return_path = self.return_path
        router = self._router
        module_name = self.name

        # ----- Tool 1: query_recent_findings -----

        @beta_tool
        def query_recent_findings(
            time_range: str = "-24h",
            min_severity: str = "medium",
            module_filter: str = "",
        ) -> str:
            """Search index=ml_analytics for recent findings across all modules. \
Returns findings grouped by module and report_id so you can see patterns.

            Args:
                time_range: Splunk time modifier for how far back to search \
(e.g. "-24h", "-1h", "-7d"). Defaults to "-24h".
                min_severity: Minimum severity level to include: "info", "low", \
"medium", "high", or "critical". Defaults to "medium".
                module_filter: Optional module name to restrict results \
(e.g. "drift", "data_quality", "es", "ml_lifecycle"). Empty string means all modules.
            """
            severity_levels = {
                "info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4,
            }
            min_level = severity_levels.get(min_severity, 2)

            # Build SPL query
            spl_parts = [
                'search index=ml_analytics sourcetype=ninja:*:finding',
            ]
            if module_filter:
                spl_parts.append(f'module="{module_filter}"')

            # Filter by severity using OR for all levels >= min_severity
            qualifying = [
                s for s, lvl in severity_levels.items() if lvl >= min_level
            ]
            if qualifying and min_level > 0:
                sv_filter = " OR ".join(f'severity="{s}"' for s in qualifying)
                spl_parts.append(f"({sv_filter})")

            spl_parts.append(
                "| eval _time_str=strftime(_time, \"%Y-%m-%dT%H:%M:%S%z\")"
                " | sort -_time"
                " | fields module report_id finding_type field severity description "
                "recommendation _time_str"
            )

            query = " ".join(spl_parts)

            try:
                rows = _run_async(
                    splunk.run_query(query, earliest=time_range, latest="now", max_results=500)
                )
            except Exception as e:
                logger.error("query_recent_findings failed: %s", e)
                return json.dumps({"error": f"Splunk query failed: {e}", "query": query})

            # Group by module and report_id
            grouped: dict[str, dict[str, list[dict]]] = {}
            for row in rows:
                mod = row.get("module", "unknown")
                rid = row.get("report_id", "unknown")
                grouped.setdefault(mod, {}).setdefault(rid, []).append(row)

            # Summary stats
            severity_counts: dict[str, int] = {}
            for row in rows:
                sev = row.get("severity", "info")
                severity_counts[sev] = severity_counts.get(sev, 0) + 1

            return json.dumps({
                "total_findings": len(rows),
                "time_range": time_range,
                "min_severity": min_severity,
                "module_filter": module_filter or "all",
                "severity_counts": severity_counts,
                "grouped_findings": grouped,
            }, indent=2)

        # ----- Tool 2: correlate_findings -----

        @beta_tool
        def correlate_findings(findings_json: str) -> str:
            """Analyze findings for cross-module correlations and root causes. \
Given a set of findings (the output from query_recent_findings), identify \
correlated groups that suggest a common root cause.

            Args:
                findings_json: JSON string — the full output from \
query_recent_findings, including the grouped_findings structure.
            """
            try:
                data = json.loads(findings_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            grouped = data.get("grouped_findings", {})

            correlations: list[dict[str, Any]] = []
            severity_priority = {
                "info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4,
            }

            # Collect all report_ids with their module findings
            report_modules: dict[str, dict[str, list[dict]]] = {}
            for mod, reports in grouped.items():
                for rid, findings in reports.items():
                    report_modules.setdefault(rid, {})[mod] = findings

            # Pattern 1: Same report_id with findings from multiple modules
            for rid, modules in report_modules.items():
                if len(modules) < 2:
                    continue

                mod_names = sorted(modules.keys())
                all_findings = [f for flist in modules.values() for f in flist]
                max_sev = max(
                    (severity_priority.get(f.get("severity", "info"), 0) for f in all_findings),
                    default=0,
                )
                combined_severity = next(
                    (s for s, v in severity_priority.items() if v == max_sev), "info"
                )

                # Detect specific sub-patterns
                has_drift = "drift" in mod_names
                has_quality = "data_quality" in mod_names
                has_es = "es" in mod_names
                has_ml = "ml_lifecycle" in mod_names

                if has_drift and has_quality:
                    pattern = "pipeline_problem"
                    recommended_action = "retrain_model"
                    explanation = (
                        f"Report '{rid}' has both drift and data quality findings "
                        "— likely an upstream pipeline or schema change."
                    )
                elif has_es and has_quality:
                    pattern = "cascading_impact"
                    recommended_action = "adjust_threshold"
                    explanation = (
                        f"Report '{rid}' has ES anomalies coinciding with data quality "
                        "drops — the anomalies may be artifacts of bad data."
                    )
                elif has_drift and has_ml:
                    pattern = "model_degradation"
                    recommended_action = "retrain_model"
                    explanation = (
                        f"Report '{rid}' shows drift in data that feeds an ML model "
                        "— model accuracy is likely degraded."
                    )
                else:
                    pattern = "multi_module_issue"
                    recommended_action = "notify"
                    explanation = (
                        f"Report '{rid}' has findings across {', '.join(mod_names)} "
                        "— review for common root cause."
                    )

                correlations.append({
                    "correlation_id": f"corr_{rid}_{pattern}",
                    "report_id": rid,
                    "pattern": pattern,
                    "modules_involved": mod_names,
                    "finding_count": len(all_findings),
                    "combined_severity": combined_severity,
                    "recommended_action": recommended_action,
                    "explanation": explanation,
                    "findings_summary": [
                        {
                            "module": f.get("module"),
                            "type": f.get("finding_type"),
                            "field": f.get("field"),
                            "severity": f.get("severity"),
                        }
                        for f in all_findings
                    ],
                })

            # Pattern 2: Multiple fields drifting in the same module/report
            for mod, reports in grouped.items():
                if mod != "drift":
                    continue
                for rid, findings in reports.items():
                    drifted_fields = [
                        f.get("field", "") for f in findings
                        if f.get("finding_type") in (
                            "distribution_drift", "mean_shift", "volume_drift",
                        )
                    ]
                    if len(drifted_fields) >= 3:
                        correlations.append({
                            "correlation_id": f"corr_{rid}_multi_field_drift",
                            "report_id": rid,
                            "pattern": "upstream_change",
                            "modules_involved": ["drift"],
                            "finding_count": len(drifted_fields),
                            "combined_severity": "high",
                            "recommended_action": "notify",
                            "explanation": (
                                f"Report '{rid}' has {len(drifted_fields)} fields "
                                f"drifting simultaneously ({', '.join(drifted_fields[:5])}) "
                                "— likely an upstream schema or source change."
                            ),
                            "drifted_fields": drifted_fields,
                        })

            # Pattern 3: Repeated findings on the same report (noisy threshold)
            for mod, reports in grouped.items():
                for rid, findings in reports.items():
                    if len(findings) >= 5:
                        low_sev = sum(
                            1 for f in findings
                            if f.get("severity") in ("info", "low")
                        )
                        if low_sev >= len(findings) * 0.7:
                            correlations.append({
                                "correlation_id": f"corr_{rid}_noisy",
                                "report_id": rid,
                                "pattern": "noisy_threshold",
                                "modules_involved": [mod],
                                "finding_count": len(findings),
                                "combined_severity": "low",
                                "recommended_action": "adjust_threshold",
                                "explanation": (
                                    f"Report '{rid}' in module '{mod}' has "
                                    f"{len(findings)} findings, {low_sev} of which are "
                                    "info/low severity — threshold may be too sensitive."
                                ),
                            })

            return json.dumps({
                "total_correlations": len(correlations),
                "correlations": correlations,
            }, indent=2)

        # ----- Tool 3: trigger_model_retrain -----

        @beta_tool
        def trigger_model_retrain(
            model_id: str,
            reason: str,
            new_training_query: str = "",
        ) -> str:
            """Dispatch a retrain request to the ML Lifecycle module via the \
gateway's internal router. Does not train the model directly — creates a new \
alert payload and dispatches it to ml_lifecycle.

            Args:
                model_id: The model ID to retrain (as stored in ninja_ml_models \
KV collection).
                reason: Human-readable reason for the retrain (e.g. "Training data \
drift detected on fields: status_code, response_time").
                new_training_query: Optional new SPL query for training data. If \
empty, the model's existing training query is reused.
            """
            if router is None:
                return json.dumps({
                    "status": "error",
                    "error": "Router not available — cannot dispatch internal requests. "
                    "The feedback agent was not configured with set_router().",
                })

            # Build a retrain payload for the ml_lifecycle module
            retrain_payload = AlertPayload(
                module="ml_lifecycle",
                report_id=f"retrain_{model_id}",
                search_name=f"feedback_retrain_{model_id}",
                app="Splunk_Ninja",
                results=[],
                params={
                    "action": "retrain",
                    "model_id": model_id,
                    "reason": reason,
                    "triggered_by": "feedback_agent",
                    "triggered_at": _utcnow_iso(),
                },
                hec=return_path,
            )

            if new_training_query:
                retrain_payload.params["training_query"] = new_training_query

            try:
                task_id = _run_async(router.dispatch(retrain_payload))
            except Exception as e:
                logger.error("trigger_model_retrain dispatch failed for %s: %s", model_id, e)
                return json.dumps({
                    "status": "error",
                    "error": f"Dispatch failed: {e}",
                    "model_id": model_id,
                })

            # Log the action via HEC
            try:
                _run_async(hec.send_event(
                    event={
                        "action": "trigger_retrain",
                        "model_id": model_id,
                        "reason": reason,
                        "task_id": task_id,
                        "triggered_by": "feedback_agent",
                        "timestamp": _utcnow_iso(),
                    },
                    sourcetype="ninja:feedback:action",
                ))
            except Exception as e:
                logger.warning("Failed to log retrain action to HEC: %s", e)

            return json.dumps({
                "status": "ok",
                "action": "retrain_dispatched",
                "model_id": model_id,
                "task_id": task_id,
                "reason": reason,
            })

        # ----- Tool 4: pause_model -----

        @beta_tool
        def pause_model(model_id: str, reason: str) -> str:
            """Mark a model as "paused" in KV Store when data quality issues \
affect its training data. Paused models should not be used for scoring until \
the underlying data issues are resolved.

            Args:
                model_id: The model ID to pause (as stored in ninja_ml_models \
KV collection).
                reason: Human-readable reason for pausing (e.g. "Required field \
'src_ip' disappeared from data source — model inputs are incomplete").
            """
            # Read existing model record
            try:
                record = _run_async(
                    splunk.get_kv("ninja_ml_models", model_id)
                )
            except Exception as e:
                logger.error("pause_model: failed to read model %s: %s", model_id, e)
                return json.dumps({
                    "status": "error",
                    "error": f"KV Store read failed: {e}",
                    "model_id": model_id,
                })

            if record is None:
                return json.dumps({
                    "status": "error",
                    "error": f"Model '{model_id}' not found in ninja_ml_models",
                    "model_id": model_id,
                })

            # Update status to paused
            previous_status = record.get("status", "unknown")
            record["status"] = "paused"
            record["paused_at"] = _utcnow_iso()
            record["paused_reason"] = reason
            record["paused_by"] = "feedback_agent"
            record["previous_status"] = previous_status

            try:
                _run_async(
                    splunk.put_kv("ninja_ml_models", model_id, record)
                )
            except Exception as e:
                logger.error("pause_model: KV write failed for %s: %s", model_id, e)
                return json.dumps({
                    "status": "error",
                    "error": f"KV Store write failed: {e}",
                    "model_id": model_id,
                })

            # Log the action via HEC
            try:
                _run_async(hec.send_event(
                    event={
                        "action": "pause_model",
                        "model_id": model_id,
                        "reason": reason,
                        "previous_status": previous_status,
                        "paused_by": "feedback_agent",
                        "timestamp": _utcnow_iso(),
                    },
                    sourcetype="ninja:feedback:action",
                ))
            except Exception as e:
                logger.warning("Failed to log pause_model action to HEC: %s", e)

            return json.dumps({
                "status": "ok",
                "action": "model_paused",
                "model_id": model_id,
                "previous_status": previous_status,
                "reason": reason,
            })

        # ----- Tool 5: update_watch_config -----

        @beta_tool
        def update_watch_config(report_id: str, changes_json: str) -> str:
            """Modify a drift/quality watch configuration in KV Store. Use this \
to adjust sensitivity after repeated false positives (e.g. raise thresholds, \
narrow focus_fields, or disable a noisy watch).

            Args:
                report_id: The report identifier for the watch configuration \
to update (matches report_id in alert payloads).
                changes_json: JSON string of fields to update. Supported keys: \
"threshold" (float), "enabled" (bool), "focus_fields" (list of field names), \
"min_severity" (str), "notes" (str for documenting why the change was made).
            """
            try:
                changes = json.loads(changes_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(changes, dict):
                return json.dumps({"error": "changes must be a JSON object"})

            # Whitelist of allowed fields to prevent accidental overwrites
            allowed_fields = {
                "threshold", "enabled", "focus_fields", "min_severity",
                "notes", "sensitivity", "check_interval",
            }
            invalid_fields = set(changes.keys()) - allowed_fields
            if invalid_fields:
                return json.dumps({
                    "error": f"Disallowed fields: {sorted(invalid_fields)}. "
                    f"Allowed: {sorted(allowed_fields)}",
                })

            # Read existing config
            try:
                config = _run_async(
                    splunk.get_kv("ninja_ml_watches", report_id)
                )
            except Exception as e:
                logger.error("update_watch_config: KV read failed for %s: %s", report_id, e)
                return json.dumps({
                    "status": "error",
                    "error": f"KV Store read failed: {e}",
                    "report_id": report_id,
                })

            if config is None:
                config = {"report_id": report_id, "_key": report_id}

            # Record previous values for audit
            previous_values = {k: config.get(k) for k in changes if k in config}

            # Apply changes
            config.update(changes)
            config["updated_at"] = _utcnow_iso()
            config["updated_by"] = "feedback_agent"

            try:
                _run_async(
                    splunk.put_kv("ninja_ml_watches", report_id, config)
                )
            except Exception as e:
                logger.error("update_watch_config: KV write failed for %s: %s", report_id, e)
                return json.dumps({
                    "status": "error",
                    "error": f"KV Store write failed: {e}",
                    "report_id": report_id,
                })

            # Log the action via HEC
            try:
                _run_async(hec.send_event(
                    event={
                        "action": "update_watch_config",
                        "report_id": report_id,
                        "changes": changes,
                        "previous_values": previous_values,
                        "updated_by": "feedback_agent",
                        "timestamp": _utcnow_iso(),
                    },
                    sourcetype="ninja:feedback:action",
                ))
            except Exception as e:
                logger.warning("Failed to log update_watch_config action to HEC: %s", e)

            return json.dumps({
                "status": "ok",
                "action": "watch_config_updated",
                "report_id": report_id,
                "changes_applied": changes,
                "previous_values": previous_values,
            })

        # ----- Tool 6: create_action_plan -----

        @beta_tool
        def create_action_plan(correlations_json: str) -> str:
            """Given a set of correlated findings, create a structured action plan. \
Each action has a priority (1=highest, 5=lowest), action_type, target, params, \
and justification. Claude reasons about what sequence of actions addresses the \
root cause most effectively. Call this BEFORE execute_action.

            Args:
                correlations_json: JSON string — the full output from \
correlate_findings, including the correlations array.
            """
            try:
                data = json.loads(correlations_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            correlations = data.get("correlations", [])
            if not correlations:
                return json.dumps({
                    "action_plan": [],
                    "message": "No correlations to act on — no actions needed.",
                })

            severity_to_priority = {
                "critical": 1, "high": 2, "medium": 3, "low": 4, "info": 5,
            }

            action_map = {
                "retrain_model": {
                    "action_type": "retrain_model",
                    "description": "Trigger model retraining via ML Lifecycle module",
                },
                "pause_model": {
                    "action_type": "pause_model",
                    "description": "Pause model to prevent scoring with stale data",
                },
                "adjust_threshold": {
                    "action_type": "adjust_threshold",
                    "description": "Adjust watch threshold to reduce noise",
                },
                "notify": {
                    "action_type": "notify",
                    "description": "Send notification event for human review",
                },
            }

            actions: list[dict[str, Any]] = []
            for corr in correlations:
                sev = corr.get("combined_severity", "info")
                rec = corr.get("recommended_action", "notify")
                action_info = action_map.get(rec, action_map["notify"])

                priority = severity_to_priority.get(sev, 5)

                action: dict[str, Any] = {
                    "priority": priority,
                    "action_type": action_info["action_type"],
                    "target": corr.get("report_id", "unknown"),
                    "correlation_id": corr.get("correlation_id", ""),
                    "params": {
                        "pattern": corr.get("pattern", ""),
                        "modules_involved": corr.get("modules_involved", []),
                        "finding_count": corr.get("finding_count", 0),
                    },
                    "justification": corr.get("explanation", ""),
                    "auto_executable": (
                        priority <= 3
                        and action_info["action_type"] in ("retrain_model", "notify")
                    ) or (
                        priority <= 2
                        and action_info["action_type"] == "pause_model"
                    ),
                }

                # For pipeline problems at high+ severity, add a pause action too
                if corr.get("pattern") == "pipeline_problem" and priority <= 2:
                    actions.append({
                        "priority": priority,
                        "action_type": "pause_model",
                        "target": corr.get("report_id", "unknown"),
                        "correlation_id": corr.get("correlation_id", ""),
                        "params": {
                            "reason": "Pipeline problem detected — pausing "
                            "while retrain is in progress",
                        },
                        "justification": (
                            f"Pipeline problem on '{corr.get('report_id')}' with "
                            f"severity={sev} warrants immediate pause."
                        ),
                        "auto_executable": True,
                    })

                actions.append(action)

            # Sort by priority (1 = highest)
            actions.sort(key=lambda a: a["priority"])

            return json.dumps({
                "action_plan": actions,
                "total_actions": len(actions),
                "auto_executable_count": sum(
                    1 for a in actions if a.get("auto_executable")
                ),
                "manual_review_count": sum(
                    1 for a in actions if not a.get("auto_executable")
                ),
            }, indent=2)

        # ----- Tool 7: execute_action -----

        @beta_tool
        def execute_action(action_json: str) -> str:
            """Execute a single action from the action plan. Supported action \
types: "retrain_model" (dispatches to ML Lifecycle), "pause_model" (updates KV \
Store status), "adjust_threshold" (updates watch config), "notify" (writes \
notification event via HEC), "create_saved_search" (creates a new Splunk \
saved search via REST API).

            Args:
                action_json: JSON string with keys: action_type (required), \
target (required), params (dict with action-specific parameters), \
justification (why this action is being taken).
            """
            try:
                action = json.loads(action_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            action_type = action.get("action_type", "")
            target = action.get("target", "")
            params = action.get("params", {})
            justification = action.get("justification", "")

            if not action_type:
                return json.dumps({"error": "action_type is required"})
            if not target:
                return json.dumps({"error": "target is required"})

            result: dict[str, Any] = {
                "action_type": action_type,
                "target": target,
                "timestamp": _utcnow_iso(),
            }

            if action_type == "retrain_model":
                retrain_result = json.loads(trigger_model_retrain(
                    model_id=target,
                    reason=justification or params.get("reason", "Automated retrain"),
                    new_training_query=params.get("training_query", ""),
                ))
                result["outcome"] = retrain_result
                result["status"] = retrain_result.get("status", "error")

            elif action_type == "pause_model":
                pause_result = json.loads(pause_model(
                    model_id=target,
                    reason=justification or params.get("reason", "Automated pause"),
                ))
                result["outcome"] = pause_result
                result["status"] = pause_result.get("status", "error")

            elif action_type == "adjust_threshold":
                changes = params.get("changes", {})
                if not changes:
                    # Default: raise threshold by 20% if no specific changes given
                    changes = {"notes": f"Feedback agent adjustment: {justification}"}
                    if params.get("threshold"):
                        changes["threshold"] = params["threshold"]

                adjust_result = json.loads(update_watch_config(
                    report_id=target,
                    changes_json=json.dumps(changes),
                ))
                result["outcome"] = adjust_result
                result["status"] = adjust_result.get("status", "error")

            elif action_type == "notify":
                event = {
                    "action": "notification",
                    "target": target,
                    "severity": params.get("severity", "medium"),
                    "message": justification or params.get("message", "Review required"),
                    "correlation_id": action.get("correlation_id", ""),
                    "modules_involved": params.get("modules_involved", []),
                    "finding_count": params.get("finding_count", 0),
                    "notified_by": "feedback_agent",
                    "timestamp": _utcnow_iso(),
                }

                try:
                    _run_async(hec.send_event(
                        event=event,
                        sourcetype="ninja:feedback:notification",
                    ))
                    result["status"] = "ok"
                    result["outcome"] = {"notification_sent": True}
                except Exception as e:
                    logger.error("execute_action notify failed: %s", e)
                    result["status"] = "error"
                    result["outcome"] = {"error": f"HEC write failed: {e}"}

            elif action_type == "create_saved_search":
                search_name = params.get("name", f"ninja_feedback_{target}")
                search_query = params.get("query", "")
                cron = params.get("cron_schedule", "*/30 * * * *")
                app = params.get("app", "Splunk_Ninja")

                if not search_query:
                    result["status"] = "error"
                    result["outcome"] = {"error": "params.query is required for create_saved_search"}
                    return json.dumps(result, indent=2)

                try:
                    _run_async(splunk._client.post(
                        f"/servicesNS/nobody/{app}/saved/searches",
                        data={
                            "name": search_name,
                            "search": search_query,
                            "cron_schedule": cron,
                            "is_scheduled": "1",
                            "dispatch.earliest_time": "-1h",
                            "dispatch.latest_time": "now",
                        },
                    ))
                    result["status"] = "ok"
                    result["outcome"] = {
                        "saved_search_created": search_name,
                        "cron": cron,
                    }
                except Exception as e:
                    logger.error("execute_action create_saved_search failed: %s", e)
                    result["status"] = "error"
                    result["outcome"] = {"error": f"REST API call failed: {e}"}

            else:
                result["status"] = "error"
                result["outcome"] = {
                    "error": f"Unknown action_type '{action_type}'. Supported: "
                    "retrain_model, pause_model, adjust_threshold, notify, "
                    "create_saved_search",
                }

            # Determine follow-up actions
            follow_ups: list[str] = []
            if action_type == "retrain_model" and result.get("status") == "ok":
                follow_ups.append(
                    "Monitor retrain task completion and validate new model accuracy"
                )
            if action_type == "pause_model" and result.get("status") == "ok":
                follow_ups.append(
                    "Schedule model unpause after data quality issues are resolved"
                )

            result["follow_up_actions"] = follow_ups
            return json.dumps(result, indent=2)

        # ----- Tool 8: write_feedback_event -----

        @beta_tool
        def write_feedback_event(
            trigger_findings_json: str,
            action_taken: str,
            result_summary: str,
        ) -> str:
            """Write a feedback action event to Splunk via HEC for audit trail. \
Every automated action taken by the feedback agent should be logged with this \
tool so there is a complete record of what was done and why.

            Args:
                trigger_findings_json: JSON string describing the findings that \
prompted this action. Include report_id, module, severity, and a brief \
description for each triggering finding.
                action_taken: Description of the action executed (e.g. \
"Dispatched retrain for model anomaly_detector_v2", "Paused model \
traffic_predictor due to missing src_ip field").
                result_summary: Outcome of the action (e.g. "Retrain task \
dispatched, task_id=ml_lifecycle:retrain_anomaly_detector:42", \
"Model paused successfully, previous_status=active").
            """
            try:
                trigger_findings = json.loads(trigger_findings_json)
            except json.JSONDecodeError:
                # Accept plain text if JSON parsing fails
                trigger_findings = {"raw": trigger_findings_json}

            event = {
                "trigger_findings": trigger_findings,
                "action_taken": action_taken,
                "result": result_summary,
                "agent": "feedback",
                "timestamp": _utcnow_iso(),
            }

            try:
                _run_async(hec.send_event(
                    event=event,
                    sourcetype="ninja:feedback:action",
                ))
            except Exception as e:
                logger.error("write_feedback_event HEC send failed: %s", e)
                return json.dumps({
                    "status": "error",
                    "error": f"HEC write failed: {e}",
                })

            return json.dumps({
                "status": "ok",
                "event_written": True,
                "sourcetype": "ninja:feedback:action",
                "action_taken": action_taken,
            })

        return [
            query_recent_findings,
            correlate_findings,
            trigger_model_retrain,
            pause_model,
            update_watch_config,
            create_action_plan,
            execute_action,
            write_feedback_event,
        ]


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def create_feedback_agent(
    settings: Settings,
    splunk: SplunkClient,
    hec: HECWriter,
) -> FeedbackAgent:
    """Create and return a configured FeedbackAgent instance.

    Called during application startup (in ``main.py``'s lifespan) to
    register the feedback module with the hook router.

    Note: call ``agent.set_router(router)`` after all other modules are
    registered so the feedback agent can dispatch internal requests.
    """
    return FeedbackAgent(settings, splunk, hec)
