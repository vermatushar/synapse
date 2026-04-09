"""Multi-agent market research team with monitoring.

Spawns a Coordinator that delegates to three specialist agents:
  - MarketAnalyst   — researches market size, trends, competitors
  - ConsumerInsight — analyzes customer segments and behavior
  - ReportWriter    — synthesizes findings into a structured report

All runs are persisted to SQLite and viewable via the Synapse dashboard.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...

    # 1. Run the research
    cd packages/synapse-sdk
    uv run python examples/market_research.py

    # 2. Start the monitoring dashboard
    uv run synapse server

    # 3. Open http://localhost:8000
"""

from __future__ import annotations

import asyncio

from synapse import Agent, tool
from synapse.llm import AnthropicProvider

MODEL = "claude-sonnet-4-6"


# ---------------------------------------------------------------------------
# Simulated data sources (replace with real APIs)
# ---------------------------------------------------------------------------

MARKET_DATA = {
    "ev": {
        "market_size": "$388B in 2025, projected $1.3T by 2032 (CAGR 18.7%)",
        "top_players": "Tesla (18%), BYD (16%), VW Group (8%), Hyundai-Kia (7%), Stellantis (6%)",
        "growth_drivers": "Government subsidies, battery cost decline (90% since 2010), charging infra expansion, fleet electrification mandates",
        "risks": "Subsidy phase-outs, lithium supply constraints, grid capacity, slower adoption in emerging markets",
    },
    "ai": {
        "market_size": "$214B in 2025, projected $1.8T by 2030 (CAGR 36.6%)",
        "top_players": "Microsoft/OpenAI, Google DeepMind, Meta AI, Anthropic, Amazon/AWS",
        "growth_drivers": "Enterprise automation, code generation, healthcare AI, autonomous systems, AI agents",
        "risks": "Regulation uncertainty, compute costs, talent shortage, hallucination/trust gaps, energy consumption",
    },
    "fintech": {
        "market_size": "$312B in 2025, projected $556B by 2030 (CAGR 12.3%)",
        "top_players": "Stripe, Square/Block, Adyen, Plaid, Revolut, Nubank",
        "growth_drivers": "Embedded finance, real-time payments, DeFi maturation, open banking regulations, SMB adoption",
        "risks": "Regulatory tightening, fraud sophistication, incumbents catching up, rate sensitivity",
    },
}

CONSUMER_DATA = {
    "ev": {
        "segments": "Early adopters (tech-savvy, eco-conscious), fleet operators (TCO-driven), mainstream (range-anxiety sensitive)",
        "demographics": "Primary: 30-50 age, $75K+ income, suburban. Growing: urban Gen-Z, ride-share drivers",
        "pain_points": "Range anxiety, charging time, upfront cost, resale uncertainty, cold-weather performance",
        "trends": "Used EV market growing 40% YoY, subscription models gaining traction, V2G interest rising",
    },
    "ai": {
        "segments": "Enterprise (productivity/automation), developers (tooling/copilots), consumers (assistants/creative), researchers",
        "demographics": "Enterprise: F500 CIOs. Developers: 25-40 age, global. Consumer: broad, skewing younger",
        "pain_points": "Trust/accuracy, integration complexity, cost unpredictability, data privacy, vendor lock-in",
        "trends": "Agent-based workflows, on-device AI, vertical-specific models, AI-native startups disrupting incumbents",
    },
    "fintech": {
        "segments": "SMBs (payments/lending), gig workers (banking), underbanked (mobile-first), enterprises (treasury)",
        "demographics": "Global south: mobile-first, <30 age. West: SMB owners 25-45, freelancers",
        "pain_points": "Cross-border fees, compliance burden, fragmented tools, credit access, trust in neo-banks",
        "trends": "Embedded finance in SaaS, BNPL maturation, instant settlements, crypto on/off ramps stabilizing",
    },
}


@tool()
async def research_market(sector: str) -> str:
    """Research market size, trends, and competitive landscape for a sector."""
    key = _match_sector(sector)
    if key and key in MARKET_DATA:
        d = MARKET_DATA[key]
        return (
            f"Market Research: {sector.upper()}\n"
            f"- Market Size: {d['market_size']}\n"
            f"- Top Players: {d['top_players']}\n"
            f"- Growth Drivers: {d['growth_drivers']}\n"
            f"- Key Risks: {d['risks']}"
        )
    return f"No detailed market data available for '{sector}'. Try: EV, AI, or fintech."


