"""Tests for src/ui/interview.py — AI interview endpoint models and logic."""

from __future__ import annotations

import pytest
from claude_agent_sdk import ClaudeSDKError, ResultMessage
from fastapi import HTTPException

from src.pipeline import discovery
from src.ui import interview
from src.ui.interview import (
    INTERVIEW_SYSTEM_PROMPT,
    InterviewQuestion,
    InterviewRequest,
    InterviewResponse,
    UnderstandingSection,
    run_interview_call,
)

from tests.pipeline_fakes import FakeSplunk


# ---------------------------------------------------------------------------
# Model validation tests
# ---------------------------------------------------------------------------


def test_interview_request_minimal():
    """InterviewRequest accepts prompt only; optional fields default to None."""
    req = InterviewRequest(prompt="Build a dashboard")
    assert req.prompt == "Build a dashboard"
    assert req.app is None
    assert req.theme is None
    assert req.layout is None


def test_interview_request_full():
    """InterviewRequest accepts all optional context fields."""
    req = InterviewRequest(
        prompt="Show me error rates",
        app="Splunk_Ninja",
        theme="ocean-breeze",
        layout="absolute",
    )
    assert req.app == "Splunk_Ninja"
    assert req.theme == "ocean-breeze"
    assert req.layout == "absolute"


def test_interview_response_valid():
    """InterviewResponse validates understanding sections + questions."""
    d = {
        "understanding": {
            "data_sources": ["index=main", "sourcetype=access_combined"],
            "visualizations": ["line chart of errors over time", "KPI for total count"],
            "layout": ["grid layout with 2 columns"],
            "filters": ["time range picker", "host dropdown"],
        },
        "questions": [
            {
                "text": "Which index contains your error data?",
                "options": ["index=main", "index=errors", "index=web"],
                "allows_free_text": True,
            }
        ],
    }
    response = InterviewResponse.model_validate(d)
    assert len(response.questions) == 1
    assert len(response.questions) <= 4
    assert response.understanding.data_sources == ["index=main", "sourcetype=access_combined"]


def test_interview_response_truncates_questions():
    """InterviewResponse truncates questions list to max 4 if more arrive."""
    questions = [
        {"text": f"Question {i}?", "options": ["a", "b"], "allows_free_text": True}
        for i in range(6)
    ]
    d = {
        "understanding": {
            "data_sources": ["index=main"],
            "visualizations": ["bar chart"],
            "layout": ["grid"],
            "filters": ["time picker"],
        },
        "questions": questions,
    }
    response = InterviewResponse.model_validate(d)
    assert len(response.questions) == 4


def test_interview_question_defaults():
    """InterviewQuestion defaults allows_free_text to True."""
    q = InterviewQuestion(text="What index?", options=["index=main", "index=errors"])
    assert q.allows_free_text is True


def test_system_prompt_question_cap():
    """INTERVIEW_SYSTEM_PROMPT contains the required constraints."""
    assert "NEVER more than 4" in INTERVIEW_SYSTEM_PROMPT


# ---------------------------------------------------------------------------
# run_interview_call async tests
# ---------------------------------------------------------------------------

_VALID_RESPONSE_DICT = {
    "understanding": {
        "data_sources": ["index=main"],
        "visualizations": ["line chart"],
        "layout": ["grid"],
        "filters": ["time picker"],
    },
    "questions": [
        {
            "text": "Which index should we query?",
            "options": ["index=main", "index=logs", "other"],
            "allows_free_text": True,
        }
    ],
}


@pytest.fixture
def sdk_query(monkeypatch):
    """Replace the SDK's ``query`` with one that replies with ``reply["output"]``.

    Returns the dict used to set the reply and to read back the call's arguments.
    """
    reply: dict = {"output": _VALID_RESPONSE_DICT}

    async def _query(*, prompt, options):
        reply.update(prompt=prompt, options=options)
        if isinstance(reply["output"], Exception):
            raise reply["output"]
        yield ResultMessage(
            subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
            session_id="s", structured_output=reply["output"],
        )

    monkeypatch.setattr(interview, "query", _query)
    return reply


async def test_typed_answer_is_returned(sdk_query):
    result = await run_interview_call(InterviewRequest(prompt="test"))
    assert isinstance(result, InterviewResponse)
    assert result.understanding.data_sources == ["index=main"]
    assert len(result.questions) == 1


async def test_user_text_cannot_trigger_files_commands_or_tools(sdk_query):
    await run_interview_call(InterviewRequest(prompt="@/etc/hosts /help"))
    options = sdk_query["options"]
    assert options.verbatim_prompts and options.tools == [] and options.setting_sources == []


async def test_no_usable_answer_is_a_502(sdk_query):
    sdk_query["output"] = None
    with pytest.raises(HTTPException) as exc_info:
        await run_interview_call(InterviewRequest(prompt="test"))
    assert exc_info.value.status_code == 502


async def test_claude_failure_is_a_503(sdk_query):
    sdk_query["output"] = ClaudeSDKError("overloaded")
    with pytest.raises(HTTPException) as exc_info:
        await run_interview_call(InterviewRequest(prompt="test"))
    assert exc_info.value.status_code == 503


async def test_prompt_holds_the_form_choices_and_the_real_data(sdk_query, monkeypatch):
    monkeypatch.setattr(discovery, "_inventory", None)
    await run_interview_call(
        InterviewRequest(prompt="Show error rates", app="MyApp", theme="neon-pulse", layout="grid"),
        FakeSplunk(),
    )
    for expected in ("Show error rates", "MyApp", "neon-pulse", "grid", "index=web sourcetype=access"):
        assert expected in sdk_query["prompt"]


async def test_interview_works_without_splunk(sdk_query, monkeypatch):
    monkeypatch.setattr(discovery, "_inventory", None)
    splunk = FakeSplunk()
    splunk.errors["tstats"] = "down"
    assert await run_interview_call(InterviewRequest(prompt="test"), splunk)
