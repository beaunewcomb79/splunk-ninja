"""
Data quality monitoring module agent.

Monitors the structural health of Splunk data streams -- schema evolution,
field coverage, null rates, volume anomalies, latency, and sourcetype mixing.
Compares current search results against schema baselines stored in Splunk
KV Store and writes findings via HEC.

Key distinction from drift detection: drift monitors statistical distribution
changes in field *values* (e.g. "auth failures changed pattern"), while data
quality monitors *structural* pipeline health (e.g. "the auth log stopped
sending the src_ip field").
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
from src.ml import volume_drift
from src.ml.features import FieldProfile, compare_profiles, compute_field_hash, profile_fields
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
# DataQualityAgent
# ---------------------------------------------------------------------------

class DataQualityAgent(BaseModule):
    """Data quality monitoring module agent.

    Profiles the schema of Splunk search results, compares against stored
    baselines in KV Store, detects structural issues (schema drift, null
    rate spikes, type changes, volume anomalies, cardinality explosions),
    and writes findings via HEC.
    """

    name = "data_quality"
    description = (
        "Monitor structural health of Splunk data streams — schema evolution, "
        "field coverage, null rates, volume anomalies, and cardinality changes"
    )

    system_prompt = """You are a data quality monitoring specialist. You analyze the structural health \
of Splunk data pipelines by profiling schemas and comparing them against historical baselines.

Your focus is on *structural* issues — not statistical distribution drift (that's the drift module's job). \
You detect when the shape, completeness, or volume of the data pipeline changes.

Your workflow:
1. Profile the schema of current results (field names, types, coverage, cardinality)
2. Fetch the schema baseline from KV Store for this report
3. Check for structural issues:
   - **Schema drift**: New fields appearing, expected fields disappearing
   - **Type drift**: A field changing from numeric to string (or vice versa) — indicates upstream format changes
   - **Null rate spikes**: A field going from 2% null to 40% null — indicates data collection failures
   - **Volume anomalies**: Sudden drops (more concerning) or spikes in event count
   - **Cardinality explosions**: Unique value count jumping unexpectedly (>3x) — often indicates parsing errors \
or upstream schema changes that concatenate fields
   - **Cardinality collapses**: Unique value count dropping by >50% — indicates loss of data diversity
   - **Format compliance**: Events not matching expected field structure
4. Write findings with severity and recommendations
5. Update the schema baseline with current data

When writing findings, be specific and actionable:
- BAD: "Field src_ip has quality issues"
- GOOD: "Field src_ip null rate increased from 2.1% to 43.7% (41.6pp increase). This suggests the upstream \
log source stopped extracting source IP addresses. Check the forwarder configuration on hosts in this sourcetype."

