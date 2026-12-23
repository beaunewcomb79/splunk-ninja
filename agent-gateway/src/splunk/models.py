"""
Pydantic models for all Splunk data structures used by the ML Agent Gateway.

These models represent:
- AlertPayload: the incoming webhook from a Splunk alert action
- HECReturnPath: where the alert's connection wants findings written
- ModuleResult: standardized output produced by every agent module
- Supporting types: AlertMetadata, Finding, Action
"""

from __future__ import annotations

import ipaddress
import re
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

_HOSTNAME = re.compile(r"[a-z0-9._-]+")
_DEFAULT_PORTS = {"http": 80, "https": 443}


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


class HECReturnPath(BaseModel):
    """
    HEC endpoint of the Splunk connection that sent an alert.

    These values come from the request.  The URL is limited to a bare
    ``http(s)://host[:port]`` and stored in normalised form with an explicit
    port.  The token is a :class:`~pydantic.SecretStr` so it is masked whenever
    the payload is printed, logged or serialised.
    """

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    url: str = Field(description="HEC base URL, e.g. https://splunk:8088")
    token: SecretStr = Field(description="HEC token for this connection")
    index: str = Field(default="", description="Index for findings; empty uses the gateway default")
    verify_ssl: bool = Field(default=False, description="Verify the HEC TLS certificate")

    @field_validator("url")
    @classmethod
    def _normalise_url(cls, value: str) -> str:
        parts = urlsplit(value.strip())
        host = parts.hostname or ""
        if parts.scheme not in _DEFAULT_PORTS:
            raise ValueError("HEC URL must start with http:// or https://")
        if "@" in parts.netloc or parts.path not in ("", "/") or parts.query or parts.fragment:
            raise ValueError("HEC URL must be a base URL such as https://splunk:8088")
        if ":" in host:
            host = f"[{ipaddress.IPv6Address(host)}]"
        elif not _HOSTNAME.fullmatch(host):
            raise ValueError("HEC URL has no valid host")
        # ``port`` raises ValueError itself when it is not a valid port number.
        return f"{parts.scheme}://{host}:{parts.port or _DEFAULT_PORTS[parts.scheme]}"

    @field_validator("token")
    @classmethod
    def _printable_token(cls, value: SecretStr) -> SecretStr:
        # An illegal header value would be quoted in the HTTP client's exception.
        if not re.fullmatch(r"[\x21-\x7e]+", value.get_secret_value()):
            raise ValueError("HEC token must be printable ASCII without spaces")
        return value

    @field_validator("verify_ssl", mode="before")
    @classmethod
    def _blank_is_false(cls, value: Any) -> Any:
        # KV Store records can hold an empty string here.
        return False if value in ("", None) else value

    @property
    def netloc(self) -> str:
        """``host:port`` of the endpoint."""
        return urlsplit(self.url).netloc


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
    app: str = Field(default="Splunk_Ninja", description="Splunk app context")
    results: list[dict[str, Any]] = Field(
        default_factory=list, description="Search result rows from the alert"
    )
    metadata: AlertMetadata = Field(default_factory=AlertMetadata)
    params: dict[str, Any] = Field(
        default_factory=dict, description="Alert action parameters (thresholds, flags, etc.)"
    )
    hec: HECReturnPath | None = Field(
        default=None,
        description="HEC return path of the connection; absent means the gateway's own HEC",
    )

    @field_validator("hec", mode="before")
    @classmethod
    def _ignore_incomplete_hec(cls, value: Any) -> Any:
        """Treat settings without a URL or token as absent.

        Connections with no stored HEC token have always been sent this way.
        """
        if isinstance(value, dict) and not (value.get("url") and value.get("token")):
            return None
        return value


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
