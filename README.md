<p align="center">
  <h1 align="center">Synapse</h1>
  <p align="center">
    Unified agent runtime and monitoring platform.<br/>
    Build AI agents, orchestrate multi-agent workflows, and monitor everything in real time.
  </p>
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> &middot;
  <a href="#features">Features</a> &middot;
  <a href="#usage">Usage</a> &middot;
  <a href="#dashboard">Dashboard</a> &middot;
  <a href="#contributing">Contributing</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/status-alpha-orange" alt="Status: Alpha" />
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/license-Apache%202.0-green" alt="License: Apache 2.0" />
</p>

> **Note**: Synapse is under active development. APIs, data models, and features may change between releases. We're building in the open and welcome contributions, feedback, and bug reports from the community.

<p align="center">
  <img src="docs/images/overview.png" alt="Synapse Dashboard — Overview" width="100%" />
</p>

---

## Features

- **Agent Runtime** -- Define agents with tools, run them in ReAct loops with automatic tool execution
- **Multi-Agent Delegation** -- Parent agents spawn child agents inside tool calls with automatic trace linking
- **LLM Providers** -- Anthropic, OpenAI (Chat + Responses API), with a clean provider interface for custom backends
- **Monitoring Pipeline** -- Automatic signal detection (hallucination, jailbreaking, user frustration, task failure, laziness, NSFW, forgetting, wins) powered by LLM classifiers
- **Semantic Search** -- Embed and search agent runs using vector similarity with reranking
- **Experiments** -- A/B test agent configurations with sticky variant assignment and statistical analysis
- **Alerts** -- Rule-based alerting with Slack and webhook channels
- **Background Jobs** -- Persistent job queue with parameter sweep support
- **Dashboard** -- React SPA with run explorer, trace viewer, signal analytics, search graph, and experiment comparison
- **CLI** -- Full-featured command-line interface for ops and monitoring

## Quick Start

```bash
# Install (requires Python 3.11+ and uv)
uv sync --all-extras

# Set your API key
export ANTHROPIC_API_KEY=sk-ant-...

# Run the example
cd packages/synapse-sdk
uv run python examples/simple_agent.py
```

## Installation

```bash
# Core (no LLM provider)
pip install synapse-agents

# With a provider
pip install synapse-agents[anthropic]
pip install synapse-agents[openai]

# With monitoring extras
pip install synapse-agents[embeddings]     # Google embedding provider
pip install synapse-agents[search]         # ChromaDB + FlashRank reranking
pip install synapse-agents[postgres]       # PostgreSQL + pgvector
pip install synapse-agents[redis]          # Redis event transport
pip install synapse-agents[server]         # FastAPI server + dashboard

# Everything
pip install synapse-agents[all]
```

## Usage

### Define an Agent

```python
from synapse import Agent, tool
from synapse.llm import AnthropicProvider

@tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

agent = Agent(
    provider=AnthropicProvider(model="claude-sonnet-4-6"),
    prompt="You are a calculator.",
    tools=[add],
)

result = await agent.run("What is 2 + 3?")
print(result.answer)
```

### Multi-Agent Delegation

```python
@tool()
async def delegate_to_researcher(query: str) -> str:
    """Hand off research to a specialist."""
    researcher = Agent(
        name="Researcher",
        provider=AnthropicProvider(model="claude-sonnet-4-6"),
        prompt="You are a research specialist.",
        tools=[search_web],
        database_url="sqlite+aiosqlite:///runs.db",
    )
    result = await researcher.run(query)
    return result.answer

coordinator = Agent(
    provider=AnthropicProvider(model="claude-sonnet-4-6"),
    prompt="You coordinate research tasks.",
    tools=[delegate_to_researcher],
    max_delegation_depth=2,
    database_url="sqlite+aiosqlite:///runs.db",
    monitor=True,
)
```

Child agent runs are automatically linked to the parent via `parent_run_id`, forming a trace tree visible in the dashboard.

### Enable Monitoring

