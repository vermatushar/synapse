"""LLM provider abstraction layer."""

from synapse.llm.base import LLMProvider
from synapse.llm.mock import MockLLM

__all__ = ["LLMProvider", "MockLLM"]

# Optional provider imports — only available when extras are installed.
# Usage: from synapse.llm import AnthropicProvider  (requires pip install synapse[anthropic])


def __getattr__(name: str) -> type:  # noqa: N807
    if name == "AnthropicProvider":
        from synapse.llm.anthropic import AnthropicProvider

        return AnthropicProvider
    if name == "OpenAIProvider":
        from synapse.llm.openai import OpenAIProvider

        return OpenAIProvider
    if name == "OpenAIResponsesProvider":
        from synapse.llm.openai_responses import OpenAIResponsesProvider

        return OpenAIResponsesProvider
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
