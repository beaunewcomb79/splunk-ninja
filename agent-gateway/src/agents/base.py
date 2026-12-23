"""
Base module class for all agent modules.

Every module agent (drift, data_quality, ml_lifecycle, etc.) inherits from
:class:`BaseModule` and implements:

- ``get_tools()`` — returns ``@beta_tool`` decorated functions for the module
- ``build_context()`` — transforms an incoming alert payload into a user message

The base class handles the agentic loop: it feeds the user message plus tools
to the Anthropic tool runner, which calls tools automatically until Claude
produces a final text response.

Design notes:

- Tools are sync functions decorated with ``@beta_tool`` (from the Anthropic
  SDK).  ML computations are CPU-bound, so sync tools are natural.
- The sync tool runner is used inside ``asyncio.to_thread`` so the FastAPI
  event loop stays free during long-running agent turns.
- Tools themselves write findings to Splunk (via HEC + KV Store) during
  execution.  The final message from Claude is parsed into a
  :class:`~src.splunk.models.ModuleResult` summary.
"""

from __future__ import annotations

import abc
import asyncio
import copy
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

import anthropic

from src.config import Settings
from src.splunk.client import SplunkClient
from src.splunk.hec import ConnectionHECWriter, HECWriter
from src.splunk.models import Action, AlertPayload, Finding, HECReturnPath, ModuleResult