@tool()
async def research_competitors(sector: str, focus: str) -> str:
    """Deep-dive on competitive dynamics in a sector with a specific focus area."""
    key = _match_sector(sector)
    if key and key in MARKET_DATA:
        return (
            f"Competitive Analysis ({sector}, focus: {focus}):\n"
            f"Top players: {MARKET_DATA[key]['top_players']}\n"
            f"The market is consolidating around platform plays. "
            f"Regarding '{focus}': differentiation increasingly comes from "
            f"ecosystem lock-in, distribution partnerships, and vertical integration."
        )
    return f"No competitor data for '{sector}'."


@tool()
async def analyze_segments(sector: str) -> str:
    """Analyze customer segments, demographics, and behavior for a sector."""
    key = _match_sector(sector)
    if key and key in CONSUMER_DATA:
        d = CONSUMER_DATA[key]
        return (
            f"Consumer Insights: {sector.upper()}\n"
            f"- Segments: {d['segments']}\n"
            f"- Demographics: {d['demographics']}\n"
            f"- Pain Points: {d['pain_points']}\n"
            f"- Trends: {d['trends']}"
        )
    return f"No consumer data for '{sector}'."


@tool()
async def survey_sentiment(sector: str, topic: str) -> str:
    """Get consumer sentiment data on a specific topic within a sector."""
    return (
        f"Sentiment Analysis ({sector}, topic: {topic}):\n"
        f"Positive: 52% | Neutral: 31% | Negative: 17%\n"
        f"Key themes: value-for-money concerns, feature satisfaction, trust building.\n"
        f"NPS trend: improving (+8 pts YoY)."
    )


@tool()
async def write_section(title: str, content: str) -> str:
    """Write a polished section for the final market research report."""
    return f"## {title}\n\n{content}\n"


@tool()
async def write_executive_summary(findings: str) -> str:
    """Write an executive summary synthesizing key findings."""
    return f"## Executive Summary\n\n{findings}\n"


def _match_sector(query: str) -> str | None:
    q = query.lower()
    for key in MARKET_DATA:
        if key in q:
            return key
    if "electric" in q or "vehicle" in q or "car" in q:
        return "ev"
    if "artificial" in q or "machine learning" in q or "llm" in q or "agent" in q:
        return "ai"
    if "financial" in q or "payment" in q or "banking" in q:
        return "fintech"
    return None


# ---------------------------------------------------------------------------
# Delegation tools (spawn sub-agents)
# ---------------------------------------------------------------------------

@tool(timeout_seconds=1200)
async def delegate_to_market_analyst(sector: str, questions: str) -> str:
    """Delegate market & competitive research to the MarketAnalyst agent."""
    import time as _t; print(f"  [MarketAnalyst] starting (sector={sector})...", flush=True); _s = _t.time()
    analyst = Agent(
        name="MarketAnalyst",
        provider=AnthropicProvider(model=MODEL),
        prompt=(
            "You are a senior market analyst. Research the given sector thoroughly:\n"
            "1. Use research_market to get the market overview\n"
            "2. Use research_competitors to analyze competitive dynamics\n"
            "3. Synthesize your findings into clear, data-driven insights\n"
            "Be specific with numbers and name key players."
        ),
        tools=[research_market, research_competitors],
        max_iterations=10,
    )
    result = await analyst.run(
        f"Research the {sector} sector. Key questions: {questions}",
        metadata={"role": "market_analyst", "sector": sector},
    )
    print(f"  [MarketAnalyst] done in {_t.time()-_s:.1f}s (status={result.status}, iters={result.iteration_count})", flush=True)
    return result.answer or "Market analysis complete but no summary produced."


