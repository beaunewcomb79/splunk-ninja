"""
Enterprise Security module agent.

Enhances Splunk Enterprise Security with ML-powered threat scoring,
behavioral anomaly detection, and automated notable event enrichment.
Bridges drift/quality/ML signals into security operations by building
entity baselines, scoring risk via anomaly detection, enriching notable
events with ML context, and detecting multi-stage attack sequences.

This module works WITH Splunk Enterprise Security, not instead of it.
It layers ML intelligence on top of the existing ES risk framework,
correlation searches, and notable event pipeline.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

import numpy as np
from anthropic import beta_tool

from src.agents.base import BaseModule
from src.config import Settings
from src.ml import (
    descriptive_stats,
    detect_changepoints,
    isolation_forest,
    volume_drift,
    z_score_detect,
)
from src.splunk.client import SplunkClient
from src.splunk.hec import HECWriter
from src.splunk.models import AlertPayload

logger = logging.getLogger(__name__)

# Entity types recognised by ES
_ENTITY_TYPES = ("user", "host", "ip")

# Behavior dimensions tracked per entity
_BEHAVIOR_DIMENSIONS = (
    "login_frequency",
    "data_volume_bytes",
    "unique_destinations",
    "hour_of_day_entropy",
    "geo_spread",
    "failed_auth_rate",
    "privileged_access_rate",
    "new_process_rate",
)

# MITRE ATT&CK stage ordering for sequence analysis
_ATTACK_STAGES = [
    "reconnaissance",
    "initial_access",
    "execution",
    "persistence",
    "privilege_escalation",
    "defense_evasion",
    "credential_access",
    "discovery",
    "lateral_movement",
    "collection",
    "command_and_control",
    "exfiltration",
    "impact",
]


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


def _clamp_risk(score: float) -> float:
    """Clamp a risk score to the 0-100 range used by ES."""
    return max(0.0, min(100.0, float(score)))


def _baseline_key(entity_type: str, entity_id: str) -> str:
    """Build the KV Store key for an entity baseline."""
    return f"es:{entity_type}:{entity_id}"


def _compute_behavior_vector(rows: list[dict]) -> dict[str, float]:
    """Compute a behavior vector from raw SPL result rows.

    Each dimension is the mean (or appropriate aggregate) of the
    corresponding field across all rows.  Missing fields default to 0.
    """
    vector: dict[str, float] = {}
    for dim in _BEHAVIOR_DIMENSIONS:
        vals = []
        for row in rows:
            raw = row.get(dim)
            if raw is not None:
                try:
                    vals.append(float(raw))
                except (TypeError, ValueError):
                    continue
        if vals:
            vector[dim] = float(np.mean(vals))
        else:
            vector[dim] = 0.0
    return vector


def _compute_dimension_stats(rows: list[dict]) -> dict[str, dict]:
    """Compute descriptive stats per behavior dimension from raw rows."""
    result: dict[str, dict] = {}
    for dim in _BEHAVIOR_DIMENSIONS:
        vals = []
        for row in rows:
            raw = row.get(dim)
            if raw is not None:
                try:
                    vals.append(float(raw))
                except (TypeError, ValueError):
                    continue
        if vals:
            arr = np.array(vals, dtype=float)
            result[dim] = descriptive_stats(arr)
        else:
            result[dim] = {"mean": 0.0, "std": 0.0, "count": 0}
    return result


def _score_vector_against_baseline(
    current: dict[str, float],
    baseline: dict[str, dict],
) -> tuple[float, dict[str, float], list[str]]:
    """Score a current behavior vector against a baseline.

    Returns (overall_risk_score, dimension_scores, explanations).
    Uses z-score per dimension, then combines via max and weighted mean.
    """
    dim_scores: dict[str, float] = {}
    explanations: list[str] = []

    for dim in _BEHAVIOR_DIMENSIONS:
        c_val = current.get(dim, 0.0)
        b_stats = baseline.get(dim, {})
        b_mean = b_stats.get("mean", 0.0)
        b_std = b_stats.get("std", 0.0)

        if b_std > 0:
            z = abs(c_val - b_mean) / b_std
        elif c_val != b_mean:
            z = 5.0  # No variance in baseline but value changed -- flag it
        else:
            z = 0.0

        # Map z-score to 0-100 risk (sigmoid-like scaling)
        risk = _clamp_risk((z / 5.0) * 100.0)
        dim_scores[dim] = risk

        if z > 3.0:
            direction = "above" if c_val > b_mean else "below"
            explanations.append(
                f"{dim}: current={c_val:.2f} is {z:.1f} std devs {direction} "
                f"baseline mean={b_mean:.2f} (std={b_std:.2f})"
            )

    if dim_scores:
        # Overall score: weighted combination of max and mean
        max_score = max(dim_scores.values())
        mean_score = float(np.mean(list(dim_scores.values())))
        overall = _clamp_risk(0.6 * max_score + 0.4 * mean_score)
    else:
        overall = 0.0

    return overall, dim_scores, explanations


# ---------------------------------------------------------------------------
# ESAgent
# ---------------------------------------------------------------------------

class ESAgent(BaseModule):
    """Enterprise Security module agent.

    Enhances Splunk ES with ML-powered entity scoring, behavioral anomaly
    detection, notable event enrichment, and multi-stage attack detection.
    """

    name = "es"
    description = (
        "Enhance Splunk Enterprise Security with ML-powered threat scoring, "
        "behavioral anomaly detection, and automated notable event enrichment"
    )

    system_prompt = """\
You are an Enterprise Security ML specialist. You enhance Splunk ES with \
machine-learning intelligence — behavioral baselines, risk scoring, notable \
event enrichment, and multi-stage attack detection.

Your workflow depends on the type of request:

## Entity Risk Scoring
1. Understand the entity (user, host, or IP) and the security context
2. Build or retrieve the behavioral baseline for the entity using build_entity_baseline
3. Score the entity's current behavior against its baseline using score_entity
4. If the score is elevated, run detect_behavior_anomaly for deeper analysis
5. Write findings and risk modifiers to Splunk

## Notable Event Enrichment
1. Receive notable event data from a correlation search
2. Pull the related entity's baseline
3. Compute how unusual the triggering behavior is using enrich_notable
4. Add ML context: risk score, deviation explanation, recommended urgency
5. Write enrichment back to Splunk via write_es_finding

