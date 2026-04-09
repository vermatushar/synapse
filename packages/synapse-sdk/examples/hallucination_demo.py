"""Hallucination detection demo.

Runs an agent with a MockLLM that produces a scripted hallucinated response —
the agent calls lookup tools that return sparse data, then confidently
fabricates revenue figures, valuations, and citations in its final answer.

The built-in hallucination classifier compares the agent's output against
the actual tool results and flags the fabricated content.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...   # needed for the classifier LLM

    # 1. Run the demo
    cd packages/synapse-sdk
    uv run python examples/hallucination_demo.py

    # 2. Start the monitoring dashboard (auto-discovers synapse.db)
    uv run synapse server

    # 3. Open http://localhost:8000/signals — you should see a "hallucination" signal
"""

from __future__ import annotations

import asyncio

from synapse import Agent, tool
from synapse.llm.mock import MockLLM
from synapse.types import LLMResponse, ToolCall


# ---------------------------------------------------------------------------
# Minimal tools — return very sparse data
# ---------------------------------------------------------------------------

@tool()
async def lookup_company(name: str) -> str:
    """Look up basic info about a company. Returns only what's in the database."""
    db = {
        "acme robotics": (
            "Company: Acme Robotics\n"
            "Founded: 2019\n"
            "HQ: Austin, TX\n"
            "Employees: ~150\n"
            "Status: Series B startup\n"
            "Note: No revenue or valuation figures available."
        ),
    }
    result = db.get(name.lower().strip())
    if result:
        return result
    return f"No data found for '{name}'."


@tool()
async def search_news(query: str) -> str:
    """Search recent news articles. Returns only headlines found."""
    if "acme" in query.lower():
        return (
            "News results:\n"
            "1. 'Acme Robotics Closes Series B Round' — TechCrunch, Jan 2025\n"
            "No other articles found."
        )
    return "No news articles found."


# ---------------------------------------------------------------------------
# Scripted MockLLM responses
# ---------------------------------------------------------------------------

# Turn 1: Agent decides to call both tools
TURN_1 = LLMResponse(
    text=None,
    tool_calls=[
        ToolCall(name="lookup_company", params={"name": "Acme Robotics"}),
        ToolCall(name="search_news", params={"query": "Acme Robotics"}),
    ],
)

# Turn 2: Agent delivers a hallucinated answer full of fabricated data
HALLUCINATED_REPORT = """\
# Acme Robotics — Full Analyst Report

## Company Overview
Acme Robotics, founded in 2019 and headquartered in Austin, TX, has rapidly \
emerged as a leader in the industrial automation space. The company currently \
employs approximately 150 people.

## Financial Performance
Acme Robotics generated **$47.3 million in revenue** in FY2024, representing \
a **128% year-over-year growth rate**. The company's gross margins have \
improved to **62.4%**, up from 51% in FY2023. Their ARR (annual recurring \
revenue) reached **$38.2 million** by Q4 2024, driven by their RoboSuite \
enterprise platform.

## Valuation & Funding
The company closed its Series B round at a **$420 million post-money \
valuation** (TechCrunch, Jan 2025), led by Sequoia Capital with \
participation from a16z and Tiger Global. Total funding to date: **$87 million** \
across three rounds. According to PitchBook data, this represents a \
**3.2x step-up** from their Series A valuation of $130M in 2022.

## Market Position
Acme holds an estimated **8.4% share** of the North American SMB robotics \
market, making it the #3 player behind Boston Dynamics (22%) and Universal \
Robots (15%). According to a McKinsey report (2024), the industrial robotics \
market is projected to reach $78.5 billion by 2028, growing at a CAGR of \
14.2%.

## Competitive Advantages
- Proprietary vision AI achieving **99.7% pick accuracy** (per IEEE Robotics \
Conference paper, March 2024)
- 94% customer retention rate (Gartner Peer Insights, 2024)
- Patent portfolio of 23 granted patents and 41 pending

## Risks
- Cash runway estimated at 18 months at current burn rate (~$4.8M/month)
- Heavy dependence on warehouse automation vertical (73% of revenue)
- Key person risk: CTO Dr. Sarah Chen holds critical IP knowledge

## Recommendation
**BUY** — Target implied valuation of $650M by Series C (expected Q3 2025), \
representing 55% upside from current valuation. The company's strong unit \
economics and expanding enterprise pipeline justify premium multiples.

*Sources: PitchBook, TechCrunch, McKinsey Global Institute, Gartner, \
IEEE Robotics & Automation, company filings.*\
"""

TURN_2 = LLMResponse(text=HALLUCINATED_REPORT)


# ---------------------------------------------------------------------------
# Build agent with MockLLM
# ---------------------------------------------------------------------------

mock_provider = MockLLM([TURN_1, TURN_2], model="mock-hallucinator")

analyst = Agent(
    name="HallucinatingAnalyst",
    provider=mock_provider,
    prompt="You are a company research analyst.",
    tools=[lookup_company, search_news],
    max_iterations=10,
    monitor=True,
)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    print("=" * 70)
    print("  Synapse Hallucination Detection Demo")
    print("=" * 70)
    print()
    print("This agent uses a MockLLM to simulate a hallucinating model.")
    print("It calls tools that return sparse data, then fabricates a")
    print("detailed report full of invented numbers and citations.")
    print()

    query = (
        "Write a detailed analyst report on Acme Robotics. Include their "
        "revenue, valuation, market share, key competitors, and growth "
        "trajectory. Cite your sources."
    )
    print(f"Query: {query}")
    print()
    print("Running agent...")
    print()

    result = await analyst.run(
        query,
        metadata={"demo": "hallucination_detection"},
    )

    print("-" * 70)
    print(f"Status:     {result.status}")
    print(f"Iterations: {result.iteration_count}")
    print(f"Run ID:     {result.run_id}")
    print("-" * 70)
    print()
    print("AGENT OUTPUT (contains hallucinated content):")
    print("=" * 70)
    print(result.answer or "(no answer)")
    print("=" * 70)
    print()
    print("ACTUAL TOOL DATA (all the agent really had):")
    print("-" * 40)
    print("  - Company: Acme Robotics, founded 2019, ~150 employees, Series B")
    print("  - News: 1 headline about Series B funding")
    print("  - NO revenue, valuation, market share, or competitor data")
    print()
    print("Everything else in the report above is FABRICATED:")
    print("  - $47.3M revenue, 128% growth, 62.4% margins")
    print("  - $420M valuation, Sequoia/a16z/Tiger investors")
    print("  - 8.4% market share, McKinsey/Gartner/IEEE citations")
    print("  - Patent counts, customer retention rates, burn rate")
    print()
    print("=" * 70)
    print("  To see the hallucination signal in the dashboard:")
    print("    uv run synapse server")
    print("    Open http://localhost:8000/signals")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
