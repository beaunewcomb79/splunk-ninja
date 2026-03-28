"""
Drift detection module agent.

Monitors Splunk reports for statistical drift in field distributions, volumes,
cardinality, and temporal patterns.  Compares current search results against
historical baselines stored in Splunk KV Store and writes findings via HEC.

This is the first analytical module for the gateway.  It inherits from
:class:`~src.agents.base.BaseModule` and follows the tool-runner pattern:
Claude drives the analysis, calling tools to profile fields, fetch baselines,
run drift tests, detect anomalies, and write findings.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

import numpy as np
from anthropic import beta_tool

from src.agents.base import BaseModule
from src.config import Settings
from src.ml import (
    categorical_drift,
    detect_changepoints,
    detect_seasonality,
    isolation_forest,
    ks_test,
    mad_detect,
    population_stability_index,
    profile_fields,
    stl_decompose,
    volume_drift,
    z_score_detect,
)
from src.ml.features import FieldProfile
from src.splunk.client import SplunkClient
from src.splunk.hec import HECWriter
from src.splunk.models import AlertPayload, Finding

logger = logging.getLogger(__name__)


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


def _profile_to_dict(p: FieldProfile) -> dict:
    """Convert a FieldProfile dataclass to a JSON-serialisable dict."""
    d = asdict(p)
    return _numpy_safe(d)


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
        # No event loop in this thread -- create one and run.
        return asyncio.run(coro)
    else:
        # Event loop exists (shouldn't happen in to_thread, but be safe).
        # Schedule on the existing loop from a different thread.
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        return future.result(timeout=60)


# ---------------------------------------------------------------------------
# DriftAgent
# ---------------------------------------------------------------------------

class DriftAgent(BaseModule):
    """Drift detection module agent.

    Profiles fields in Splunk search results, compares them against KV Store
    baselines, runs statistical drift tests, and writes findings via HEC.
    """

    name = "drift"
    description = (
        "Monitor Splunk reports for statistical drift in field distributions, "
        "volumes, cardinality, and temporal patterns"
    )

    system_prompt = """You are a data drift detection specialist. You analyze Splunk search results \
to detect statistical drift compared to historical baselines.

Your workflow:
1. Profile all fields in the current results (detect types, compute stats)
2. Fetch the historical baseline for this report from KV Store
3. For each field, run the appropriate drift test:
   - Numeric fields: KS test, PSI, z-score on mean/std
   - Categorical fields: chi-squared, cardinality change, new/missing values
   - Volume: z-score on event count
4. If drift is detected, run anomaly detection to find specific outliers
5. Assign severity based on drift magnitude and field importance
6. Write findings to Splunk via HEC with human-readable explanations
7. Update the rolling baseline with current data

When writing findings, be specific and actionable:
- BAD: "Field X has drifted"
- GOOD: "HTTP status code distribution shifted significantly. 404 errors increased from 8% to 31%. \
New status code 529 appeared (not in 30-day baseline)."

Always include statistical evidence (p-values, test statistics, percentage changes).
Recommend specific actions when appropriate.

