"""Simplest possible Synapse agent — a calculator.

No database, no monitoring — just agent + tools + LLM.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...
    cd packages/synapse-sdk
    uv run python examples/simple_agent.py
"""

from __future__ import annotations

import asyncio

from synapse import Agent, tool
from synapse.llm import AnthropicProvider


@tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


@tool()
def multiply(a: int, b: int) -> int:
    """Multiply two numbers."""
    return a * b


async def main() -> None:
    agent = Agent(
        provider=AnthropicProvider(model="claude-sonnet-4-6"),
        prompt="You are a calculator. Use the provided tools to compute results.",
        tools=[add, multiply],
    )

    result = await agent.run("What is (12 + 8) * 3?")
    print(f"Answer: {result.answer}")
    print(f"Steps:  {result.iteration_count} iterations, {result.usage.total_tokens} tokens")


if __name__ == "__main__":
    asyncio.run(main())
