"""The questions asked before a build, to fill the gaps in a dashboard request.

One short Claude call with no tools. It gets the real list of indexes and
sourcetypes, and its answer is typed by the SDK's structured output.
"""

from __future__ import annotations

import logging

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKError, ResultMessage, query
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError, model_validator

from src.pipeline.discovery import inventory, inventory_text
from src.pipeline.models import INTERVIEW, sdk_env
from src.splunk.client import SearchError, SplunkClient

logger = logging.getLogger("ninja.ui.interview")

INTERVIEW_SYSTEM_PROMPT = """You are Ninja, a Splunk dashboard planning assistant. The user describes a dashboard they want to build. You:

1. Say what you understood, in short phrases.
2. Ask targeted questions that fill the gaps.

Rules:
- Ask between 1 and 4 questions. NEVER more than 4.
- Give each question 2 to 4 suggested answers. Put the one you would pick first.
- Ask only about gaps in THIS request: which data, how a metric is defined, layout, filters.
- Never ask about something the request already states.
- Suggest an index or sourcetype only when it is in the list of available data.
- Plain, short sentences."""


class InterviewQuestion(BaseModel):
    """A clarifying question with suggested answers."""

    text: str
    options: list[str]
    allows_free_text: bool = True


class UnderstandingSection(BaseModel):
    """What the assistant understood from the request."""

    data_sources: list[str]
    visualizations: list[str]
    layout: list[str]
    filters: list[str]


class InterviewRequest(BaseModel):
    """Body for POST /ui/interview."""

    prompt: str
    app: str | None = None
    theme: str | None = None
    layout: str | None = None


class InterviewResponse(BaseModel):
    understanding: UnderstandingSection
    questions: list[InterviewQuestion]

    @model_validator(mode="after")
    def _truncate_questions(self) -> InterviewResponse:
        self.questions = self.questions[:4]
        return self


async def _user_message(body: InterviewRequest, splunk: SplunkClient | None) -> str:
    lines = [body.prompt]
    if body.app is not None:
        lines.append(f"Target Splunk app: {body.app}")
    if body.theme is not None:
        lines.append(f"Selected theme: {body.theme}")
    if body.layout is not None:
        lines.append(f"Preferred layout: {body.layout}")
    if splunk is not None:
        try:
            lines.append("\nAvailable data (last 7 days):\n" + inventory_text(await inventory(splunk)))
        except SearchError as exc:
            logger.warning("Interview runs without the list of data: %s", exc)
    return "\n".join(lines)


async def run_interview_call(body: InterviewRequest, splunk: SplunkClient | None = None) -> InterviewResponse:
    options = ClaudeAgentOptions(
        system_prompt=INTERVIEW_SYSTEM_PROMPT,
        model=INTERVIEW.model,
        effort=INTERVIEW.effort,
        fallback_model=INTERVIEW.fallback_model,
        max_turns=INTERVIEW.max_turns,
        max_budget_usd=INTERVIEW.max_budget_usd,
        tools=[],
        setting_sources=[],
        skills=[],
        strict_mcp_config=True,
        verbatim_prompts=True,
        output_format={"type": "json_schema", "schema": InterviewResponse.model_json_schema()},
        env=sdk_env(),
        stderr=lambda line: logger.debug("claude: %s", line),
    )
    result: ResultMessage | None = None
    try:
        async for message in query(prompt=await _user_message(body, splunk), options=options):
            if isinstance(message, ResultMessage):
                result = message
    except ClaudeSDKError as exc:
        logger.error("Interview failed: %s", exc)
        raise HTTPException(
            503, "The interview is not available right now. Try again in a moment, or skip it."
        ) from exc
    try:
        return InterviewResponse.model_validate(result.structured_output if result else None)
    except ValidationError as exc:
        logger.error("Interview gave an unusable answer: %s", result.result if result else None)
        raise HTTPException(502, "The interview gave no usable questions. Try again, or skip it.") from exc