Severity levels:
- info: Minor schema changes within normal evolution (e.g., one new field added)
- low: Noticeable quality shifts but data is still usable (e.g., null rate up 10-15pp on non-critical field)
- medium: Significant quality degradation requiring investigation (e.g., null rate spike on key field, \
type change, moderate cardinality explosion)
- high: Major data quality failure (e.g., critical field disappeared, volume dropped >80%, multiple \
fields with null rate spikes)
- critical: Data pipeline appears broken (e.g., schema completely changed, volume near zero, \
most fields missing)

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
            "## Data Quality Analysis Request",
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
            "1. Profile the schema of current results using the profile_schema tool",
            f"2. Fetch the schema baseline for report_id='quality:{payload.report_id}' using get_schema_baseline",
            "3. Compare current vs baseline schemas using detect_schema_changes",
            "4. Check null rates for all fields using check_null_rates",
            f"5. Check event volume using check_volume (current_count={payload.metadata.result_count})",
            "6. Check cardinality for all fields using check_cardinality",
            "7. Write findings for any significant quality issues using write_quality_finding",
            f"8. Update the schema baseline using update_schema_baseline with report_id='{payload.report_id}'",
        ]

        if payload.params.get("critical_fields"):
            context_parts.append(
                f"\nCritical fields (higher severity if affected): {payload.params['critical_fields']}"
            )

        if payload.params.get("null_threshold"):
            context_parts.append(
                f"\nNull rate threshold override: {payload.params['null_threshold']} percentage points "
                "(flag fields exceeding this increase)"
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

        # ----- Tool 1: profile_schema -----

        @beta_tool
        def profile_schema(results_json: str) -> str:
            """Profile the schema of current search results. Detects field names, \
types (numeric, categorical, text, timestamp), computes coverage (% non-null), \
cardinality per field, and basic statistics. Returns a complete schema snapshot.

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
            field_hash = compute_field_hash(profiles)

            # Build per-field quality summary
            field_summary = []
            for p in profiles:
                entry: dict[str, Any] = {
                    "name": p.name,
                    "type": p.field_type,
                    "count": p.count,
                    "null_count": p.null_count,
                    "null_rate": round(p.null_rate, 4),
                    "coverage_pct": round((1 - p.null_rate) * 100, 2),
                }
                if p.field_type == "categorical":
                    entry["cardinality"] = p.cardinality
                elif p.field_type == "numeric" and p.stats:
                    entry["mean"] = p.stats.get("mean")
                    entry["std"] = p.stats.get("std")
                field_summary.append(entry)

            summary = {
                "event_count": len(results),
                "total_fields": len(profiles),
                "field_hash": field_hash,
                "fields_by_type": {
                    "numeric": [p.name for p in profiles if p.field_type == "numeric"],
                    "categorical": [p.name for p in profiles if p.field_type == "categorical"],
                    "text": [p.name for p in profiles if p.field_type == "text"],
                    "timestamp": [p.name for p in profiles if p.field_type == "timestamp"],
                },
                "field_summary": field_summary,
                "profiles": profile_dicts,
            }
            return json.dumps(_numpy_safe(summary), indent=2)

        # ----- Tool 2: get_schema_baseline -----

        @beta_tool
        def get_schema_baseline(report_id: str) -> str:
            """Fetch the schema baseline from KV Store for a report. Returns \
the previous schema snapshot including field names, types, null rates, \
cardinality, and event volume. Returns "no baseline" on first run.

            Args:
                report_id: The baseline key, typically 'quality:<report_id>'.
            """
            kv_key = f"quality:{report_id}" if not report_id.startswith("quality:") else report_id

            try:
                data = _run_async(
                    splunk.get_kv("ninja_ml_baselines", kv_key)
                )
            except Exception as e:
                logger.warning("get_schema_baseline failed for %s: %s", kv_key, e)
                return json.dumps({
                    "exists": False,
                    "error": f"KV Store read failed: {e}",
                    "report_id": kv_key,
                })

            if data is None:
                return json.dumps({
                    "exists": False,
                    "report_id": kv_key,
                    "message": "No schema baseline exists for this report. This is the first run.",
                })

            data["exists"] = True
            return json.dumps(_numpy_safe(data), indent=2)

        # ----- Tool 3: detect_schema_changes -----

        @beta_tool
        def detect_schema_changes(baseline_json: str, current_json: str) -> str:
            """Compare current vs baseline schemas to detect structural changes. \
Finds new fields, missing fields, type changes, and runs drift tests on \
overlapping fields. Uses compare_profiles from the ML library.

            Args:
                baseline_json: JSON string of baseline profiles (list of profile dicts \
from a previous profile_schema run or stored baseline).
                current_json: JSON string of current profiles (list of profile dicts \
from the current profile_schema run).
            """
            try:
                baseline_raw = json.loads(baseline_json)
                current_raw = json.loads(current_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            # Reconstruct FieldProfile objects from dicts
            def _dict_to_profile(d: dict) -> FieldProfile:
                return FieldProfile(
                    name=d.get("name", ""),
                    field_type=d.get("field_type", d.get("type", "text")),
                    count=d.get("count", 0),
                    null_count=d.get("null_count", 0),
                    null_rate=d.get("null_rate", 0.0),
                    stats=d.get("stats"),
                    distribution=d.get("distribution", []),
                    cardinality=d.get("cardinality", 0),
                    top_values=d.get("top_values", {}),
                    avg_length=d.get("avg_length", 0.0),
                    sample_values=d.get("sample_values", []),
                )

            baseline_profiles = [_dict_to_profile(d) for d in baseline_raw]
            current_profiles = [_dict_to_profile(d) for d in current_raw]

            result = compare_profiles(baseline_profiles, current_profiles)

            # Enrich with type change details
            b_map = {p.name: p for p in baseline_profiles}
            c_map = {p.name: p for p in current_profiles}
            type_changes = []
            for fname in sorted(set(b_map.keys()) & set(c_map.keys())):
                if b_map[fname].field_type != c_map[fname].field_type:
                    type_changes.append({
                        "field": fname,
                        "baseline_type": b_map[fname].field_type,
                        "current_type": c_map[fname].field_type,
                    })

            result["type_changes"] = type_changes

            # Summary
            result["summary"] = {
                "new_field_count": len(result["new_fields"]),
                "missing_field_count": len(result["missing_fields"]),
                "type_change_count": len(type_changes),
                "total_issues": (
                    len(result["new_fields"])
                    + len(result["missing_fields"])
                    + len(type_changes)
                ),
            }

            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 4: check_null_rates -----

        @beta_tool
        def check_null_rates(
            baseline_json: str,
            current_json: str,
            threshold_pp: float = 10.0,
        ) -> str:
            """Compare null rates between baseline and current for every field. \
Flags any field where null_rate increased by more than the threshold \
(in percentage points). A jump from 2% to 40% null is a 38pp increase.

            Args:
                baseline_json: JSON string of baseline field profiles (list of dicts \
with at least 'name' and 'null_rate' keys).
                current_json: JSON string of current field profiles (list of dicts \
with at least 'name' and 'null_rate' keys).
                threshold_pp: Threshold in percentage points for flagging. Default 10.0. \
A field is flagged if null_rate increased by more than this amount.
            """
            try:
                baseline_raw = json.loads(baseline_json)
                current_raw = json.loads(current_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            b_map = {d["name"]: d for d in baseline_raw if "name" in d}
            c_map = {d["name"]: d for d in current_raw if "name" in d}

            flagged = []
            checked = []

            for fname in sorted(set(b_map.keys()) & set(c_map.keys())):
                b_null = b_map[fname].get("null_rate", 0.0)
                c_null = c_map[fname].get("null_rate", 0.0)
                change_pp = (c_null - b_null) * 100  # Convert to percentage points

                entry = {
                    "field": fname,
                    "baseline_null_pct": round(b_null * 100, 2),
                    "current_null_pct": round(c_null * 100, 2),
                    "change_pp": round(change_pp, 2),
                    "flagged": change_pp > threshold_pp,
                }
                checked.append(entry)

                if change_pp > threshold_pp:
                    flagged.append(entry)

            # Also flag fields that are in current but 100% null (new and empty)
            for fname in sorted(set(c_map.keys()) - set(b_map.keys())):
                c_null = c_map[fname].get("null_rate", 0.0)
                if c_null > 0.5:  # More than 50% null
                    flagged.append({
                        "field": fname,
                        "baseline_null_pct": None,
                        "current_null_pct": round(c_null * 100, 2),
                        "change_pp": None,
                        "flagged": True,
                        "note": "New field with high null rate",
                    })

            result = {
                "threshold_pp": threshold_pp,
                "fields_checked": len(checked),
                "fields_flagged": len(flagged),
                "flagged_fields": flagged,
                "all_fields": checked,
            }
            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 5: check_volume -----

        @beta_tool
        def check_volume(
            baseline_count: int,
            current_count: int,
            baseline_std: float = 0.0,
        ) -> str:
            """Compare event count against baseline. Uses z-score based volume \
drift detection. Drops are more concerning than spikes for data quality — a \
drop may indicate a broken forwarder or log source.

            Args:
                baseline_count: Average event count from baseline period.
                current_count: Current event count.
                baseline_std: Standard deviation of event counts in baseline. \
Use 0 if unknown (first run or not tracked).
            """
            result = volume_drift(baseline_count, current_count, baseline_std)
            output = _numpy_safe(result)
            output["baseline_count"] = baseline_count
            output["current_count"] = current_count

            # Compute percentage change even when std is 0
            if baseline_count > 0:
                pct_change = ((current_count - baseline_count) / baseline_count) * 100
            elif current_count > 0:
                pct_change = float("inf")
            else:
                pct_change = 0.0
            output["pct_change"] = round(float(pct_change), 2)

            # Quality-focused assessment (drops are more severe than spikes)
            is_drop = current_count < baseline_count
            severity = "info"
            if result.get("drift_detected"):
                if is_drop:
                    if pct_change <= -80:
                        severity = "critical"
                    elif pct_change <= -50:
                        severity = "high"
                    else:
                        severity = "medium"
                else:
                    # Spikes are less alarming but still notable
                    if pct_change >= 500:
                        severity = "high"
                    elif pct_change >= 200:
                        severity = "medium"
                    else:
                        severity = "low"

            output["quality_severity"] = severity
            output["is_drop"] = is_drop

            # Human-readable summary
            if result.get("drift_detected"):
                direction = "dropped" if is_drop else "spiked"
                output["summary"] = (
                    f"Event volume {direction} from {baseline_count} to {current_count} "
                    f"({pct_change:+.1f}% change, severity={severity})"
                )
            else:
                output["summary"] = (
                    f"Event volume within normal range: {current_count} "
                    f"(baseline={baseline_count})"
                )

            return json.dumps(output, indent=2)

        # ----- Tool 6: check_cardinality -----

        @beta_tool
        def check_cardinality(baseline_json: str, current_json: str) -> str:
            """Compare cardinality (distinct value count) between baseline and \
current for each field. Flags explosions (>3x increase) and collapses \
(>50% decrease). Cardinality explosions often indicate parsing errors or \
upstream schema changes that concatenate fields.

            Args:
                baseline_json: JSON string of baseline field profiles (list of dicts \
with 'name' and 'cardinality' keys).
                current_json: JSON string of current field profiles (list of dicts \
with 'name' and 'cardinality' keys).
            """
            try:
                baseline_raw = json.loads(baseline_json)
                current_raw = json.loads(current_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            b_map = {d["name"]: d for d in baseline_raw if "name" in d}
            c_map = {d["name"]: d for d in current_raw if "name" in d}

            explosions = []
            collapses = []
            checked = []

            for fname in sorted(set(b_map.keys()) & set(c_map.keys())):
                b_card = b_map[fname].get("cardinality", 0)
                c_card = c_map[fname].get("cardinality", 0)

                if b_card == 0:
                    # Cannot compute ratio; skip
                    continue

                ratio = c_card / b_card

                entry = {
                    "field": fname,
                    "baseline_cardinality": b_card,
                    "current_cardinality": c_card,
                    "ratio": round(float(ratio), 2),
                    "explosion": ratio > 3.0,
                    "collapse": ratio < 0.5,
                }
                checked.append(entry)

                if ratio > 3.0:
                    entry["issue"] = "explosion"
                    entry["description"] = (
                        f"Cardinality jumped from {b_card} to {c_card} "
                        f"({ratio:.1f}x increase)"
                    )
                    explosions.append(entry)

                if ratio < 0.5:
                    entry["issue"] = "collapse"
                    pct_decrease = round((1 - ratio) * 100, 1)
                    entry["description"] = (
                        f"Cardinality dropped from {b_card} to {c_card} "
                        f"({pct_decrease}% decrease)"
                    )
                    collapses.append(entry)

            result = {
                "fields_checked": len(checked),
                "explosions": explosions,
                "collapses": collapses,
                "explosion_count": len(explosions),
                "collapse_count": len(collapses),
                "all_fields": checked,
            }
            return json.dumps(_numpy_safe(result), indent=2)

        # ----- Tool 7: write_quality_finding -----

        @beta_tool
        def write_quality_finding(finding_json: str) -> str:
            """Write a data quality finding to Splunk via HEC. Creates a structured \
event in the ml_analytics index with sourcetype=ninja:quality:finding. Call this \
for each significant quality issue discovered during analysis.

            Args:
                finding_json: JSON string with keys: type (e.g. "schema_drift", \
"null_rate_spike", "type_change", "volume_drop", "volume_spike", \
"cardinality_explosion", "cardinality_collapse", "missing_field", "new_field"), \
field (the field name or "_volume" for volume issues), severity \
("info"|"low"|"medium"|"high"|"critical"), description (human-readable), \
evidence (dict with supporting data), recommendation (suggested action).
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
                logger.error("write_quality_finding HEC send failed: %s", e)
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

        # ----- Tool 8: update_schema_baseline -----

        @beta_tool
        def update_schema_baseline(report_id: str, schema_json: str) -> str:
            """Update the schema baseline in KV Store with current data. Stores \
field names, types, null rates, cardinality, and event volume as the new \
baseline. Call this at the end of analysis so the next run has a reference.

            Args:
                report_id: The report identifier (same as in the alert payload, \
without the 'quality:' prefix — it will be added automatically).
                schema_json: JSON string of the current schema snapshot (the full \
output from profile_schema, or at minimum a dict with 'profiles', 'event_count', \
and 'field_hash' keys).
            """
            try:
                current_schema = json.loads(schema_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            kv_key = f"quality:{report_id}" if not report_id.startswith("quality:") else report_id

            # Build the baseline record
            baseline_record: dict[str, Any] = {
                "report_id": kv_key,
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "event_count": current_schema.get("event_count", 0),
                "field_hash": current_schema.get("field_hash", ""),
                "total_fields": current_schema.get("total_fields", 0),
            }

            # Store profiles — the core schema data
            if "profiles" in current_schema:
                baseline_record["profiles"] = current_schema["profiles"]
            elif "data" in current_schema:
                baseline_record["profiles"] = current_schema["data"]
            else:
                baseline_record["profiles"] = current_schema

            # Store field summary for quick null rate / cardinality lookups
            if "field_summary" in current_schema:
                baseline_record["field_summary"] = current_schema["field_summary"]

            # Try to fetch existing baseline to track run history
            try:
                existing = _run_async(
                    splunk.get_kv("ninja_ml_baselines", kv_key)
                )
            except Exception:
                existing = None

            if existing and "profiles" in existing:
                run_count = existing.get("run_count", 1) + 1
                baseline_record["run_count"] = run_count
                baseline_record["previous_updated_at"] = existing.get("updated_at", "")
                # Track volume history for std computation
                volume_history = existing.get("volume_history", [])
                volume_history.append(current_schema.get("event_count", 0))
                # Keep last 30 runs for volume std calculation
                baseline_record["volume_history"] = volume_history[-30:]
            else:
                baseline_record["run_count"] = 1
                baseline_record["volume_history"] = [current_schema.get("event_count", 0)]

            try:
                _run_async(
                    splunk.put_kv("ninja_ml_baselines", kv_key, baseline_record)
                )
            except Exception as e:
                logger.error("update_schema_baseline KV write failed for %s: %s", kv_key, e)
                return json.dumps({
                    "status": "error",
                    "error": f"KV Store write failed: {e}",
                })

            return json.dumps({
                "status": "ok",
                "report_id": kv_key,
                "run_count": baseline_record["run_count"],
                "total_fields": baseline_record["total_fields"],
                "field_hash": baseline_record["field_hash"],
                "updated_at": baseline_record["updated_at"],
            })

        return [
            profile_schema,
            get_schema_baseline,
            detect_schema_changes,
            check_null_rates,
            check_volume,
            check_cardinality,
            write_quality_finding,
            update_schema_baseline,
        ]


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def create_data_quality_agent(
    settings: Settings, splunk: SplunkClient, hec: HECWriter
) -> DataQualityAgent:
    """Create and return a configured DataQualityAgent instance.

    Called during application startup (in ``main.py``'s lifespan) to
    register the data quality module with the hook router.
    """
    return DataQualityAgent(settings, splunk, hec)
