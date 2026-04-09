"""Tests for Agent monitor flag."""
import pytest

from synapse.types import LLMResponse


def test_agent_accepts_monitor_flag():
    from synapse import Agent
    from synapse.llm.mock import MockLLM
    from synapse.core.config import MonitorConfig

    provider = MockLLM(responses=[LLMResponse(text="hello")])
    agent = Agent(
        provider=provider,
        prompt="test",
        monitor=False,
    )
    assert agent._monitor_enabled is False


def test_agent_accepts_monitor_config():
    from synapse import Agent
    from synapse.llm.mock import MockLLM
    from synapse.core.config import MonitorConfig

    provider = MockLLM(responses=[LLMResponse(text="hello")])
    config = MonitorConfig(classifier_model="gpt-4o-mini")

    agent = Agent(
        provider=provider,
        prompt="test",
        monitor=True,
        monitor_config=config,
    )
    assert agent._monitor_enabled is True
    assert agent._monitor_config.classifier_model == "gpt-4o-mini"


def test_agent_monitor_default_is_false():
    from synapse import Agent
    from synapse.llm.mock import MockLLM

    provider = MockLLM(responses=[LLMResponse(text="hello")])
    agent = Agent(provider=provider, prompt="test")
    assert agent._monitor_enabled is False
