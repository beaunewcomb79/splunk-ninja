"""
Async Splunk HTTP Event Collector (HEC) writer.

Provides three levels of abstraction:
  - ``send_event``   — single arbitrary dict
  - ``send_events``  — batch of dicts (newline-delimited JSON)
  - ``send_finding`` — convenience wrapper for :class:`~src.splunk.models.Finding`

All methods are async.  Call ``close()`` (or use as an async context manager)
when done.

:class:`HECWriter` uses the gateway's own Splunk settings.
:class:`ConnectionHECWriter` writes to the connection that sent an alert.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from src.config import SplunkConfig
from src.splunk.models import Finding, HECReturnPath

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

    default_index = "ninja"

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
        index: str | None = None,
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
            Destination Splunk index; defaults to ``default_index``.
        sourcetype:
            Splunk sourcetype for the event.
        host:
            Optional host value; omitted from the HEC payload if empty.
        """
        index = index or self.default_index
        payload = self._build_payload(event, index, sourcetype, host)
        logger.debug("HEC send_event sourcetype=%s index=%s", sourcetype, index)
        await self._post(json.dumps(payload))

    async def send_events(
        self,
        events: list[dict[str, Any]],
        index: str | None = None,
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
            Destination Splunk index applied to all events in the batch;
            defaults to ``default_index``.
        sourcetype:
            Splunk sourcetype applied to all events in the batch.
        """
        if not events:
            logger.debug("send_events called with empty list — skipping")
            return

        index = index or self.default_index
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


class HECWriteError(Exception):
    """A write to a connection's HEC endpoint failed.  Safe to log and show."""


class ConnectionHECWriter(HECWriter):
    """
    Writer for the HEC endpoint named in an alert's :class:`HECReturnPath`.

    Differs from :class:`HECWriter` because the endpoint is chosen by the
    request and the writer is used only by module tools:

    - Each write opens its own client.  Tools run every write in a new event
      loop, and a kept-alive connection cannot be reused in another loop.
    - Errors carry the HEC status and code but never the response text, which
      the endpoint controls and which could echo the token.
    """

    def __init__(self, return_path: HECReturnPath) -> None:
        self._return_path = return_path
        self.default_index = return_path.index or HECWriter.default_index

    async def _post(self, body: str) -> None:
        target = self._return_path
        try:
            async with httpx.AsyncClient(
                verify=target.verify_ssl, timeout=30.0, follow_redirects=False
            ) as client:
                response = await client.post(
                    f"{target.url}{_HEC_ENDPOINT}",
                    content=body.encode(),
                    headers={
                        "Authorization": f"Splunk {target.token.get_secret_value()}",
                        "Content-Type": "application/json",
                    },
                )
        except httpx.HTTPError as exc:
            raise HECWriteError(f"{target.netloc} not reachable ({type(exc).__name__})") from exc

        if response.status_code not in (200, 201):
            raise HECWriteError(
                f"{target.netloc} returned status {response.status_code}"
                f" (HEC code {_hec_code(response)})"
            )

    async def close(self) -> None:
        """Nothing to close; clients live only as long as one write."""


def _hec_code(response: httpx.Response) -> int | None:
    """Return Splunk's numeric HEC error code, if the response has one."""
    try:
        code = response.json()["code"]
    except (ValueError, KeyError, TypeError):
        return None
    return code if isinstance(code, int) else None