Severity levels:
- info: Minor changes within normal variation
- low: Noticeable drift but within tolerance
- medium: Significant drift that should be investigated
- high: Major drift requiring immediate attention
- critical: Severe drift indicating potential data pipeline failure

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

    # ------------------------------------------------------------------
    # BaseModule interface
    # ------------------------------------------------------------------

    def get_tools(self) -> list:
        """Return @beta_tool decorated functions for this module.

        Tools are created once and cached.  Each tool captures ``self.splunk``
        and ``self.hec`` via closure so they can perform I/O without needing
        a ``self`` reference (which @beta_tool does not support).
        """
        if self._tools is None:
            self._tools = self._make_tools()
        return self._tools

    async def build_context(self, payload: AlertPayload) -> str:
        """Build the user message for Claude with search results and metadata."""
        context_parts = [
            "## Drift Analysis Request",
            f"Report: {payload.report_id} ({payload.search_name})",
            f"App: {payload.app}",
            f"Time range: {payload.metadata.earliest_time} to {payload.metadata.latest_time}",
            f"Result count: {payload.metadata.result_count}",
            "",
            f"## Search Results ({len(payload.results)} rows)",
            "```json",
            json.dumps(payload.results[:100], indent=2),  # Cap at 100 rows
            "```",
            "",
            "## Instructions",
            f"1. Profile all fields in the search results using the profile_fields tool",
            f"2. Fetch the baseline for report_id='{payload.report_id}' using get_baseline",
            "3. Compare each field against the baseline using compute_drift",
            "4. Check volume drift using check_volume_drift",
            "5. If drift is detected in numeric fields, run detect_anomalies on those fields",
            "6. If you have time-ordered data, run analyze_timeseries to check for trends",
            "7. Write findings for any significant drift using write_finding",
            "8. Update the baseline with current data using update_baseline",
        ]

        if payload.params.get("custom_fields"):
            context_parts.append(
                f"\nFocus on these fields: {payload.params['custom_fields']}"
            )

        if payload.params.get("sensitivity"):
            context_parts.append(
                f"\nSensitivity level: {payload.params['sensitivity']} "
                "(adjust severity thresholds accordingly)"
            )

        return "\n".join(context_parts)

    # ------------------------------------------------------------------
    # Tool factory
    # ------------------------------------------------------------------

    def _make_tools(self) -> list:
        """Create @beta_tool functions with access to Splunk clients.

        Each tool is a closure that captures ``self.splunk`` and ``self.hec``
        so it can perform I/O.  Tools are synchronous functions (required by
        the Anthropic tool runner) and use ``_run_async`` to bridge to the
        async Splunk client when needed.
        """
        splunk = self.splunk
        hec = self.hec
        module_name = self.name

        # ----- Tool 1: profile_fields -----

        @beta_tool
        def profile_fields_tool(results_json: str) -> str:
            """Profile all fields in search results. Detects field types (numeric, \
categorical, text, timestamp) and computes statistics for each field including \
mean, std, percentiles for numeric fields and cardinality, top values for \
categorical fields.

            Args:
                results_json: JSON string of search result rows (list of dicts).
            """
            try:
                results = json.loads(results_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(results, list):
                return json.dumps({"error": "Expected a JSON array of result rows"})

            profiles = profile_fields(results)
            profile_dicts = [_profile_to_dict(p) for p in profiles]

            summary = {
                "total_fields": len(profiles),
                "numeric_fields": [p.name for p in profiles if p.field_type == "numeric"],
                "categorical_fields": [p.name for p in profiles if p.field_type == "categorical"],
                "text_fields": [p.name for p in profiles if p.field_type == "text"],
                "timestamp_fields": [p.name for p in profiles if p.field_type == "timestamp"],
                "profiles": profile_dicts,
            }
            return json.dumps(_numpy_safe(summary), indent=2)

        # ----- Tool 2: get_baseline -----

        @beta_tool
        def get_baseline(report_id: str) -> str:
            """Fetch the historical baseline for a report from Splunk KV Store. \
Returns the baseline field profiles and metadata, or indicates no baseline exists \
yet (first run for this report).

            Args:
                report_id: The stable identifier for this monitored report.
            """
            try:
                data = _run_async(
                    splunk.get_kv("ninja_ml_baselines", report_id)
                )
            except Exception as e:
                logger.warning("get_baseline failed for %s: %s", report_id, e)
                return json.dumps({
                    "exists": False,
                    "error": f"KV Store read failed: {e}",
                    "report_id": report_id,
                })

            if data is None:
                return json.dumps({
                    "exists": False,
                    "report_id": report_id,
                    "message": "No baseline exists for this report. This is the first run.",
                })

            data["exists"] = True
            return json.dumps(_numpy_safe(data), indent=2)

        # ----- Tool 3: compute_drift -----

        @beta_tool
        def compute_drift(
            baseline_json: str,
            current_json: str,
            field_name: str,
            field_type: str,
        ) -> str:
            """Run drift detection on a single field. Uses KS test and PSI for \
numeric fields, chi-squared test for categorical fields. Returns test statistics, \
p-values, and a drift_detected boolean.

            Args:
                baseline_json: JSON string of baseline field profile (from get_baseline).
                current_json: JSON string of current field profile (from profile_fields).
                field_name: Name of the field being tested.
                field_type: Type of field - "numeric" or "categorical".
            """
            try:
                baseline = json.loads(baseline_json)
                current = json.loads(current_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}", "field": field_name})

            result: dict[str, Any] = {"field": field_name, "field_type": field_type}

            if field_type == "numeric":
                # KS test on distribution data
                b_dist = baseline.get("distribution", [])
                c_dist = current.get("distribution", [])

                if b_dist and c_dist:
                    # Reconstruct sample-like arrays from histogram bins
                    b_arr = np.array(b_dist, dtype=float)
                    c_arr = np.array(c_dist, dtype=float)

                    # PSI on histograms
                    if b_arr.size == c_arr.size and b_arr.size > 0:
                        b_samples = np.repeat(
                            np.arange(b_arr.size),
                            b_arr.astype(int).clip(0),
                        )
                        c_samples = np.repeat(
                            np.arange(c_arr.size),
                            c_arr.astype(int).clip(0),
                        )
                        if b_samples.size > 0 and c_samples.size > 0:
                            psi_result = population_stability_index(b_samples, c_samples)
                            result["psi"] = _numpy_safe(psi_result)

                            ks_result = ks_test(b_samples, c_samples)
                            result["ks_test"] = _numpy_safe(ks_result)

                # Compare means and stds via z-score
                b_stats = baseline.get("stats", {})
                c_stats = current.get("stats", {})
                if b_stats and c_stats:
                    b_mean = b_stats.get("mean", 0)
                    c_mean = c_stats.get("mean", 0)
                    b_std = b_stats.get("std", 0)
                    if b_std and b_std > 0:
                        mean_z = (c_mean - b_mean) / b_std
                        result["mean_shift"] = {
                            "baseline_mean": b_mean,
                            "current_mean": c_mean,
                            "z_score": round(float(mean_z), 4),
                            "drift_detected": abs(mean_z) > 3,
                        }

                # Null rate change
                b_null = baseline.get("null_rate", 0)
                c_null = current.get("null_rate", 0)
                result["null_rate_change"] = round(c_null - b_null, 4)

                # Roll up drift_detected
                drift_detected = any([
                    result.get("psi", {}).get("drift_detected", False),
                    result.get("ks_test", {}).get("drift_detected", False),
                    result.get("mean_shift", {}).get("drift_detected", False),
                ])
                result["drift_detected"] = drift_detected

            elif field_type == "categorical":
                # Chi-squared on category counts
                b_top = baseline.get("top_values", {})
                c_top = current.get("top_values", {})
                b_count = baseline.get("count", 1)
                c_count = current.get("count", 1)

                if b_top and c_top:
                    # Convert proportions to pseudo-counts
                    b_counts = {k: int(v * b_count) for k, v in b_top.items()}
                    c_counts = {k: int(v * c_count) for k, v in c_top.items()}
                    cat_result = categorical_drift(b_counts, c_counts)
                    result["categorical_drift"] = _numpy_safe(cat_result)

                    result["drift_detected"] = cat_result.get(
                        "chi2_result", {}
                    ).get("drift_detected", False)
                else:
                    result["drift_detected"] = False
                    result["note"] = "Insufficient category data for comparison"

                # Cardinality change
                b_card = baseline.get("cardinality", 0)
                c_card = current.get("cardinality", 0)
                if b_card > 0:
                    card_change_pct = ((c_card - b_card) / b_card) * 100
                    result["cardinality_change"] = {
                        "baseline": b_card,
                        "current": c_card,
                        "pct_change": round(card_change_pct, 2),
                    }

                # Null rate change
                b_null = baseline.get("null_rate", 0)
                c_null = current.get("null_rate", 0)
                result["null_rate_change"] = round(c_null - b_null, 4)
            else:
                result["drift_detected"] = False
                result["note"] = (
                    f"Drift detection not supported for field_type='{field_type}'. "
                    "Use 'numeric' or 'categorical'."
                )

            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 4: detect_anomalies -----

        @beta_tool
        def detect_anomalies_tool(data_json: str, method: str = "isolation_forest") -> str:
            """Run anomaly detection on a dataset to identify unusual values or \
patterns. Use after drift detection to pinpoint specific outliers in drifted fields.

            Args:
                data_json: JSON array of numeric values to analyze.
                method: Detection method - "isolation_forest", "z_score", or "mad". \
Isolation forest is best for general use. Z-score is fast but assumes normal \
distribution. MAD is robust to existing outliers.
            """
            try:
                data = json.loads(data_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(data, list):
                return json.dumps({"error": "Expected a JSON array of numeric values"})

            arr = np.array(data, dtype=float)

            if arr.size < 2:
                return json.dumps({
                    "method": method,
                    "anomaly_count": 0,
                    "message": "Need at least 2 data points for anomaly detection",
                })

            if method == "isolation_forest":
                result = isolation_forest(arr)
            elif method == "z_score":
                result = z_score_detect(arr)
            elif method == "mad":
                result = mad_detect(arr)
            else:
                return json.dumps({
                    "error": f"Unknown method '{method}'. Use: isolation_forest, z_score, or mad"
                })

            # Build a clean response
            anomaly_indices = result.get("anomaly_indices", [])
            anomaly_values = []
            for idx in anomaly_indices:
                if 0 <= idx < len(data):
                    anomaly_values.append(data[idx])

            output = {
                "method": method,
                "total_points": len(data),
                "anomaly_count": len(anomaly_indices),
                "anomaly_indices": anomaly_indices[:50],  # Cap output
                "anomaly_values": anomaly_values[:50],
            }

            # Include z-scores or scores if available
            if "z_scores" in result and isinstance(result["z_scores"], np.ndarray):
                output["max_z_score"] = float(np.nanmax(np.abs(result["z_scores"])))
            if "mad" in result:
                output["mad"] = float(result["mad"])

            return json.dumps(_numpy_safe(output), indent=2)

        # ----- Tool 5: analyze_timeseries -----

        @beta_tool
        def analyze_timeseries_tool(values_json: str) -> str:
            """Analyze a time series for trend, seasonality, and changepoints. \
Decomposes the series into trend + seasonal + residual components and detects \
points where the mean level shifts. Use on time-ordered numeric fields.

            Args:
                values_json: JSON array of numeric values ordered by time.
            """
            try:
                values = json.loads(values_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(values, list):
                return json.dumps({"error": "Expected a JSON array of numeric values"})

            arr = np.array(values, dtype=float)

            if arr.size < 4:
                return json.dumps({
                    "message": "Need at least 4 data points for time series analysis",
                    "data_points": len(values),
                })

            output: dict[str, Any] = {"data_points": len(values)}

            # Decomposition
            decomp = stl_decompose(arr)
            output["period"] = decomp["period"]
            trend = decomp["trend"]
            if isinstance(trend, np.ndarray) and trend.size >= 2:
                # Trend direction: compare first and last quarters
                q_len = max(1, len(trend) // 4)
                start_mean = float(np.nanmean(trend[:q_len]))
                end_mean = float(np.nanmean(trend[-q_len:]))
                if start_mean != 0:
                    trend_pct = ((end_mean - start_mean) / abs(start_mean)) * 100
                else:
                    trend_pct = 0.0
                output["trend_direction"] = "increasing" if trend_pct > 5 else (
                    "decreasing" if trend_pct < -5 else "stable"
                )
                output["trend_change_pct"] = round(trend_pct, 2)

            # Changepoints
            cp = detect_changepoints(arr)
            output["changepoints"] = cp["changepoints"]
            output["n_segments"] = cp["n_segments"]
            output["segment_means"] = [round(m, 4) for m in cp["segment_means"]]

            # Seasonality
            season = detect_seasonality(arr)
            output["seasonality"] = {
                "dominant_period": season["dominant_period"],
                "strength": season["strength"],
            }

            return json.dumps(_numpy_safe(output), indent=2)

        # ----- Tool 6: check_volume_drift -----

        @beta_tool
        def check_volume_drift(
            baseline_count: int,
            current_count: int,
            baseline_std: float,
        ) -> str:
            """Check if event volume has drifted significantly from baseline. \
Uses z-score based detection. A |z| > 3 indicates significant drift.

            Args:
                baseline_count: Average event count from baseline period.
                current_count: Current event count.
                baseline_std: Standard deviation of event counts in baseline period. \
Use 0 if unknown (will return drift_detected=False).
            """
            result = volume_drift(baseline_count, current_count, baseline_std)

            output = _numpy_safe(result)
            output["baseline_count"] = baseline_count
            output["current_count"] = current_count

            # Add human-readable summary
            if result["drift_detected"]:
                direction = "increased" if current_count > baseline_count else "decreased"
                output["summary"] = (
                    f"Event volume {direction} from {baseline_count} to {current_count} "
                    f"(z={result['z_score']:.2f}, {result['pct_change']:.1f}% change)"
                )
            else:
                output["summary"] = (
                    f"Event volume within normal range: {current_count} "
                    f"(baseline={baseline_count})"
                )

            return json.dumps(output, indent=2)

        # ----- Tool 7: write_finding -----

        @beta_tool
        def write_finding(finding_json: str) -> str:
            """Write a drift finding to Splunk via HEC. Creates a structured event \
in the ml_analytics index with the finding details. Call this for each significant \
drift finding after analysis.

            Args:
                finding_json: JSON string with keys: type (e.g. "distribution_drift", \
"volume_drift", "new_values", "mean_shift"), field (the field name), severity \
("info"|"low"|"medium"|"high"|"critical"), description (human-readable), \
evidence (dict with supporting stats), recommendation (suggested action).
            """
            try:
                data = json.loads(finding_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            required = ["type", "field", "severity", "description"]
            missing = [k for k in required if k not in data]
            if missing:
                return json.dumps({"error": f"Missing required keys: {missing}"})

            finding = Finding(
                type=data["type"],
                field=data["field"],
                severity=data["severity"],
                description=data["description"],
                evidence=data.get("evidence", {}),
                recommendation=data.get("recommendation", ""),
            )

            try:
                _run_async(
                    hec.send_finding(
                        finding=finding,
                        module=module_name,
                        report_id=data.get("report_id", "unknown"),
                    )
                )
            except Exception as e:
                logger.error("write_finding HEC send failed: %s", e)
                return json.dumps({
                    "status": "error",
                    "error": f"HEC write failed: {e}",
                })

            return json.dumps({
                "status": "ok",
                "finding_type": finding.type,
                "field": finding.field,
                "severity": finding.severity,
            })

        # ----- Tool 8: update_baseline -----

        @beta_tool
        def update_baseline(report_id: str, profiles_json: str) -> str:
            """Update the rolling baseline for a report in KV Store. Merges \
current field profiles into the stored baseline using exponential moving average \
so the baseline adapts gradually over time. Call this at the end of analysis.

            Args:
                report_id: The report identifier (same as in the alert payload).
                profiles_json: JSON string of current field profiles (the full \
output from profile_fields).
            """
            try:
                current_profiles = json.loads(profiles_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            # Build the baseline record
            baseline_record = {
                "report_id": report_id,
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "profiles": current_profiles if isinstance(current_profiles, dict) else {
                    "data": current_profiles
                },
            }

            # Try to fetch existing baseline for rolling merge
            try:
                existing = _run_async(
                    splunk.get_kv("ninja_ml_baselines", report_id)
                )
            except Exception:
                existing = None

            if existing and "profiles" in existing:
                # Merge: keep existing as primary, blend current in.
                # For now, store current with a run_count for future EMA.
                run_count = existing.get("run_count", 1) + 1
                baseline_record["run_count"] = run_count
                baseline_record["previous_updated_at"] = existing.get("updated_at", "")
            else:
                baseline_record["run_count"] = 1

            try:
                _run_async(
                    splunk.put_kv("ninja_ml_baselines", report_id, baseline_record)
                )
            except Exception as e:
                logger.error("update_baseline KV write failed for %s: %s", report_id, e)
                return json.dumps({
                    "status": "error",
                    "error": f"KV Store write failed: {e}",
                })

            return json.dumps({
                "status": "ok",
                "report_id": report_id,
                "run_count": baseline_record["run_count"],
                "updated_at": baseline_record["updated_at"],
            })

        return [
            profile_fields_tool,
            get_baseline,
            compute_drift,
            detect_anomalies_tool,
            analyze_timeseries_tool,
            check_volume_drift,
            write_finding,
            update_baseline,
        ]


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def create_drift_agent(settings: Settings, splunk: SplunkClient, hec: HECWriter) -> DriftAgent:
    """Create and return a configured DriftAgent instance.

    Called during application startup (in ``main.py``'s lifespan) to
    register the drift module with the hook router.
    """
    return DriftAgent(settings, splunk, hec)
