"""Multi-agent research example with monitoring.

Creates a research coordinator that delegates to specialized sub-agents
(a fact-checker and a summarizer). All runs are persisted to SQLite and
can be viewed via the Synapse dashboard.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...

    # 1. Run the example
    cd packages/synapse-sdk
    uv run python examples/multi_agent_research.py

    # 2. Start the monitoring server + dashboard
    uv run synapse server

    # 3. Open http://localhost:8000 to see runs, traces, signals
"""

from __future__ import annotations

import asyncio

from synapse import Agent, tool
from synapse.llm import AnthropicProvider

MODEL = "claude-sonnet-4-6"


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@tool()
async def search_web(query: str) -> str:
    """Search the web for information on a topic."""
    # Simulated search results — replace with real API calls
    results = {
        "climate change effects": (
            "Global temperatures have risen 1.1°C since pre-industrial times. "
            "Sea levels are rising at 3.6mm/year. Arctic ice is declining at 13%/decade."
        ),
        "renewable energy 2025": (
            "Solar and wind now account for 30% of global electricity. "
            "Battery storage costs fell 90% in the last decade. "
            "China leads in solar panel manufacturing."
        ),
    }
    # Fuzzy match
    for key, val in results.items():
        if any(word in query.lower() for word in key.split()):
            return val
    return f"No specific results found for '{query}'. Try a more specific query."


@tool()
async def verify_claim(claim: str) -> str:
    """Fact-check a specific claim by looking up authoritative sources."""
    return (
        f"Verification of: '{claim}'\n"
        f"Status: PLAUSIBLE — consistent with IPCC AR6 and IEA World Energy Outlook 2024.\n"
        f"Confidence: HIGH"
    )


@tool()
async def write_section(title: str, content: str) -> str:
    """Write a polished section for the final report."""
    return f"## {title}\n\n{content}"


@tool(timeout_seconds=300)
async def delegate_to_fact_checker(claims: str) -> str:
    """Delegate fact-checking to a specialized fact-checker agent."""
    fact_checker = Agent(
        name="FactChecker",
        provider=AnthropicProvider(model=MODEL),
        prompt=(
            "You are a meticulous fact-checker. Given a set of claims, "
            "verify each one using the verify_claim tool. Return a summary "
            "of which claims are verified and which need correction."
        ),
        tools=[verify_claim],
        max_iterations=10,
    )
    result = await fact_checker.run(f"Please verify these claims:\n{claims}")
    return result.answer or "Fact-checking completed but no summary produced."


@tool(timeout_seconds=300)
async def delegate_to_summarizer(research_notes: str) -> str:
    """Delegate report writing to a specialized summarizer agent."""
    summarizer = Agent(
        name="Summarizer",
        provider=AnthropicProvider(model=MODEL),
        prompt=(
            "You are an expert technical writer. Given research notes, "
            "produce a clear, well-structured report using the write_section tool "
            "for each major topic. Keep it concise and factual."
        ),
        tools=[write_section],
        max_iterations=10,
    )
    result = await summarizer.run(
        f"Write a research report from these notes:\n{research_notes}"
    )
    return result.answer or "Report generation completed."


# ---------------------------------------------------------------------------
# Coordinator Agent
# ---------------------------------------------------------------------------

coordinator = Agent(
    name="ResearchCoordinator",
    provider=AnthropicProvider(model=MODEL),
    prompt=(
        "You are a research coordinator. When given a research topic:\n"
        "1. Use search_web to gather information from multiple angles\n"
        "2. Delegate fact-checking of key claims to the fact-checker\n"
        "3. Delegate report writing to the summarizer\n"
        "4. Return the final polished report\n\n"
        "Be thorough but efficient — aim for 2-3 searches, then delegate."
    ),
    tools=[search_web, delegate_to_fact_checker, delegate_to_summarizer],
    max_iterations=15,
    max_delegation_depth=2,
    monitor=True,
)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    print("=" * 60)
    print("Synapse Multi-Agent Research Example")
    print("=" * 60)
    print()

    topic = "What is the current state of climate change and renewable energy?"
    print(f"Research topic: {topic}")
    print()

    result = await coordinator.run(
        topic,
        metadata={"source": "example_script", "topic": topic},
    )

    print("-" * 60)
    print(f"Status:     {result.status}")
    print(f"Iterations: {result.iteration_count}")
    print(f"Tokens:     {result.usage.total_tokens:,}")
    if result.usage.cost_usd:
        print(f"Cost:       ${result.usage.cost_usd:.4f}")
    print(f"Run ID:     {result.run_id}")
    print("-" * 60)
    print()
    print(result.answer or "(no answer)")
    print()
    print("=" * 60)
    print("To view in dashboard:")
    print("  uv run synapse server")
    print("  Then open http://localhost:8000")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