class BaseModule(abc.ABC):
    """Base class for all agent modules.

    Subclasses must set the three class-level attributes and implement
    :meth:`get_tools` and :meth:`build_context`.
    """

    name: str  # e.g. "drift", "data_quality"
    description: str  # Human-readable purpose
    system_prompt: str  # Claude system prompt for this module

    return_path: HECReturnPath | None = None  # Set only on per-alert copies
    _tools: list | None = None  # Cached tools; they close over ``self.hec``

    def __init__(
        self,
        settings: Settings,
        splunk: SplunkClient,
        hec: HECWriter,
    ) -> None:
        self.settings = settings
        self.splunk = splunk
        self.hec = hec
        self.logger = logging.getLogger(f"ninja.{self.name}")

    # ------------------------------------------------------------------
    # Abstract interface — subclasses must implement
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def get_tools(self) -> list:
        """Return ``@beta_tool`` decorated functions available to this module.

        These are passed directly to the Anthropic tool runner.
        """
        ...

    @abc.abstractmethod
    async def build_context(self, payload: AlertPayload) -> str:
        """Transform an incoming alert payload into a user message for Claude.

        Should include: search results, baseline data, metadata, and any
        instructions specific to this alert firing.
        """
        ...

    # ------------------------------------------------------------------
    # Per-alert HEC return path
    # ------------------------------------------------------------------

    def for_payload(self, payload: AlertPayload) -> BaseModule:
        """Return the module to run ``payload`` on.

        Alerts without HEC settings use this shared instance and the global
        writer.  Alerts with them get a shallow copy with its own writer and
        tools, so alerts running at the same time cannot see each other's
        settings.  Clients, model stores and caches stay shared.
        """
        if payload.hec is None:
            return self
        bound = copy.copy(self)
        bound.return_path = payload.hec
        bound.hec = ConnectionHECWriter(payload.hec)
        bound._tools = None
        return bound

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    async def handle(self, payload: AlertPayload) -> ModuleResult:
        """Process an alert payload through the agentic loop.

        Called by :class:`~src.router.HookRouter`.  Steps:

        1. ``build_context()`` to create the user message
        2. ``get_tools()`` to collect module-specific tools
        3. Run the Anthropic tool runner (sync, in a thread)
        4. Parse Claude's final response into a :class:`ModuleResult`
        """
        self.logger.info(
            "handle: module=%s report_id=%s search=%s",
            self.name,
            payload.report_id,
            payload.search_name,
        )
        start = time.monotonic()

        module = self.for_payload(payload)
        context = await module.build_context(payload)
        tools = module.get_tools()

        if not tools:
            self.logger.warning("Module %s returned no tools — running without tool use", self.name)

        # Run the synchronous tool runner in a thread to avoid blocking the
        # event loop.  The runner loops internally: Claude calls tools, the SDK
        # executes them, and it loops until Claude produces a final response.
        final_message = await asyncio.to_thread(
            module._run_tool_loop, context, tools
        )

        elapsed = time.monotonic() - start
        self.logger.info(
            "handle: completed in %.1fs module=%s report_id=%s",
            elapsed,
            self.name,
            payload.report_id,
        )

        return self._parse_result(final_message, payload, elapsed)

    # ------------------------------------------------------------------
    # Tool runner (runs in a thread)
    # ------------------------------------------------------------------

    def _run_tool_loop(self, context: str, tools: list) -> Any:
        """Execute the Anthropic tool runner synchronously.

        This method is called via ``asyncio.to_thread`` so it does not
        block the event loop.
        """
        client = anthropic.Anthropic(api_key=self.settings.anthropic.api_key)

        runner = client.beta.messages.tool_runner(
            model=self.settings.anthropic.model,
            max_tokens=16_000,
            system=self.system_prompt,
            tools=tools,
            messages=[{"role": "user", "content": context}],
        )

        # until_done() consumes the full agentic loop and returns the last
        # ParsedBetaMessage (the one without tool_use blocks).
        return runner.until_done()

    # ------------------------------------------------------------------
    # Result parsing
    # ------------------------------------------------------------------

    def _parse_result(
        self,
        message: Any,
        payload: AlertPayload,
        elapsed_seconds: float,
    ) -> ModuleResult:
        """Parse Claude's final message into a structured :class:`ModuleResult`.

        The module's tools will have already written detailed findings to
        Splunk during execution.  This extracts the summary text from
        Claude's response and wraps it in the standard result envelope.

        The method attempts to parse JSON-structured output first (if the
        module's system prompt asks for it).  Falls back to treating the
        full text as a plain summary.
        """
        # Extract text content from the parsed message
        text_parts: list[str] = []
        for block in message.content:
            if hasattr(block, "text"):
                text_parts.append(block.text)

        full_text = "\n".join(text_parts).strip()

        # Attempt to extract structured JSON from the response.  Modules can
        # instruct Claude to wrap output in ```json ... ``` fences.
        findings, actions, severity, summary = self._try_parse_structured(full_text)

        # If structured parsing didn't produce a summary, use the raw text.
        if not summary:
            summary = full_text[:500] if full_text else "Module completed with no text output."

        return ModuleResult(
            module=self.name,
            report_id=payload.report_id,
            timestamp=datetime.now(timezone.utc),
            severity=severity,
            summary=summary,
            findings=findings,
            actions_taken=actions,
            metrics={
                "elapsed_seconds": round(elapsed_seconds, 2),
                "input_tokens": getattr(message.usage, "input_tokens", 0),
                "output_tokens": getattr(message.usage, "output_tokens", 0),
            },
        )

    @staticmethod
    def _try_parse_structured(
        text: str,
    ) -> tuple[list[Finding], list[Action], str, str]:
        """Attempt to parse a JSON block from the assistant's response.

        Expected schema (optional — modules may or may not use it)::

            {
                "severity": "medium",
                "summary": "...",
                "findings": [...],
                "actions_taken": [...]
            }

        Returns ``(findings, actions, severity, summary)``.  On failure,
        returns empty lists and defaults.
        """
        findings: list[Finding] = []
        actions: list[Action] = []
        severity = "info"
        summary = ""

        # Look for a JSON code block
        json_str = ""
        if "```json" in text:
            start = text.index("```json") + 7
            end = text.index("```", start) if "```" in text[start:] else len(text)
            json_str = text[start : start + (end - start)].strip()
        elif text.startswith("{"):
            # The entire response might be JSON
            json_str = text

        if not json_str:
            return findings, actions, severity, summary

        try:
            data = json.loads(json_str)
        except (json.JSONDecodeError, ValueError):
            return findings, actions, severity, summary

        if not isinstance(data, dict):
            return findings, actions, severity, summary

        severity = data.get("severity", "info")
        summary = data.get("summary", "")

        for f in data.get("findings", []):
            try:
                findings.append(Finding(**f))
            except Exception:  # noqa: BLE001
                pass

        for a in data.get("actions_taken", []):
            try:
                actions.append(Action(**a))
            except Exception:  # noqa: BLE001
                pass

        return findings, actions, severity, summary

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------

    async def health(self) -> dict[str, str]:
        """Return module health status."""
        return {"module": self.name, "status": "ok"}
