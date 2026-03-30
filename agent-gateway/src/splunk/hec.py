"""
Async Splunk HTTP Event Collector (HEC) writer.

Provides three levels of abstraction:
  - ``send_event``   — single arbitrary dict
  - ``send_events``  — batch of dicts (newline-delimited JSON)
  - ``send_finding`` — convenience wrapper for :class:`~src.splunk.models.Finding`

All methods are async.  Call ``close()`` (or use as an async context manager)
when done.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from src.config import SplunkConfig
from src.splunk.models import Finding

logger = logging.getLogger(__name__)

_HEC_ENDPOINT = "/services/collector/event"


class HECWriter:
    """
    Async writer for Splunk HTTP Event Collector.

    Parameters
    ----------
    config:
        A populated :class:`~src.config.SplunkConfig` instance.

    Usage::

        async with HECWriter(config) as hec:
            await hec.send_event({"msg": "hello"}, index="main")
    """

    def __init__(self, config: SplunkConfig) -> None:
        self._config = config
        self._client = httpx.AsyncClient(
            base_url=f"https://{config.host}:{config.hec_port}",
            headers={"Authorization": f"Splunk {config.hec_token}"},
            verify=config.verify_ssl,
            timeout=30.0,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_payload(
        self,
        event: dict[str, Any],
        index: str,
        sourcetype: str,
        host: str,
    ) -> dict[str, Any]:
        """Build a single HEC payload dict."""
        payload: dict[str, Any] = {
            "event": event,
            "index": index,
            "sourcetype": sourcetype,
        }
        if host:
            payload["host"] = host
        return payload

    async def _post(self, body: str) -> None:
        """POST raw body to the HEC endpoint, raise on non-2xx."""
        response = await self._client.post(
            _HEC_ENDPOINT,
            content=body.encode(),
            headers={"Content-Type": "application/json"},
        )
        if response.status_code not in (200, 201):
            logger.error(
                "HEC write failed status=%d body=%r", response.status_code, response.text[:200]
            )
        response.raise_for_status()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    async def send_event(
        self,
        event: dict[str, Any],
        index: str = "ml_analytics",
        sourcetype: str = "ninja:gateway:audit",
        host: str = "",
    ) -> None:
        """
        Send a single event dict to Splunk via HEC.

        Parameters
        ----------
        event:
            Arbitrary JSON-serialisable dict representing the event.
        index:
            Destination Splunk index.
        sourcetype:
            Splunk sourcetype for the event.
        host:
            Optional host value; omitted from the HEC payload if empty.
        """
        payload = self._build_payload(event, index, sourcetype, host)
        logger.debug("HEC send_event sourcetype=%s index=%s", sourcetype, index)
        await self._post(json.dumps(payload))

    async def send_events(
        self,
        events: list[dict[str, Any]],
        index: str = "ml_analytics",
        sourcetype: str = "ninja:gateway:audit",
    ) -> None:
        """
        Send multiple events to Splunk via HEC in a single batch request.

        Events are encoded as newline-delimited JSON — one HEC payload
        object per line — which the HEC endpoint accepts as a batch.

        Parameters
        ----------
        events:
            List of event dicts to send.
        index:
            Destination Splunk index applied to all events in the batch.
        sourcetype:
            Splunk sourcetype applied to all events in the batch.
        """
        if not events:
            logger.debug("send_events called with empty list — skipping")
            return

        lines = [
            json.dumps(self._build_payload(ev, index, sourcetype, host=""))
            for ev in events
        ]
        body = "\n".join(lines)
        logger.debug("HEC send_events count=%d sourcetype=%s index=%s", len(events), sourcetype, index)
        await self._post(body)

    async def send_finding(
        self,
        finding: Finding,
        module: str,
        report_id: str,
    ) -> None:
        """
        Send a :class:`~src.splunk.models.Finding` as a structured HEC event.

        The event dict is a flat representation of all Finding fields plus
        ``module`` and ``report_id`` context.  The sourcetype is derived
        from the module name: ``ninja:{module}:finding``.

        Parameters
        ----------
        finding:
            The Finding to ship.
        module:
            Name of the agent module that produced the finding.
        report_id:
            Stable report identifier from the originating AlertPayload.
        """
        event: dict[str, Any] = {
            "module": module,
            "report_id": report_id,
            "finding_type": finding.type,
            "field": finding.field,
            "severity": finding.severity,
            "description": finding.description,
            "recommendation": finding.recommendation,
            **finding.evidence,  # flatten evidence keys into the top-level event
        }

        sourcetype = f"ninja:{module}:finding"
        logger.debug(
            "HEC send_finding module=%s report_id=%s type=%s severity=%s",
            module,
            report_id,
            finding.type,
            finding.severity,
        )
        await self.send_event(event, sourcetype=sourcetype)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def close(self) -> None:
        """Close the underlying HTTP client and release connections."""
        await self._client.aclose()

    async def __aenter__(self) -> HECWriter:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()
