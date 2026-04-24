"""
AI Interview module — lightweight prompt refinement agent for Ninja UI.

Provides:
  InterviewRequest    — request model for POST /ui/interview
  InterviewResponse   — structured response with understanding + questions
  InterviewQuestion   — a single clarifying question with suggested options
  UnderstandingSection — structured understanding of the user's dashboard prompt
  run_interview_call  — async function that calls the Claude Agent SDK and returns InterviewResponse
  INTERVIEW_SYSTEM_PROMPT — system prompt enforcing JSON output and 4-question cap (INT-03)

The interview runs through ``claude_agent_sdk.query`` so it uses the same
Claude Code subscription auth as the build pipeline — no API key required.

Usage::

    from src.ui.interview import run_interview_call, InterviewRequest
    response = await run_interview_call(InterviewRequest(prompt="Build a dashboard"))
"""

from __future__ import annotations

import json
import logging
import re

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    TextBlock,
    query,
)
from fastapi import HTTPException
from pydantic import BaseModel, model_validator

logger = logging.getLogger("ninja.ui.interview")


# ── System prompt ────────────────────────────────────────────────────────────

INTERVIEW_SYSTEM_PROMPT = """You are Ninja, a Splunk dashboard planning assistant. The user will describe a dashboard they want to build. Your job is to:

1. Parse what you understand about their request into structured sections
2. Ask targeted clarifying questions to fill in gaps

RULES:
- You MUST return valid JSON matching the schema below — no prose, no markdown fences
- You MUST ask between 1 and 4 questions. NEVER more than 4.
- Each question MUST have 2-4 suggested option answers
- Focus questions on: missing data sources/indexes, unclear metric definitions, ambiguous layout preferences, and unstated filtering needs
- Do NOT ask generic questions. Every question must be specific to gaps in THIS prompt.

RESPONSE SCHEMA:
{
  "understanding": {
    "data_sources": ["<what data/indexes/sourcetypes you infer>"],
    "visualizations": ["<chart types and metrics you plan to show>"],
    "layout": ["<layout decisions you infer: grid/absolute, tab structure, sections>"],
    "filters": ["<time ranges, dropdowns, inputs you infer>"]
  },
  "questions": [
    {
      "text": "<specific question>",
      "options": ["<option 1>", "<option 2>"],
      "allows_free_text": true
    }
  ]
}"""


# ── Pydantic models ──────────────────────────────────────────────────────────

class InterviewQuestion(BaseModel):
    """A single clarifying question with suggested answer options (INT-01)."""

    text: str
    options: list[str]
    allows_free_text: bool = True


class UnderstandingSection(BaseModel):
    """Structured understanding of what the user wants to build (INT-01)."""

    data_sources: list[str]
    visualizations: list[str]
    layout: list[str]
    filters: list[str]


class InterviewRequest(BaseModel):
    """Body for POST /ui/interview — prompt refinement request (INT-01)."""

    prompt: str
    app: str | None = None
    theme: str | None = None
    layout: str | None = None


class InterviewResponse(BaseModel):
    """Structured response from the interview agent (INT-01).

    The model_validator enforces a hard cap of 4 questions in case Claude
    returns more than allowed by the system prompt.
    """

    understanding: UnderstandingSection
    questions: list[InterviewQuestion]

    @model_validator(mode="after")
    def _truncate_questions(self) -> InterviewResponse:
        """Truncate questions to at most 4 items."""
        if len(self.questions) > 4:
            self.questions = self.questions[:4]
        return self


# ── Interview call ────────────────────────────────────────────────────────────

INTERVIEW_MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"


def _parse_response_json(raw_text: str) -> InterviewResponse:
    """Extract and validate the InterviewResponse JSON from Claude's raw text.

    Tries three strategies in order:
      1. Parse the full text as JSON
      2. Extract from markdown code fences
      3. Locate the outermost { ... } block
    """
    try:
        return InterviewResponse.model_validate(json.loads(raw_text))
    except Exception:
        pass

    fence_match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", raw_text)
    if fence_match:
        try:
            return InterviewResponse.model_validate(json.loads(fence_match.group(1)))
        except Exception:
            pass

    brace_start = raw_text.find("{")
    brace_end = raw_text.rfind("}")
    if brace_start != -1 and brace_end > brace_start:
        try:
            return InterviewResponse.model_validate(
                json.loads(raw_text[brace_start : brace_end + 1])
            )
        except Exception:
            pass

    raise HTTPException(
        status_code=502,
        detail=f"Interview agent returned invalid response: {raw_text[:300]}",
    )


async def run_interview_call(body: InterviewRequest) -> InterviewResponse:
    """Run the interview via ``claude_agent_sdk.query`` and return a validated response.

    The SDK uses Claude Code subscription auth (no ANTHROPIC_API_KEY required).
    We disable all tools so this is a pure text completion — the model returns
    JSON that we parse through :class:`InterviewResponse`.
    """
    lines = [body.prompt]
    if body.app is not None:
        lines.append(f"Target Splunk app: {body.app}")
    if body.theme is not None:
        lines.append(f"Selected theme: {body.theme}")
    if body.layout is not None:
        lines.append(f"Preferred layout: {body.layout}")

    user_message = "\n".join(lines)

    stderr_lines: list[str] = []

    def _capture_stderr(line: str) -> None:
        stderr_lines.append(line)
        logger.warning("interview subprocess stderr: %s", line)

    options = ClaudeAgentOptions(
        system_prompt=INTERVIEW_SYSTEM_PROMPT,
        model=INTERVIEW_MODEL,
        allowed_tools=[],
        max_turns=1,
        permission_mode="bypassPermissions",
        # Suppress any ANTHROPIC_API_KEY inherited from the gateway process
        # environment.  The gateway may be started with a pay-per-token API key
        # set (e.g. from AWS SSM) that is depleted.  The claude CLI subprocess
        # must fall through to OAuth / Claude Code subscription auth instead.
        # subprocess_cli.py merges options.env on top of the inherited env, so
        # setting this key to "" here wins over the parent process value.
        env={"ANTHROPIC_API_KEY": ""},
        stderr=_capture_stderr,
    )

    collected: list[str] = []
    try:
        async for message in query(prompt=user_message, options=options):
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        collected.append(block.text)
    except Exception as exc:
        # The bundled CLI subprocess exits 1 when the Anthropic API returns a
        # rate-limit or transient error.  The SDK wraps this as a generic
        # Exception("Command failed with exit code 1 ...").  Propagating it
        # unhandled crashes the ASGI middleware stack and the browser receives a
        # raw "NetworkError" with no useful message.  Return 503 so the UI can
        # display a friendly retry prompt instead.
        err_str = str(exc)
        stderr_detail = "; ".join(stderr_lines) if stderr_lines else "none"
        logger.error(
            "interview subprocess failed — error=%r stderr=%s", err_str, stderr_detail
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "The AI interview agent is temporarily unavailable "
                "(rate limit or transient error). Please try again in a moment."
            ),
        ) from exc

    raw_text = "".join(collected).strip()
    if not raw_text:
        raise HTTPException(
            status_code=502,
            detail="Interview agent returned no text content",
        )

    return _parse_response_json(raw_text)
