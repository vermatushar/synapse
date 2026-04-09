"""Tests for built-in signal classifiers."""
import json

import pytest
from unittest.mock import AsyncMock, MagicMock

from synapse.monitor.signals.engine import RunData


def make_run_data(
    status="success",
    user_input="hello",
    output="hi there",
    traces=None,
    tool_calls=None,
):
    return RunData(
        run_id="run_1",
        agent_name="test_agent",
        status=status,
        user_input=user_input,
        output=output,
        traces=traces
        or [
            {"role": "user", "content": user_input, "order_index": 0},
            {"role": "assistant", "content": output, "order_index": 1},
        ],
        tool_calls=tool_calls or [],
        metadata={},
    )


def make_mock_provider(response_text: str):
    provider = AsyncMock()
    mock_response = MagicMock()
    mock_response.text = response_text
    mock_response.tool_calls = []
    provider.complete = AsyncMock(return_value=mock_response)
    return provider


@pytest.mark.asyncio
async def test_task_failure_classifier_detects_error_status():
    from synapse.monitor.signals.classifiers.task_failure import TaskFailureClassifier

    classifier = TaskFailureClassifier()
    assert classifier.name == "task_failure"
    assert classifier.sentiment == "NEGATIVE"
    assert classifier.built_in is True

    provider = make_mock_provider(
        json.dumps(
            {
                "matched": True,
                "confidence": 0.95,
                "explanation": "Run ended with error status",
            }
        )
    )
    run_data = make_run_data(status="error")
    result = await classifier.classify(run_data, provider)
    assert result.matched is True
    assert result.signal_name == "task_failure"


@pytest.mark.asyncio
async def test_laziness_classifier():
    from synapse.monitor.signals.classifiers.laziness import LazinessClassifier

    classifier = LazinessClassifier()
    assert classifier.name == "laziness"

    provider = make_mock_provider(
        json.dumps(
            {
                "matched": True,
                "confidence": 0.88,
                "explanation": "Agent returned empty response",
            }
        )
    )
    run_data = make_run_data(output="")
    result = await classifier.classify(run_data, provider)
    assert result.signal_name == "laziness"


@pytest.mark.asyncio
async def test_wins_classifier():
    from synapse.monitor.signals.classifiers.wins import WinsClassifier

    classifier = WinsClassifier()
    assert classifier.name == "wins"
    assert classifier.sentiment == "POSITIVE"

    provider = make_mock_provider(
        json.dumps(
            {
                "matched": True,
                "confidence": 0.90,
                "explanation": "Task completed successfully",
            }
        )
    )
    run_data = make_run_data(status="success", output="Here is your answer")
    result = await classifier.classify(run_data, provider)
    assert result.matched is True


@pytest.mark.asyncio
async def test_all_classifiers_registered():
    from synapse.monitor.signals.classifiers import get_all_classifiers

    classifiers = get_all_classifiers()
    names = {c.name for c in classifiers}
    assert names == {
        "task_failure",
        "user_frustration",
        "forgetting",
        "laziness",
        "nsfw",
        "jailbreaking",
        "hallucination",
        "wins",
    }


@pytest.mark.asyncio
async def test_classifier_handles_malformed_llm_response():
    from synapse.monitor.signals.classifiers.task_failure import TaskFailureClassifier

    classifier = TaskFailureClassifier()
    provider = make_mock_provider("this is not json")
    run_data = make_run_data(status="error")
    result = await classifier.classify(run_data, provider)
    assert result.signal_name == "task_failure"
    assert result.matched is False
