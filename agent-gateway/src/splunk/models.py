"""
Pydantic models for all Splunk data structures used by the ML Agent Gateway.

These models represent:
- AlertPayload: the incoming webhook from a Splunk alert action
- ModuleResult: standardized output produced by every agent module
- Supporting types: AlertMetadata, Finding, Action
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AlertMetadata(BaseModel):
    """Contextual metadata attached to every incoming Splunk alert payload."""

    sid: str = Field(default="", description="Splunk search job ID")
    earliest_time: str = Field(default="", description="Search window earliest time")
    latest_time: str = Field(default="", description="Search window latest time")
    result_count: int = Field(default=0, description="Number of results returned by the search")
    run_time: float = Field(default=0.0, description="Search execution time in seconds")
    server_host: str = Field(default="", description="Splunk server hostname that fired the alert")
    payload_size_bytes: int = Field(
        default=0,
        description="Size of the results payload in bytes, reported by the alert action for early rejection",
    )


class AlertPayload(BaseModel):
    """
    Payload delivered by a Splunk alert action to the gateway.

    The ``module`` field determines which agent processes the request.
    ``results`` contains the raw search result rows as returned by Splunk.
    """

    module: str = Field(
        description="Target agent module: drift | data_quality | ml_lifecycle | es | feedback"
    )
    report_id: str = Field(
        description="Stable identifier for baseline tracking across alert firings"
    )
    search_name: str = Field(description="Name of the Splunk saved search that fired this alert")
    app: str = Field(default="TA-Splunk_Ninja", description="Splunk app context")
    results: list[dict[str, Any]] = Field(
        default_factory=list, description="Search result rows from the alert"
    )
    metadata: AlertMetadata = Field(default_factory=AlertMetadata)
    params: dict[str, Any] = Field(
        default_factory=dict, description="Alert action parameters (thresholds, flags, etc.)"
    )
    hec_config: dict[str, Any] = Field(
        default_factory=dict,
        description="HEC return path config from the TA connection (url, token, index, verify_ssl)",
    )


class Finding(BaseModel):
    """
    A single analytic finding produced by a module run.

    ``evidence`` carries raw statistical artifacts (p-values, test statistics,
    sample values) so downstream consumers can reproduce or audit the result.
    """

    type: str = Field(
        description="Finding category: mean_shift | distribution_drift | outlier | anomaly | etc."
    )
    field: str = Field(description="Field or metric the finding relates to")
    severity: str = Field(
        description="Severity level: info | low | medium | high | critical"
    )
    description: str = Field(description="Human-readable explanation of the finding")
    evidence: dict[str, Any] = Field(
        default_factory=dict,
        description="Supporting data: p-value, test statistic, sample values, etc.",
    )
    recommendation: str = Field(
        default="",
        description="Optional suggested remediation or next action",
    )


class Action(BaseModel):
    """
    A side-effect action taken by a module during its run.

    Recorded so auditors can trace what state was written where.
    """

    type: str = Field(
        description="Action category: hec_write | kv_update | kv_delete | alert_suppressed | etc."
    )
    target: str = Field(description="Destination index, KV collection, or resource name")
    detail: str = Field(description="Human-readable description of what was written or changed")


class ModuleResult(BaseModel):
    """
    Standardized output returned by every agent module after processing an alert.

    ``findings`` is the primary list of analytic conclusions.
    ``actions_taken`` records any mutations made to Splunk state (HEC writes,
    KV store updates) so the caller can emit an audit trail.
    """

    module: str = Field(description="Module that produced this result")
    report_id: str = Field(description="Matches the report_id from the originating AlertPayload")
    timestamp: datetime = Field(description="UTC timestamp when this result was produced")
    severity: str = Field(
        description="Overall severity rolled up from findings: info | low | medium | high | critical"
    )
    summary: str = Field(description="Human-readable 1-2 sentence summary of the module run")
    findings: list[Finding] = Field(default_factory=list)
    actions_taken: list[Action] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(
        default_factory=dict,
        description="Module-specific numeric metrics (counts, rates, scores)",
    )
