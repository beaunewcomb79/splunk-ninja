"""Tests for src/ui/interview.py — AI interview endpoint models and logic."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from src.ui.interview import (
    INTERVIEW_SYSTEM_PROMPT,
    InterviewQuestion,
    InterviewRequest,
    InterviewResponse,
    UnderstandingSection,
    run_interview_call,
)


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
    assert "JSON" in INTERVIEW_SYSTEM_PROMPT
    assert "understanding" in INTERVIEW_SYSTEM_PROMPT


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


@pytest.mark.asyncio
async def test_run_interview_call_success():
    """Mocked AsyncAnthropic returns valid JSON; run_interview_call returns InterviewResponse."""
    mock_client = AsyncMock()
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=json.dumps(_VALID_RESPONSE_DICT))]
    mock_client.messages.create = AsyncMock(return_value=mock_message)

    result = await run_interview_call(mock_client, InterviewRequest(prompt="test"))

    assert isinstance(result, InterviewResponse)
    assert result.understanding.data_sources == ["index=main"]
    assert len(result.questions) == 1

    # Verify the correct model was used
    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs.get("model") == "claude-3-5-haiku-20241022"


@pytest.mark.asyncio
async def test_run_interview_call_malformed_json():
    """Mocked AsyncAnthropic returns garbage; run_interview_call raises HTTPException 502."""
    mock_client = AsyncMock()
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text="not json at all")]
    mock_client.messages.create = AsyncMock(return_value=mock_message)

    with pytest.raises(HTTPException) as exc_info:
        await run_interview_call(mock_client, InterviewRequest(prompt="test"))

    assert exc_info.value.status_code == 502


@pytest.mark.asyncio
async def test_run_interview_call_includes_context():
    """User message includes app, theme, and layout context when provided."""
    mock_client = AsyncMock()
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=json.dumps(_VALID_RESPONSE_DICT))]
    mock_client.messages.create = AsyncMock(return_value=mock_message)

    await run_interview_call(
        mock_client,
        InterviewRequest(
            prompt="Show error rates",
            app="MyApp",
            theme="neon-pulse",
            layout="grid",
        ),
    )

    call_kwargs = mock_client.messages.create.call_args.kwargs
    messages = call_kwargs.get("messages", [])
    assert len(messages) == 1
    user_content = messages[0]["content"]
    assert "MyApp" in user_content
    assert "neon-pulse" in user_content
    assert "grid" in user_content
