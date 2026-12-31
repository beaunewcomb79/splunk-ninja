"""
Async Splunk REST API client.

Covers the two primary interaction surfaces used by agent modules:
  - SPL query execution via the jobs/export endpoint
  - KV Store CRUD (read, write, list, delete)

All methods are async and share a single httpx.AsyncClient for connection
reuse.  Call ``close()`` (or use as an async context manager) when done.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from src.config import SplunkConfig

logger = logging.getLogger(__name__)


class SearchError(Exception):
    """Splunk rejected or could not finish a search. The message is Splunk's own."""


@dataclass
class SearchResult:
    rows: list[dict[str, Any]]
    run_ms: int
    truncated: bool = False
    messages: list[str] = field(default_factory=list)


class SplunkClient:
    """
    Async client for the Splunk REST API.

    Parameters
    ----------
    config:
        A populated :class:`~src.config.SplunkConfig` instance.

    Usage::

        async with SplunkClient(config) as client:
            rows = await client.run_query("index=_internal | head 5")
    """

    def __init__(self, config: SplunkConfig) -> None:
        self._config = config
        self._client = httpx.AsyncClient(
            base_url=f"https://{config.host}:{config.rest_port}",
            auth=config.require_auth() if config.password else None,
            verify=config.verify_ssl,
            timeout=120.0,
        )

    # ------------------------------------------------------------------
    # SPL query
    # ------------------------------------------------------------------

    async def run_query(
        self,
        query: str,
        earliest: str = "-24h",
        latest: str = "now",
        max_results: int = 1000,
    ) -> list[dict[str, Any]]:
        """
        Execute an SPL query and return result rows as a list of dicts.

        Uses the ``/services/search/jobs/export`` endpoint with
        ``output_mode=json`` so results stream back without a separate
        job-poll loop.

        Parameters
        ----------
        query:
            SPL search string (e.g. ``"index=_internal | head 10"``).
        earliest:
            Splunk time modifier for the start of the search window.
        latest:
            Splunk time modifier for the end of the search window.
        max_results:
            Maximum number of result rows to return.

        Returns
        -------
        list[dict]
            One dict per result row.  Field names are the keys.
        """
        logger.debug("run_query earliest=%s latest=%s query=%r", earliest, latest, query[:200])

        response = await self._client.post(
            "/services/search/jobs/export",
            data={
                "search": query if query.lstrip().startswith(("search ", "|")) else f"search {query}",
                "earliest_time": earliest,
                "latest_time": latest,
                "output_mode": "json",
                "count": max_results,
            },
        )
        response.raise_for_status()

        rows: list[dict[str, Any]] = []
        for line in response.text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Skipping non-JSON line from export: %r", line[:120])
                continue

            # jobs/export wraps each result in {"preview": false, "result": {...}}
            if "result" in obj:
                rows.append(obj["result"])

        logger.debug("run_query returned %d rows", len(rows))
        return rows

    async def search(
        self,
        query: str,
        earliest: str = "-24h",
        latest: str = "now",
        max_rows: int = 100,
        timeout_s: int = 60,
    ) -> SearchResult:
        """Run a search and report its time and Splunk's own error text.

        Reading stops after ``max_rows``, which also ends the search in Splunk.
        Raises :class:`SearchError` when Splunk rejects or cannot finish it.
        """
        started = time.monotonic()
        rows: list[dict[str, Any]] = []
        notes: list[str] = []
        truncated = False
        data = {
            "search": query if query.lstrip().startswith(("search ", "|")) else f"search {query}",
            "earliest_time": earliest,
            "latest_time": latest,
            "output_mode": "json",
            "preview": "false",
            "max_time": timeout_s,
        }
        try:
            async with self._client.stream(
                "POST", "/services/search/jobs/export", data=data, timeout=timeout_s + 10
            ) as response:
                if response.status_code != 200:
                    raise SearchError(_message_text(await response.aread()))
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    obj = json.loads(line)
                    for message in obj.get("messages", []):
                        if message.get("type") in ("ERROR", "FATAL"):
                            raise SearchError(message.get("text", "Search failed"))
                        notes.append(message.get("text", ""))
                    if "result" in obj:
                        if len(rows) == max_rows:
                            truncated = True
                            break
                        rows.append(obj["result"])
        except httpx.TimeoutException as exc:
            raise SearchError(f"Search did not finish within {timeout_s} s") from exc
        except httpx.HTTPError as exc:
            raise SearchError(f"Splunk is not reachable ({type(exc).__name__})") from exc
        return SearchResult(rows, int((time.monotonic() - started) * 1000), truncated, notes)

    async def parse_commands(self, query: str) -> list[dict[str, Any]]:
        """Return the search's commands with macros expanded, as Splunk parses them.

        Raises :class:`SearchError` with Splunk's text when the SPL is invalid. The
        export endpoint cannot be used for that: it answers 200 with an empty body.
        """
        try:
            response = await self._client.post(
                "/services/search/v2/parser",
                data={
                    "q": query if query.lstrip().startswith(("search ", "|")) else f"search {query}",
                    "output_mode": "json",
                    # Without this Splunk RUNS every subsearch while parsing.
                    "parse_only": "true",
                },
                timeout=15,
            )
        except httpx.HTTPError as exc:
            raise SearchError(f"Splunk is not reachable ({type(exc).__name__})") from exc
        if response.status_code != 200:
            raise SearchError(_message_text(response.content))
        return response.json().get("commands", [])

    async def get_views(self, name: str) -> list[dict[str, str]]:
        """Every dashboard with this exact name, as ``{"app", "xml"}``."""
        try:
            response = await self._client.get(
                "/servicesNS/-/-/data/ui/views",
                params={"output_mode": "json", "count": 0, "search": f'name="{name}"'},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SearchError(f"Splunk is not reachable ({type(exc).__name__})") from exc
        return [
            {"app": e["acl"]["app"], "xml": e["content"].get("eai:data", "")}
            for e in response.json().get("entry", []) if e["name"] == name
        ]

    # ------------------------------------------------------------------
    # KV Store
    # ------------------------------------------------------------------

    def _kv_base(self, collection: str, app: str) -> str:
        return f"/servicesNS/nobody/{app}/storage/collections/data/{collection}"

    async def get_kv(
        self,
        collection: str,
        key: str,
        app: str = "Splunk_Ninja",
    ) -> dict[str, Any] | None:
        """
        Read a single record from a KV Store collection by its ``_key``.

        Returns ``None`` if the record does not exist (HTTP 404).
        """
        url = f"{self._kv_base(collection, app)}/{key}"
        response = await self._client.get(url, params={"output_mode": "json"})

        if response.status_code == 404:
            return None

        response.raise_for_status()
        return response.json()  # type: ignore[return-value]

    async def put_kv(
        self,
        collection: str,
        key: str,
        data: dict[str, Any],
        app: str = "Splunk_Ninja",
    ) -> None:
        """
        Write or update a record in a KV Store collection.

        If a record with ``key`` already exists it is replaced; otherwise a
        new record is created.  The ``_key`` field in ``data`` is set to
        ``key`` so the record can be retrieved by the same key later.

        Parameters
        ----------
        collection:
            KV Store collection name (must exist in ``collections.conf``).
        key:
            Stable identifier for this record.
        data:
            Payload to store.  Must be JSON-serialisable.
        app:
            Splunk app that owns the collection.
        """
        payload = dict(data)
        payload["_key"] = key

        # Try to update first; fall back to insert if the record is new.
        url = f"{self._kv_base(collection, app)}/{key}"
        response = await self._client.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json"},
        )

        if response.status_code == 404:
            # Record does not exist — insert via the collection endpoint.
            insert_response = await self._client.post(
                self._kv_base(collection, app),
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            insert_response.raise_for_status()
            return

        response.raise_for_status()

    async def list_kv(
        self,
        collection: str,
        query: str = "{}",
        app: str = "Splunk_Ninja",
    ) -> list[dict[str, Any]]:
        """
        List records from a KV Store collection.

        Parameters
        ----------
        collection:
            KV Store collection name.
        query:
            JSON query filter string (Splunk KV Store MongoDB-style).
            Defaults to ``"{}"`` which returns all records.
        app:
            Splunk app that owns the collection.

        Returns
        -------
        list[dict]
            All matching records, each including the ``_key`` field.
        """
        response = await self._client.get(
            self._kv_base(collection, app),
            params={"output_mode": "json", "query": query},
        )
        response.raise_for_status()
        result = response.json()
        # Splunk returns either a list directly or wraps in {"entry": [...]}
        if isinstance(result, list):
            return result  # type: ignore[return-value]
        return result.get("entry", [])

    async def delete_kv(
        self,
        collection: str,
        key: str,
        app: str = "Splunk_Ninja",
    ) -> None:
        """
        Delete a single record from a KV Store collection by its ``_key``.

        Silently succeeds if the record does not exist (HTTP 404 ignored).
        """
        url = f"{self._kv_base(collection, app)}/{key}"
        response = await self._client.delete(url)

        if response.status_code == 404:
            logger.debug("delete_kv: key %r not found in %s — ignoring", key, collection)
            return

        response.raise_for_status()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def close(self) -> None:
        """Close the underlying HTTP client and release connections."""
        await self._client.aclose()

    async def __aenter__(self) -> SplunkClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()


def _message_text(body: bytes) -> str:
    """Pull the readable text out of a Splunk REST error body."""
    try:
        messages = json.loads(body).get("messages", [])
        return "; ".join(m.get("text", "") for m in messages) or "Splunk rejected the search"
    except (ValueError, AttributeError):
        return "Splunk rejected the search"