```python
agent = Agent(
    provider=AnthropicProvider(model="claude-sonnet-4-6"),
    prompt="...",
    tools=[...],
    database_url="sqlite+aiosqlite:///app.db",
    monitor=True,  # Enable signal classification
)
```

With `monitor=True`, every completed run is analyzed for signals like jailbreaking attempts, user frustration, task failures, and more.

### Start the Server + Dashboard

```bash
# Serve the API and dashboard
synapse server --db ./app.db

# Open http://localhost:8000
```

## Dashboard

The built-in dashboard provides:

- **Runs** -- Browse and inspect agent runs with full message history and metadata
- **Traces** -- Visualize parent/child delegation trees across multi-agent workflows
- **Signals** -- Area charts, bar charts, and trend lines for detected signals over time
- **Search** -- Semantic search with a force-directed graph showing run relationships
- **Experiments** -- Compare A/B test variants with per-metric breakdowns
- **Alerts** -- Configure and monitor alert rules across signal types
- **Jobs** -- Track background job execution and parameter sweeps

Supports light and dark themes.

<table>
  <tr>
    <td><img src="docs/images/runs.png" alt="Runs view" /></td>
    <td><img src="docs/images/signals.png" alt="Signals view" /></td>
  </tr>
  <tr>
    <td><img src="docs/images/search.png" alt="Search graph" /></td>
    <td><img src="docs/images/signals_light.png" alt="Light mode" /></td>
  </tr>
</table>

## Project Structure

```
packages/
  synapse-sdk/          Python SDK
    src/synapse/
      agent.py          Agent definition and runtime facade
      tool.py           @tool decorator
      llm/              LLM providers (Anthropic, OpenAI, mock)
      loops/            Execution loops (ReAct, single-call)
      runtime/          Runner, state, persistence, sweep
      monitor/          Signal classifiers, search, experiments, alerts
      server/           FastAPI server with REST API + SSE
      cli/              Typer CLI (runs, traces, db, server, monitoring)
      db/               SQLAlchemy models and Alembic migrations
  dashboard/            React 19 + Vite + Tailwind 4 SPA
```

## CLI

```bash
synapse db upgrade              # Run migrations
synapse db downgrade            # Rollback one migration
synapse runs list               # List recent runs
synapse runs get <run-id>       # Show run details
synapse traces <run-id>         # Show trace tree
synapse server --db ./app.db    # Start API server + dashboard
synapse signals <run-id>        # Show signals for a run
synapse search "query"          # Semantic search across runs
synapse experiments             # List experiments
synapse alerts                  # List alert rules
synapse jobs                    # List background jobs
```

## Development

```bash
make install        # uv sync --all-extras
make test           # Run tests
make lint           # Ruff linting
make format         # Ruff formatting
make type-check     # mypy strict mode
make all            # lint + format + type-check + test
make dashboard-dev  # Start dashboard dev server
```

## What's Next

- Evals and experiments for automated prompt optimisation
- Custom model alignments for signal and noise detection

## Contributing

Synapse is in its early stages and we welcome contributions of all kinds. Whether it's fixing a typo, improving docs, reporting a bug, or building a new feature -- every contribution helps.

**Ways to contribute:**

- **Bug reports** -- Open an issue describing what happened, what you expected, and steps to reproduce
- **Feature requests** -- Open an issue describing the use case and proposed solution
- **Code contributions** -- Fork the repo, create a branch, and open a pull request
- **Documentation** -- Improvements to README, docstrings, or examples
- **New LLM providers** -- Implement the `LLMProvider` interface for additional backends
- **New signal classifiers** -- Add detection for new signal types beyond the built-in set
- **Dashboard improvements** -- UI/UX enhancements, new visualizations, accessibility

**Before submitting a PR:**

```bash
make all   # Ensure lint, format, type-check, and tests pass
```

If you're planning a larger change, open an issue first to discuss the approach. This helps avoid duplicate work and ensures the change aligns with the project direction.

## License

Apache-2.0 -- see [LICENSE](LICENSE) for details.