@tool(timeout_seconds=1200)
async def delegate_to_consumer_insights(sector: str, questions: str) -> str:
    """Delegate consumer/segment analysis to the ConsumerInsight agent."""
    import time as _t; print(f"  [ConsumerInsight] starting (sector={sector})...", flush=True); _s = _t.time()
    insights = Agent(
        name="ConsumerInsight",
        provider=AnthropicProvider(model=MODEL),
        prompt=(
            "You are a consumer insights specialist. Analyze customer segments:\n"
            "1. Use analyze_segments for segment/demographic data\n"
            "2. Use survey_sentiment for sentiment on key topics\n"
            "3. Identify underserved segments and emerging behavior shifts\n"
            "Focus on actionable insights, not just data."
        ),
        tools=[analyze_segments, survey_sentiment],
        max_iterations=10,
    )
    result = await insights.run(
        f"Analyze consumer landscape for {sector}. Key questions: {questions}",
        metadata={"role": "consumer_insights", "sector": sector},
    )
    print(f"  [ConsumerInsight] done in {_t.time()-_s:.1f}s (status={result.status}, iters={result.iteration_count})", flush=True)
    return result.answer or "Consumer analysis complete but no summary produced."


@tool(timeout_seconds=1200)
async def delegate_to_report_writer(research_notes: str) -> str:
    """Delegate final report writing to the ReportWriter agent."""
    import time as _t; print(f"  [ReportWriter] starting...", flush=True); _s = _t.time()
    writer = Agent(
        name="ReportWriter",
        provider=AnthropicProvider(model=MODEL),
        prompt=(
            "You are an expert business report writer. Given research notes:\n"
            "1. Use write_executive_summary for a concise overview of key findings\n"
            "2. Use write_section for each major topic area\n"
            "3. Structure the report logically: summary, market, consumers, recommendations\n"
            "Write for a C-suite audience — concise, data-backed, action-oriented."
        ),
        tools=[write_executive_summary, write_section],
        max_iterations=10,
    )
    result = await writer.run(
        f"Write a market research report from these notes:\n\n{research_notes}",
        metadata={"role": "report_writer"},
    )
    print(f"  [ReportWriter] done in {_t.time()-_s:.1f}s (status={result.status}, iters={result.iteration_count})", flush=True)
    return result.answer or "Report generation complete."


# ---------------------------------------------------------------------------
# Coordinator
# ---------------------------------------------------------------------------

coordinator = Agent(
    name="ResearchCoordinator",
    provider=AnthropicProvider(model=MODEL),
    prompt=(
        "You are a market research team coordinator. When given a research brief:\n\n"
        "1. Delegate market & competitive research to the MarketAnalyst\n"
        "2. Delegate consumer segment analysis to ConsumerInsight\n"
        "3. Once both return, delegate report writing to the ReportWriter with combined notes\n"
        "4. Return the final report\n\n"
        "Be specific with delegation instructions — tell each specialist what to focus on."
    ),
    tools=[delegate_to_market_analyst, delegate_to_consumer_insights, delegate_to_report_writer],
    max_iterations=15,
    max_delegation_depth=2,
    monitor=True,
)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    print("=" * 70)
    print("  Synapse Multi-Agent Market Research")
    print("=" * 70)
    print()

    brief = (
        "Analyse the observability, scalability and evaluation landscape of Agentic AI frameworks. "
        "I need: (1) how current agentic frameworks handle observability and monitoring of agent runs, "
        "(2) scalability challenges and approaches for multi-agent systems, "
        "(3) evaluation methodologies — how teams measure agent quality, reliability, and correctness, "
        "(4) key players, competitive landscape, and strategic recommendations for building in this space."
    )
    print(f"Brief: {brief}")
    print()
    print("Running research team (Coordinator -> Analyst + Consumer + Writer)...")
    print()

    result = await coordinator.run(
        brief,
        metadata={"project": "ai_sector_analysis", "client": "example"},
    )

    print("-" * 70)
    print(f"Status:     {result.status}")
    print(f"Iterations: {result.iteration_count}")
    print(f"Tokens:     {result.usage.total_tokens:,}")
    if result.usage.cost_usd:
        print(f"Cost:       ${result.usage.cost_usd:.4f}")
    print(f"Run ID:     {result.run_id}")
    print("-" * 70)
    print()
    print(result.answer or "(no answer)")
    print()
    print("=" * 70)
    print("  To monitor in the dashboard:")
    print("    uv run synapse server")
    print("    Open http://localhost:8000")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