## Attack Sequence Detection
1. Receive a batch of events for a suspicious entity
2. Use analyze_attack_sequence to detect multi-stage patterns
3. Map events to MITRE ATT&CK stages
4. Assess progression confidence and timeline
5. Write findings with MITRE references

## Threshold Tuning
1. Analyze correlation search performance using suggest_threshold_adjustment
2. Compute false positive rates from disposition data
3. Recommend tighter/looser thresholds with statistical justification

When writing findings, be specific about the security implications:
- BAD: "User is anomalous"
- GOOD: "user jsmith logged in from 3 new countries in 24h (baseline: 1 country \
over 30 days). Login frequency 4.2 std devs above normal. Geographic spread \
increased 340%. This pattern is consistent with credential compromise (T1078)."

Risk score scale (0-100, compatible with ES risk framework):
- 0-20: Normal behavior, no action needed
- 21-40: Slightly unusual, monitor
- 41-60: Suspicious, investigate when combined with other signals
- 61-80: High risk, prioritize investigation
- 81-100: Critical, immediate response recommended

Severity mapping:
- info: Risk 0-20
- low: Risk 21-40
- medium: Risk 41-60
- high: Risk 61-80
- critical: Risk 81-100

Always include:
- Statistical evidence (z-scores, deviation percentages, p-values)
- MITRE ATT&CK references where applicable (e.g., "T1078 - Valid Accounts")
- Specific recommended actions
- Context about what "normal" looks like for this entity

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
        """Build the user message for Claude with alert data and ES context."""
        context_parts = [
            "## Enterprise Security Analysis Request",
            f"Report: {payload.report_id} ({payload.search_name})",
            f"App: {payload.app}",
            f"Time range: {payload.metadata.earliest_time} to {payload.metadata.latest_time}",
            f"Result count: {payload.metadata.result_count}",
        ]

        # Detect request type from params
        request_type = payload.params.get("request_type", "auto")
        if request_type != "auto":
            context_parts.append(f"Request type: {request_type}")

        # Entity context if provided
        entity_type = payload.params.get("entity_type", "")
        entity_id = payload.params.get("entity_id", "")
        if entity_type and entity_id:
            context_parts.append(f"Entity: {entity_type}={entity_id}")

        # Threat category if specified
        threat_category = payload.params.get("threat_category", "")
        if threat_category:
            context_parts.append(f"Threat category: {threat_category}")

        # MITRE reference if specified
        mitre_ref = payload.params.get("mitre_technique", "")
        if mitre_ref:
            context_parts.append(f"MITRE ATT&CK: {mitre_ref}")

        # Correlation search name (for threshold tuning)
        corr_search = payload.params.get("correlation_search", "")
        if corr_search:
            context_parts.append(f"Correlation search: {corr_search}")

        context_parts.extend([
            "",
            f"## Search Results ({len(payload.results)} rows)",
            "```json",
            json.dumps(payload.results[:100], indent=2),
            "```",
            "",
            "## Instructions",
        ])

        # Route instructions based on request type
        if request_type == "enrich_notable":
            context_parts.extend([
                "1. For each notable event, identify the primary entity (user, host, or IP)",
                "2. Build or retrieve the entity's behavioral baseline using build_entity_baseline",
                "3. Enrich each notable event using enrich_notable",
                "4. Write enrichments to Splunk using write_es_finding",
                "5. If ML risk score is high, also write a risk modifier using update_risk_score",
            ])
        elif request_type == "score_entities":
            context_parts.extend([
                f"1. Build behavioral baselines for the entities using build_entity_baseline",
                "2. Score each entity using score_entity",
                "3. For entities with elevated scores, run detect_behavior_anomaly for batch analysis",
                "4. Write findings for suspicious entities using write_es_finding",
                "5. Update risk scores for flagged entities using update_risk_score",
            ])
        elif request_type == "attack_sequence":
            context_parts.extend([
                "1. Group events by entity",
                "2. Analyze event sequences using analyze_attack_sequence",
                "3. If attack patterns are detected, write detailed findings with MITRE references",
                "4. Update risk scores for involved entities using update_risk_score",
            ])
        elif request_type == "tune_thresholds":
            context_parts.extend([
                f"1. Analyze the correlation search '{corr_search}' using suggest_threshold_adjustment",
                "2. Review the recommendations and write findings",
                "3. Include statistical justification for any threshold changes",
            ])
        else:
            # Auto-detect: general analysis
            context_parts.extend([
                "1. Identify the entities and security context from the results",
                "2. Build behavioral baselines for key entities using build_entity_baseline",
                "3. Score entities against baselines using score_entity",
                "4. Check for multi-stage attack patterns using analyze_attack_sequence",
                "5. Pull threat intel context for any IPs/domains using get_threat_intel_context",
                "6. Enrich notable events if present using enrich_notable",
                "7. Write findings and risk modifiers for any significant detections",
            ])

        if payload.params.get("sensitivity"):
            context_parts.append(
                f"\nSensitivity level: {payload.params['sensitivity']} "
                "(adjust risk thresholds accordingly)"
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

        # ----- Tool 1: build_entity_baseline -----

        @beta_tool
        def build_entity_baseline(
            entity_type: str,
            entity_id: str,
            lookback_days: int = 30,
        ) -> str:
            """Build a behavioral baseline for an entity (user, host, or IP). \
Pulls historical behavior via SPL (login times, data volumes, accessed \
resources, geographic patterns). Computes a behavior vector with descriptive \
stats per dimension. Stores the baseline in KV Store for future scoring.

            Args:
                entity_type: Entity type — "user", "host", or "ip".
                entity_id: Entity identifier (e.g., username, hostname, IP address).
                lookback_days: Number of days of history to use for the baseline. \
Default 30 days.
            """
            if entity_type not in _ENTITY_TYPES:
                return json.dumps({
                    "error": f"Invalid entity_type '{entity_type}'. Must be one of: {_ENTITY_TYPES}",
                })

            # Build the SPL query based on entity type
            if entity_type == "user":
                spl = (
                    f'search index=notable OR index=risk '
                    f'user="{entity_id}" earliest=-{lookback_days}d latest=now '
                    f'| eval login_frequency=1 '
                    f'| eval data_volume_bytes=coalesce(bytes, bytes_out, 0) '
                    f'| eval unique_destinations=dest '
                    f'| eval hour_of_day=strftime(_time, "%H") '
                    f'| eval geo_spread=src_ip '
                    f'| eval failed_auth_rate=if(action="failure", 1, 0) '
                    f'| eval privileged_access_rate=if(user_type="admin" OR user_role="admin", 1, 0) '
                    f'| eval new_process_rate=0 '
                    f'| stats count as login_frequency, '
                    f'avg(data_volume_bytes) as data_volume_bytes, '
                    f'dc(unique_destinations) as unique_destinations, '
                    f'dc(hour_of_day) as hour_of_day_entropy, '
                    f'dc(geo_spread) as geo_spread, '
                    f'avg(failed_auth_rate) as failed_auth_rate, '
                    f'avg(privileged_access_rate) as privileged_access_rate, '
                    f'avg(new_process_rate) as new_process_rate '
                    f'by _time span=1d'
                )
            elif entity_type == "host":
                spl = (
                    f'search index=notable OR index=risk '
                    f'dest="{entity_id}" OR host="{entity_id}" earliest=-{lookback_days}d latest=now '
                    f'| eval data_volume_bytes=coalesce(bytes, bytes_in, bytes_out, 0) '
                    f'| eval unique_destinations=coalesce(dest, dest_ip, "") '
                    f'| eval hour_of_day=strftime(_time, "%H") '
                    f'| eval new_process_rate=if(isnotnull(process), 1, 0) '
                    f'| stats count as login_frequency, '
                    f'avg(data_volume_bytes) as data_volume_bytes, '
                    f'dc(unique_destinations) as unique_destinations, '
                    f'dc(hour_of_day) as hour_of_day_entropy, '
                    f'dc(src_ip) as geo_spread, '
                    f'avg(eval(if(action="failure", 1, 0))) as failed_auth_rate, '
                    f'avg(eval(if(signature="privileged", 1, 0))) as privileged_access_rate, '
                    f'avg(new_process_rate) as new_process_rate '
                    f'by _time span=1d'
                )
            else:  # ip
                spl = (
                    f'search index=notable OR index=risk '
                    f'src_ip="{entity_id}" OR dest_ip="{entity_id}" earliest=-{lookback_days}d latest=now '
                    f'| eval data_volume_bytes=coalesce(bytes, bytes_in, bytes_out, 0) '
                    f'| eval unique_destinations=coalesce(dest, dest_ip, "") '
                    f'| eval hour_of_day=strftime(_time, "%H") '
                    f'| stats count as login_frequency, '
                    f'avg(data_volume_bytes) as data_volume_bytes, '
                    f'dc(unique_destinations) as unique_destinations, '
                    f'dc(hour_of_day) as hour_of_day_entropy, '
                    f'values(src_ip) as geo_spread_raw, '
                    f'avg(eval(if(action="failure" OR action="blocked", 1, 0))) as failed_auth_rate, '
                    f'avg(eval(if(action="allowed", 0, 1))) as privileged_access_rate, '
                    f'dc(process) as new_process_rate '
                    f'by _time span=1d'
                )

            try:
                rows = _run_async(
                    splunk.run_query(spl, earliest=f"-{lookback_days}d", latest="now")
                )
            except Exception as e:
                logger.error("build_entity_baseline SPL query failed: %s", e)
                return json.dumps({
                    "error": f"SPL query failed: {e}",
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                })

            if not rows:
                return json.dumps({
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "status": "no_data",
                    "message": (
                        f"No historical data found for {entity_type}={entity_id} "
                        f"over {lookback_days} days. Cannot build baseline."
                    ),
                })

            # Compute behavior vector and dimension stats
            behavior_vector = _compute_behavior_vector(rows)
            dimension_stats = _compute_dimension_stats(rows)

            baseline_record = {
                "entity_type": entity_type,
                "entity_id": entity_id,
                "lookback_days": lookback_days,
                "data_points": len(rows),
                "built_at": datetime.now(timezone.utc).isoformat(),
                "behavior_vector": behavior_vector,
                "dimension_stats": dimension_stats,
            }

            # Store in KV Store
            kv_key = _baseline_key(entity_type, entity_id)
            try:
                _run_async(
                    splunk.put_kv("ninja_ml_baselines", kv_key, baseline_record)
                )
            except Exception as e:
                logger.error("build_entity_baseline KV write failed: %s", e)
                return json.dumps({
                    "error": f"KV Store write failed: {e}",
                    "baseline_computed": True,
                    "behavior_vector": _numpy_safe(behavior_vector),
                    "dimension_stats": _numpy_safe(dimension_stats),
                })

            return json.dumps({
                "status": "ok",
                "entity_type": entity_type,
                "entity_id": entity_id,
                "kv_key": kv_key,
                "data_points": len(rows),
                "lookback_days": lookback_days,
                "behavior_vector": _numpy_safe(behavior_vector),
                "dimension_summary": {
                    dim: {
                        "mean": round(stats.get("mean", 0), 4),
                        "std": round(stats.get("std", 0), 4),
                        "count": stats.get("count", 0),
                    }
                    for dim, stats in dimension_stats.items()
                },
            }, indent=2)

        # ----- Tool 2: score_entity -----

        @beta_tool
        def score_entity(
            entity_type: str,
            entity_id: str,
            current_behavior_json: str = "",
        ) -> str:
            """Score an entity's current behavior against its baseline. Uses \
z-score anomaly detection on the behavior vector. Returns a risk score (0-100), \
individual dimension scores, and a text explanation of what's unusual.

            Args:
                entity_type: Entity type — "user", "host", or "ip".
                entity_id: Entity identifier.
                current_behavior_json: Optional JSON string of current behavior \
vector (dict with dimension names as keys and float values). If empty, pulls \
the latest behavior from Splunk (last 24 hours).
            """
            if entity_type not in _ENTITY_TYPES:
                return json.dumps({
                    "error": f"Invalid entity_type '{entity_type}'. Must be one of: {_ENTITY_TYPES}",
                })

            # Fetch baseline
            kv_key = _baseline_key(entity_type, entity_id)
            try:
                baseline_data = _run_async(
                    splunk.get_kv("ninja_ml_baselines", kv_key)
                )
            except Exception as e:
                return json.dumps({
                    "error": f"Failed to fetch baseline: {e}",
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                })

            if baseline_data is None:
                return json.dumps({
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "status": "no_baseline",
                    "message": (
                        f"No baseline found for {entity_type}={entity_id}. "
                        "Use build_entity_baseline first."
                    ),
                })

            dimension_stats = baseline_data.get("dimension_stats", {})

            # Get current behavior
            if current_behavior_json:
                try:
                    current = json.loads(current_behavior_json)
                except json.JSONDecodeError as e:
                    return json.dumps({"error": f"Invalid JSON: {e}"})
            else:
                # Pull last 24h from Splunk
                entity_filter = {
                    "user": f'user="{entity_id}"',
                    "host": f'(dest="{entity_id}" OR host="{entity_id}")',
                    "ip": f'(src_ip="{entity_id}" OR dest_ip="{entity_id}")',
                }[entity_type]

                spl = (
                    f'search index=notable OR index=risk '
                    f'{entity_filter} earliest=-24h latest=now '
                    f'| eval data_volume_bytes=coalesce(bytes, bytes_out, 0) '
                    f'| stats count as login_frequency, '
                    f'avg(data_volume_bytes) as data_volume_bytes, '
                    f'dc(dest) as unique_destinations, '
                    f'dc(strftime(_time, "%H")) as hour_of_day_entropy, '
                    f'dc(src_ip) as geo_spread, '
                    f'avg(eval(if(action="failure", 1, 0))) as failed_auth_rate, '
                    f'avg(eval(if(user_type="admin", 1, 0))) as privileged_access_rate, '
                    f'dc(process) as new_process_rate'
                )

                try:
                    rows = _run_async(
                        splunk.run_query(spl, earliest="-24h", latest="now")
                    )
                except Exception as e:
                    return json.dumps({
                        "error": f"Failed to pull current behavior: {e}",
                    })

                if not rows:
                    return json.dumps({
                        "entity_type": entity_type,
                        "entity_id": entity_id,
                        "risk_score": 0,
                        "message": "No recent activity found for this entity in the last 24h.",
                    })

                current = _compute_behavior_vector(rows)

            # Score against baseline
            overall_score, dim_scores, explanations = _score_vector_against_baseline(
                current, dimension_stats
            )

            # Determine severity
            if overall_score >= 81:
                severity = "critical"
            elif overall_score >= 61:
                severity = "high"
            elif overall_score >= 41:
                severity = "medium"
            elif overall_score >= 21:
                severity = "low"
            else:
                severity = "info"

            return json.dumps(_numpy_safe({
                "entity_type": entity_type,
                "entity_id": entity_id,
                "risk_score": round(overall_score, 2),
                "severity": severity,
                "dimension_scores": {k: round(v, 2) for k, v in dim_scores.items()},
                "current_behavior": current,
                "baseline_built_at": baseline_data.get("built_at", "unknown"),
                "baseline_data_points": baseline_data.get("data_points", 0),
                "explanations": explanations if explanations else ["All dimensions within normal range."],
            }), indent=2)

        # ----- Tool 3: detect_behavior_anomaly -----

        @beta_tool
        def detect_behavior_anomaly(behaviors_json: str) -> str:
            """Analyze a batch of entity behaviors for anomalies. Accepts a list \
of entity behavior vectors, runs Isolation Forest anomaly detection, and returns \
flagged entities with scores and explanations.

            Args:
                behaviors_json: JSON array of objects, each with "entity_type", \
"entity_id", and behavior dimension fields (login_frequency, data_volume_bytes, \
unique_destinations, hour_of_day_entropy, geo_spread, failed_auth_rate, \
privileged_access_rate, new_process_rate).
            """
            try:
                behaviors = json.loads(behaviors_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(behaviors, list) or len(behaviors) < 2:
                return json.dumps({
                    "error": "Need at least 2 entity behavior vectors for anomaly detection.",
                })

            # Build the feature matrix
            entity_ids = []
            feature_rows = []
            for b in behaviors:
                entity_ids.append(f"{b.get('entity_type', '?')}:{b.get('entity_id', '?')}")
                row = []
                for dim in _BEHAVIOR_DIMENSIONS:
                    try:
                        row.append(float(b.get(dim, 0)))
                    except (TypeError, ValueError):
                        row.append(0.0)
                feature_rows.append(row)

            data = np.array(feature_rows, dtype=float)

            # Run Isolation Forest
            contamination = min(0.3, max(0.05, 2.0 / len(behaviors)))
            result = isolation_forest(data, contamination=contamination)

            anomaly_indices = result.get("anomaly_indices", [])
            scores = result.get("scores", np.array([]))

            flagged = []
            for idx in anomaly_indices:
                entity_label = entity_ids[idx] if idx < len(entity_ids) else f"unknown_{idx}"
                score = float(scores[idx]) if idx < len(scores) else 0.0
                # Convert isolation forest score to 0-100 risk
                # IF scores: more negative = more anomalous
                risk = _clamp_risk((1.0 - (score + 0.5)) * 100.0)

                # Find which dimensions are most anomalous for this entity
                entity_row = data[idx]
                col_means = np.nanmean(data, axis=0)
                col_stds = np.nanstd(data, axis=0)
                col_stds[col_stds == 0] = 1.0
                z_scores = np.abs((entity_row - col_means) / col_stds)
                top_dims = np.argsort(-z_scores)[:3]

                dim_explanations = []
                for d_idx in top_dims:
                    dim_name = _BEHAVIOR_DIMENSIONS[d_idx]
                    z = float(z_scores[d_idx])
                    if z > 1.5:
                        dim_explanations.append(
                            f"{dim_name}: z={z:.2f} (value={entity_row[d_idx]:.2f}, "
                            f"mean={col_means[d_idx]:.2f})"
                        )

                flagged.append({
                    "entity": entity_label,
                    "risk_score": round(risk, 2),
                    "isolation_score": round(score, 4),
                    "anomalous_dimensions": dim_explanations,
                })

            return json.dumps(_numpy_safe({
                "total_entities": len(behaviors),
                "anomalies_detected": len(flagged),
                "contamination_rate": round(contamination, 4),
                "flagged_entities": sorted(flagged, key=lambda x: -x["risk_score"]),
            }), indent=2)

        # ----- Tool 4: enrich_notable -----

        @beta_tool
        def enrich_notable(
            notable_json: str,
            entity_type: str = "",
            entity_id: str = "",
        ) -> str:
            """Enrich a notable event with ML context. Given a notable event \
from a correlation search, pulls the entity's baseline, computes how unusual \
the triggering event is, and adds risk modifiers. Returns enrichment fields: \
ml_risk_score, ml_explanation, ml_baseline_deviation, ml_recommended_urgency.

            Args:
                notable_json: JSON string of the notable event fields (dict with \
keys like rule_name, urgency, owner, status, security_domain, etc.).
                entity_type: Entity type to focus on — "user", "host", or "ip". \
If empty, auto-detects from notable event fields.
                entity_id: Entity identifier. If empty, auto-detects from notable \
event fields.
            """
            try:
                notable = json.loads(notable_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            # Auto-detect entity if not provided
            if not entity_type or not entity_id:
                # Try user first, then host, then IP
                if notable.get("user") and notable["user"] not in ("unknown", "-", "N/A"):
                    entity_type = "user"
                    entity_id = notable["user"]
                elif notable.get("dest") and notable["dest"] not in ("unknown", "-", "N/A"):
                    entity_type = "host"
                    entity_id = notable["dest"]
                elif notable.get("src_ip") and notable["src_ip"] not in ("unknown", "-", "N/A"):
                    entity_type = "ip"
                    entity_id = notable["src_ip"]
                else:
                    return json.dumps({
                        "error": "Cannot auto-detect entity. Provide entity_type and entity_id.",
                        "notable_fields": list(notable.keys()),
                    })

            # Fetch baseline
            kv_key = _baseline_key(entity_type, entity_id)
            try:
                baseline_data = _run_async(
                    splunk.get_kv("ninja_ml_baselines", kv_key)
                )
            except Exception as e:
                logger.warning("enrich_notable baseline fetch failed: %s", e)
                baseline_data = None

            enrichment: dict[str, Any] = {
                "entity_type": entity_type,
                "entity_id": entity_id,
                "rule_name": notable.get("rule_name", notable.get("search_name", "unknown")),
                "original_urgency": notable.get("urgency", "unknown"),
            }

            if baseline_data is None:
                # No baseline -- limited enrichment
                enrichment.update({
                    "ml_risk_score": 50,
                    "ml_explanation": (
                        f"No behavioral baseline exists for {entity_type}={entity_id}. "
                        "Unable to assess deviation. Recommend building a baseline."
                    ),
                    "ml_baseline_deviation": "unknown",
                    "ml_recommended_urgency": notable.get("urgency", "medium"),
                    "baseline_available": False,
                })
            else:
                # Compute current behavior from the notable event itself
                current = {}
                for dim in _BEHAVIOR_DIMENSIONS:
                    val = notable.get(dim)
                    if val is not None:
                        try:
                            current[dim] = float(val)
                        except (TypeError, ValueError):
                            current[dim] = 0.0
                    else:
                        current[dim] = 0.0

                dimension_stats = baseline_data.get("dimension_stats", {})
                overall_score, dim_scores, explanations = _score_vector_against_baseline(
                    current, dimension_stats
                )

                # Map score to recommended urgency
                if overall_score >= 81:
                    rec_urgency = "critical"
                elif overall_score >= 61:
                    rec_urgency = "high"
                elif overall_score >= 41:
                    rec_urgency = "medium"
                elif overall_score >= 21:
                    rec_urgency = "low"
                else:
                    rec_urgency = "informational"

                # Compute overall deviation percentage
                deviations = []
                for dim in _BEHAVIOR_DIMENSIONS:
                    c_val = current.get(dim, 0.0)
                    b_stats = dimension_stats.get(dim, {})
                    b_mean = b_stats.get("mean", 0.0)
                    if b_mean != 0:
                        dev_pct = abs((c_val - b_mean) / b_mean) * 100
                        deviations.append(dev_pct)

                avg_deviation = float(np.mean(deviations)) if deviations else 0.0

                explanation_text = "; ".join(explanations) if explanations else (
                    f"Entity {entity_type}={entity_id} behavior is within normal "
                    "parameters based on ML baseline analysis."
                )

                enrichment.update({
                    "ml_risk_score": round(overall_score, 2),
                    "ml_explanation": explanation_text,
                    "ml_baseline_deviation": f"{avg_deviation:.1f}%",
                    "ml_recommended_urgency": rec_urgency,
                    "ml_dimension_scores": {k: round(v, 2) for k, v in dim_scores.items()},
                    "baseline_available": True,
                    "baseline_built_at": baseline_data.get("built_at", "unknown"),
                    "baseline_data_points": baseline_data.get("data_points", 0),
                })

            return json.dumps(_numpy_safe(enrichment), indent=2)

        # ----- Tool 5: analyze_attack_sequence -----

        @beta_tool
        def analyze_attack_sequence(events_json: str) -> str:
            """Analyze a sequence of events for multi-stage attack patterns. \
Looks for common patterns: reconnaissance, credential access, lateral movement, \
exfiltration. Maps events to MITRE ATT&CK stages and assesses progression. \
Returns: pattern detected (bool), confidence, stage progression, and timeline.

            Args:
                events_json: JSON array of event dicts, each with at least "_time" \
(epoch or ISO), and ideally "action", "category", "signature", "mitre_technique", \
"src", "dest", and/or "user" fields.
            """
            try:
                events = json.loads(events_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            if not isinstance(events, list) or len(events) < 2:
                return json.dumps({
                    "pattern_detected": False,
                    "message": "Need at least 2 events for sequence analysis.",
                })

            # Sort events by time
            def _parse_time(evt: dict) -> float:
                t = evt.get("_time", "0")
                try:
                    return float(t)
                except (TypeError, ValueError):
                    try:
                        dt = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
                        return dt.timestamp()
                    except (TypeError, ValueError):
                        return 0.0

            events_sorted = sorted(events, key=_parse_time)

            # Map events to MITRE stages
            # Heuristic mapping based on common field values
            stage_keywords = {
                "reconnaissance": ["scan", "probe", "recon", "discovery", "enumeration", "T1595", "T1592", "T1589"],
                "initial_access": ["phish", "exploit", "brute", "spray", "T1566", "T1190", "T1078"],
                "execution": ["execute", "powershell", "cmd", "script", "T1059", "T1204"],
                "persistence": ["persist", "registry", "scheduled", "startup", "T1547", "T1053"],
                "privilege_escalation": ["privilege", "escalat", "sudo", "runas", "T1068", "T1548"],
                "defense_evasion": ["evas", "disable", "obfuscat", "clear", "T1070", "T1562"],
                "credential_access": ["credential", "password", "hash", "kerberos", "mimikatz", "T1003", "T1110"],
                "discovery": ["whoami", "net user", "systeminfo", "ipconfig", "T1082", "T1016", "T1087"],
                "lateral_movement": ["lateral", "psexec", "wmi", "rdp", "ssh", "T1021", "T1570"],
                "collection": ["collect", "archive", "compress", "stage", "T1560", "T1074"],
                "command_and_control": ["c2", "beacon", "callback", "tunnel", "T1071", "T1573"],
                "exfiltration": ["exfil", "upload", "transfer", "T1041", "T1048", "T1567"],
                "impact": ["encrypt", "ransom", "destroy", "wipe", "T1486", "T1485"],
            }

            event_stages: list[dict] = []
            for evt in events_sorted:
                # Build a searchable text from event fields
                search_text = " ".join(
                    str(v).lower()
                    for v in [
                        evt.get("action", ""),
                        evt.get("category", ""),
                        evt.get("signature", ""),
                        evt.get("mitre_technique", ""),
                        evt.get("rule_name", ""),
                        evt.get("tag", ""),
                    ]
                    if v
                )

                matched_stage = None
                matched_confidence = 0.0
                for stage, keywords in stage_keywords.items():
                    matches = sum(1 for kw in keywords if kw.lower() in search_text)
                    if matches > 0:
                        confidence = min(1.0, matches / 3.0)
                        if confidence > matched_confidence:
                            matched_stage = stage
                            matched_confidence = confidence

                event_stages.append({
                    "time": _parse_time(evt),
                    "stage": matched_stage,
                    "confidence": round(matched_confidence, 2),
                    "action": evt.get("action", ""),
                    "signature": evt.get("signature", ""),
                    "mitre_technique": evt.get("mitre_technique", ""),
                })

            # Check for stage progression
            observed_stages = [
                es["stage"]
                for es in event_stages
                if es["stage"] is not None
            ]

            if not observed_stages:
                return json.dumps({
                    "pattern_detected": False,
                    "total_events": len(events),
                    "mapped_events": 0,
                    "message": "No events could be mapped to MITRE ATT&CK stages.",
                })

            # Check if stages progress forward in the kill chain
            stage_indices = [_ATTACK_STAGES.index(s) for s in observed_stages if s in _ATTACK_STAGES]

            if len(stage_indices) < 2:
                return json.dumps(_numpy_safe({
                    "pattern_detected": False,
                    "total_events": len(events),
                    "mapped_events": len(observed_stages),
                    "unique_stages": list(set(observed_stages)),
                    "message": "Only one attack stage observed. No multi-stage pattern.",
                }))

            # Detect forward progression
            is_progressing = any(
                stage_indices[i + 1] > stage_indices[i]
                for i in range(len(stage_indices) - 1)
            )

            unique_stages = list(dict.fromkeys(observed_stages))  # preserve order
            stage_count = len(set(observed_stages))

            # Compute progression confidence
            if is_progressing and stage_count >= 3:
                progression_confidence = min(0.95, 0.4 + (stage_count * 0.15))
            elif is_progressing and stage_count >= 2:
                progression_confidence = min(0.7, 0.3 + (stage_count * 0.15))
            else:
                progression_confidence = max(0.1, stage_count * 0.1)

            # Use changepoint detection on the stage indices as a time series
            if len(stage_indices) >= 4:
                cp_result = detect_changepoints(np.array(stage_indices, dtype=float))
                n_phases = cp_result.get("n_segments", 1)
            else:
                n_phases = 1

            # Build timeline
            timeline = []
            for es in event_stages:
                if es["stage"] is not None:
                    timeline.append({
                        "time": es["time"],
                        "stage": es["stage"],
                        "confidence": es["confidence"],
                        "action": es["action"],
                    })

            # Compute time span
            times = [es["time"] for es in event_stages if es["time"] > 0]
            time_span_seconds = (max(times) - min(times)) if len(times) >= 2 else 0

            return json.dumps(_numpy_safe({
                "pattern_detected": is_progressing and stage_count >= 2,
                "confidence": round(progression_confidence, 2),
                "total_events": len(events),
                "mapped_events": len(observed_stages),
                "unique_stages": unique_stages,
                "stage_count": stage_count,
                "stage_progression": is_progressing,
                "attack_phases": n_phases,
                "time_span_seconds": round(time_span_seconds, 0),
                "timeline": timeline[:50],  # Cap output
            }), indent=2)

        # ----- Tool 6: suggest_threshold_adjustment -----

        @beta_tool
        def suggest_threshold_adjustment(
            correlation_search: str,
            lookback_days: int = 30,
        ) -> str:
            """Analyze a correlation search's recent hits and recommend threshold \
changes. Pulls recent notable events for the search, computes false positive \
rates based on disposition, and suggests whether to tighten or loosen thresholds. \
Uses statistical analysis on the triggering values.

            Args:
                correlation_search: Name of the correlation search to analyze.
                lookback_days: Days of history to analyze. Default 30.
            """
            # Pull notable events for this correlation search
            spl = (
                f'search index=notable search_name="{correlation_search}" '
                f'earliest=-{lookback_days}d latest=now '
                f'| eval is_false_positive=if(status_label="Closed" AND '
                f'status_description="*false*positive*", 1, 0) '
                f'| eval is_true_positive=if(status_label="Closed" AND '
                f'status_description!="*false*positive*" AND urgency!="informational", 1, 0) '
                f'| stats count as total_notables, '
                f'sum(is_false_positive) as false_positives, '
                f'sum(is_true_positive) as true_positives, '
                f'values(urgency) as urgencies, '
                f'avg(risk_score) as avg_risk_score, '
                f'stdev(risk_score) as std_risk_score, '
                f'min(risk_score) as min_risk_score, '
                f'max(risk_score) as max_risk_score, '
                f'avg(info_min_time) as avg_trigger_time, '
                f'values(status_label) as statuses'
            )

            try:
                rows = _run_async(
                    splunk.run_query(spl, earliest=f"-{lookback_days}d", latest="now")
                )
            except Exception as e:
                return json.dumps({
                    "error": f"Failed to query notables: {e}",
                    "correlation_search": correlation_search,
                })

            if not rows:
                return json.dumps({
                    "correlation_search": correlation_search,
                    "status": "no_data",
                    "message": f"No notable events found for '{correlation_search}' in {lookback_days} days.",
                })

            row = rows[0]
            total = int(float(row.get("total_notables", 0)))
            fp = int(float(row.get("false_positives", 0)))
            tp = int(float(row.get("true_positives", 0)))
            unresolved = total - fp - tp

            if total == 0:
                return json.dumps({
                    "correlation_search": correlation_search,
                    "status": "no_data",
                    "message": "Zero notable events found.",
                })

            fp_rate = fp / total if total > 0 else 0.0
            tp_rate = tp / total if total > 0 else 0.0

            avg_risk = float(row.get("avg_risk_score", 0) or 0)
            std_risk = float(row.get("std_risk_score", 0) or 0)
            min_risk = float(row.get("min_risk_score", 0) or 0)
            max_risk = float(row.get("max_risk_score", 0) or 0)

            # Generate recommendation
            recommendation: dict[str, Any] = {
                "correlation_search": correlation_search,
                "lookback_days": lookback_days,
                "total_notables": total,
                "false_positives": fp,
                "true_positives": tp,
                "unresolved": unresolved,
                "false_positive_rate": round(fp_rate, 4),
                "true_positive_rate": round(tp_rate, 4),
                "risk_score_stats": {
                    "mean": round(avg_risk, 2),
                    "std": round(std_risk, 2),
                    "min": round(min_risk, 2),
                    "max": round(max_risk, 2),
                },
            }

            if fp_rate > 0.5:
                recommendation["action"] = "tighten"
                recommendation["urgency"] = "high"
                recommendation["explanation"] = (
                    f"False positive rate is {fp_rate:.0%} ({fp}/{total} notables). "
                    f"This is excessive. Recommend raising the threshold to reduce noise. "
                    f"Current risk score range: {min_risk:.0f}-{max_risk:.0f} "
                    f"(mean={avg_risk:.1f}, std={std_risk:.1f}). "
                    f"Consider setting threshold to mean + 1 std = {avg_risk + std_risk:.1f}."
                )
                recommendation["suggested_threshold"] = round(avg_risk + std_risk, 2)
            elif fp_rate > 0.3:
                recommendation["action"] = "tighten_slightly"
                recommendation["urgency"] = "medium"
                recommendation["explanation"] = (
                    f"False positive rate is {fp_rate:.0%} ({fp}/{total} notables). "
                    f"Moderately high. Consider a modest threshold increase. "
                    f"Suggested: mean + 0.5 std = {avg_risk + 0.5 * std_risk:.1f}."
                )
                recommendation["suggested_threshold"] = round(avg_risk + 0.5 * std_risk, 2)
            elif tp_rate > 0.7 and total < 5:
                recommendation["action"] = "loosen"
                recommendation["urgency"] = "low"
                recommendation["explanation"] = (
                    f"True positive rate is high ({tp_rate:.0%}) but volume is very low "
                    f"({total} notables in {lookback_days} days). The threshold may be too "
                    f"strict, missing real threats. Consider lowering to mean - 0.5 std = "
                    f"{avg_risk - 0.5 * std_risk:.1f}."
                )
                recommendation["suggested_threshold"] = round(
                    max(0, avg_risk - 0.5 * std_risk), 2
                )
            else:
                recommendation["action"] = "keep"
                recommendation["urgency"] = "info"
                recommendation["explanation"] = (
                    f"Current thresholds appear well-calibrated. "
                    f"FP rate: {fp_rate:.0%}, TP rate: {tp_rate:.0%}, "
                    f"total notables: {total} in {lookback_days} days."
                )

            return json.dumps(recommendation, indent=2)

        # ----- Tool 7: get_threat_intel_context -----

        @beta_tool
        def get_threat_intel_context(
            indicator: str,
            indicator_type: str = "ip",
        ) -> str:
            """Pull threat intel context from Splunk for IPs, domains, or hashes. \
Queries the threat intel KV stores or lookup tables. Returns known indicators \
and their severity.

            Args:
                indicator: The indicator value (e.g., IP address, domain, file hash).
                indicator_type: Type of indicator — "ip", "domain", or "hash".
            """
            valid_types = ("ip", "domain", "hash")
            if indicator_type not in valid_types:
                return json.dumps({
                    "error": f"Invalid indicator_type '{indicator_type}'. Must be one of: {valid_types}",
                })

            # Query the appropriate threat intel collection/lookup
            if indicator_type == "ip":
                spl = (
                    f'| inputlookup ip_intel '
                    f'| search ip="{indicator}" '
                    f'| table ip, threat_key, description, threat_group, weight, '
                    f'threat_category, updated_at'
                )
            elif indicator_type == "domain":
                spl = (
                    f'| inputlookup domain_intel '
                    f'| search domain="{indicator}" '
                    f'| table domain, threat_key, description, threat_group, weight, '
                    f'threat_category, updated_at'
                )
            else:  # hash
                spl = (
                    f'| inputlookup file_intel '
                    f'| search file_hash="{indicator}" '
                    f'| table file_hash, file_name, threat_key, description, '
                    f'threat_group, weight, threat_category, updated_at'
                )

            try:
                rows = _run_async(splunk.run_query(spl, earliest="-1s", latest="now"))
            except Exception as e:
                logger.warning("Threat intel lookup failed: %s", e)
                # Fall back to a broader search in threat_activity index
                fallback_spl = (
                    f'search index=threat_activity "{indicator}" '
                    f'| head 10 '
                    f'| table _time, threat_key, description, threat_group, weight, '
                    f'threat_category, src, dest, file_hash'
                )
                try:
                    rows = _run_async(splunk.run_query(fallback_spl, earliest="-90d", latest="now"))
                except Exception as e2:
                    return json.dumps({
                        "indicator": indicator,
                        "indicator_type": indicator_type,
                        "found": False,
                        "error": f"Both lookup and search failed: {e2}",
                    })

            if not rows:
                return json.dumps({
                    "indicator": indicator,
                    "indicator_type": indicator_type,
                    "found": False,
                    "message": "No threat intel found for this indicator.",
                })

            # Compute overall threat severity from weight field
            weights = []
            for r in rows:
                try:
                    weights.append(float(r.get("weight", 0)))
                except (TypeError, ValueError):
                    pass

            max_weight = max(weights) if weights else 0
            if max_weight >= 8:
                threat_severity = "critical"
            elif max_weight >= 6:
                threat_severity = "high"
            elif max_weight >= 4:
                threat_severity = "medium"
            elif max_weight >= 1:
                threat_severity = "low"
            else:
                threat_severity = "info"

            return json.dumps({
                "indicator": indicator,
                "indicator_type": indicator_type,
                "found": True,
                "match_count": len(rows),
                "threat_severity": threat_severity,
                "max_weight": max_weight,
                "intel_records": rows[:20],  # Cap output
            }, indent=2)

        # ----- Tool 8: write_es_finding -----

        @beta_tool
        def write_es_finding(finding_json: str) -> str:
            """Write a security finding to Splunk via HEC. Creates a structured \
event with sourcetype ninja:es:enrichment or ninja:es:risk. Include MITRE \
ATT&CK mapping where applicable.

            Args:
                finding_json: JSON string with keys: type (e.g. "behavior_anomaly", \
"attack_sequence", "entity_risk", "threat_intel_match"), entity_type, entity_id, \
severity ("info"|"low"|"medium"|"high"|"critical"), description (human-readable), \
evidence (dict with supporting stats), recommendation (suggested action), and \
optionally mitre_technique (e.g. "T1078 - Valid Accounts").
            """
            try:
                data = json.loads(finding_json)
            except json.JSONDecodeError as e:
                return json.dumps({"error": f"Invalid JSON: {e}"})

            required = ["type", "severity", "description"]
            missing = [k for k in required if k not in data]
            if missing:
                return json.dumps({"error": f"Missing required keys: {missing}"})

            # Build the HEC event
            event: dict[str, Any] = {
                "module": module_name,
                "finding_type": data["type"],
                "entity_type": data.get("entity_type", "unknown"),
                "entity_id": data.get("entity_id", "unknown"),
                "severity": data["severity"],
                "description": data["description"],
                "recommendation": data.get("recommendation", ""),
                "mitre_technique": data.get("mitre_technique", ""),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            # Flatten evidence into event
            evidence = data.get("evidence", {})
            if isinstance(evidence, dict):
                for k, v in evidence.items():
                    event[f"evidence_{k}"] = v

            # Choose sourcetype based on finding type
            if data["type"] in ("entity_risk", "risk_update"):
                sourcetype = "ninja:es:risk"
            else:
                sourcetype = "ninja:es:enrichment"

            try:
                _run_async(
                    hec.send_event(event, sourcetype=sourcetype)
                )
            except Exception as e:
                logger.error("write_es_finding HEC send failed: %s", e)
                return json.dumps({
                    "status": "error",
                    "error": f"HEC write failed: {e}",
                })

            return json.dumps({
                "status": "ok",
                "finding_type": data["type"],
                "entity": f"{data.get('entity_type', '?')}:{data.get('entity_id', '?')}",
                "severity": data["severity"],
                "sourcetype": sourcetype,
            })

        # ----- Tool 9: update_risk_score -----

        @beta_tool
        def update_risk_score(
            risk_object: str,
            risk_object_type: str,
            risk_score: float,
            risk_message: str,
            mitre_technique: str = "",
        ) -> str:
            """Write a risk modifier to Splunk that the ES risk framework can \
ingest to adjust an entity's risk score. Creates an event with the standard \
risk fields that ES expects.

            Args:
                risk_object: The entity identifier (username, hostname, or IP).
                risk_object_type: Entity type — "user", "system", or "ip_address" \
(uses ES risk framework naming conventions, not our internal entity_type).
                risk_score: Risk score to add (0-100). This is additive — ES \
accumulates risk scores over time.
                risk_message: Human-readable explanation of why this risk score \
is being assigned.
                mitre_technique: Optional MITRE ATT&CK technique ID (e.g. \
"T1078 - Valid Accounts").
            """
            valid_types = ("user", "system", "ip_address")
            if risk_object_type not in valid_types:
                return json.dumps({
                    "error": (
                        f"Invalid risk_object_type '{risk_object_type}'. "
                        f"Must be one of: {valid_types} (ES risk framework types)."
                    ),
                })

            clamped_score = _clamp_risk(risk_score)

            event: dict[str, Any] = {
                "risk_object": risk_object,
                "risk_object_type": risk_object_type,
                "risk_score": clamped_score,
                "risk_message": risk_message,
                "search_name": "Ninja ML Agent Gateway - ES Module",
                "module": module_name,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            if mitre_technique:
                event["mitre_technique"] = mitre_technique
                # Extract technique ID for structured field
                technique_id = mitre_technique.split(" ")[0] if " " in mitre_technique else mitre_technique
                event["annotations.mitre_attack.mitre_technique_id"] = technique_id

            try:
                _run_async(
                    hec.send_event(
                        event,
                        sourcetype="ninja:es:risk",
                        index="risk",
                    )
                )
            except Exception as e:
                logger.error("update_risk_score HEC send failed: %s", e)
                return json.dumps({
                    "status": "error",
                    "error": f"HEC write failed: {e}",
                })

            return json.dumps({
                "status": "ok",
                "risk_object": risk_object,
                "risk_object_type": risk_object_type,
                "risk_score": clamped_score,
                "mitre_technique": mitre_technique,
            })

        return [
            build_entity_baseline,
            score_entity,
            detect_behavior_anomaly,
            enrich_notable,
            analyze_attack_sequence,
            suggest_threshold_adjustment,
            get_threat_intel_context,
            write_es_finding,
            update_risk_score,
        ]


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def create_es_agent(settings: Settings, splunk: SplunkClient, hec: HECWriter) -> ESAgent:
    """Create and return a configured ESAgent instance.

    Called during application startup (in ``main.py``'s lifespan) to
    register the ES module with the hook router.
    """
    return ESAgent(settings, splunk, hec)
