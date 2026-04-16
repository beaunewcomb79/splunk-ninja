"""
AI Interview module — lightweight prompt refinement agent for Ninja UI.

Provides:
  InterviewRequest    — request model for POST /ui/interview
  InterviewResponse   — structured response with understanding + questions
  InterviewQuestion   — a single clarifying question with suggested options
  UnderstandingSection — structured understanding of the user's dashboard prompt
  run_interview_call  — async function that calls AsyncAnthropic and returns InterviewResponse
  INTERVIEW_SYSTEM_PROMPT — system prompt enforcing JSON output and 4-question cap (INT-03)

Usage::

    from src.ui.interview import run_interview_call, InterviewRequest
    response = await run_interview_call(client, InterviewRequest(prompt="Build a dashboard"))
"""

from __future__ import annotations

import json
import logging

from anthropic import AsyncAnthropic
from fastapi import HTTPException
from pydantic import BaseModel, model_validator

logger = logging.getLogger("ninja.ui.interview")


# ── System prompt ────────────────────────────────────────────────────────────

INTERVIEW_SYSTEM_PROMPT = """You are Ninja, a Splunk dashboard planning assistant. The user will describe a dashboard they want to build. Your job is to:

1. Parse what you understand about their request into structured sections
2. Ask targeted clarifying questions to fill in gaps

RULES:
- You MUST return valid JSON matching the schema below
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

async def run_interview_call(
    client: AsyncAnthropic,
    body: InterviewRequest,
) -> InterviewResponse:
    """Call AsyncAnthropic with claude-haiku-4-5 and return a validated InterviewResponse.

    Builds a user message from body.prompt with optional context lines for
    app, theme, and layout. Calls the Anthropic messages API directly (INT-02)
    and validates the JSON response through the InterviewResponse Pydantic model.

    Args:
        client: An initialized AsyncAnthropic client (from app.state.anthropic_client).
        body: The interview request with prompt and optional context.

    Returns:
        Validated InterviewResponse with understanding sections and 1-4 questions.

    Raises:
        HTTPException(502): If Claude returns malformed JSON or a response that
            does not match the InterviewResponse schema.
    """
    # Build user message — include context lines only for non-None values
    lines = [body.prompt]
    if body.app is not None:
        lines.append(f"Target Splunk app: {body.app}")
    if body.theme is not None:
        lines.append(f"Selected theme: {body.theme}")
    if body.layout is not None:
        lines.append(f"Preferred layout: {body.layout}")

    user_message = "\n".join(lines)

    message = await client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=2048,
        system=INTERVIEW_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    raw_text = message.content[0].text

    # Extract JSON from response — Claude may wrap it in markdown fences or narrative
    try:
        data = json.loads(raw_text)
        return InterviewResponse.model_validate(data)
    except (json.JSONDecodeError, Exception):
        pass

    # Try extracting JSON from markdown code fences
    import re
    json_match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", raw_text)
    if json_match:
        try:
            data = json.loads(json_match.group(1))
            return InterviewResponse.model_validate(data)
        except Exception:
            pass

    # Try finding the first { ... } block
    brace_start = raw_text.find("{")
    brace_end = raw_text.rfind("}")
    if brace_start != -1 and brace_end > brace_start:
        try:
            data = json.loads(raw_text[brace_start : brace_end + 1])
            return InterviewResponse.model_validate(data)
        except Exception:
            pass

    raise HTTPException(
        status_code=502,
        detail=f"Interview agent returned invalid response: {raw_text[:300]}",
    )
