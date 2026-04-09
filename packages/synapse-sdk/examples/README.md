# Synapse Examples

## Prerequisites

```bash
# Install synapse with all extras
cd packages/synapse-sdk
uv sync --all-extras

# Set your API key
export ANTHROPIC_API_KEY=sk-ant-...
```

## Examples

### 1. Simple Agent (`simple_agent.py`)

A basic calculator agent with two tools. No database, no monitoring — just agent + tools + LLM.

```bash
uv run python examples/simple_agent.py
```

### 2. Multi-Agent Research (`multi_agent_research.py`)

A coordinator agent that delegates to a fact-checker and a summarizer. All runs are persisted to SQLite and viewable in the dashboard.

```bash
uv run python examples/multi_agent_research.py
```

### 3. Market Research Team (`market_research.py`)

A four-agent team (Coordinator, MarketAnalyst, ConsumerInsight, ReportWriter) with simulated data sources.

```bash
uv run python examples/market_research.py
```

### 4. Hallucination Detection (`hallucination_demo.py`)

Demonstrates the hallucination signal classifier. Uses a MockLLM to simulate an agent that fabricates data not present in tool results. No live API calls needed (except for the classifier).

```bash
uv run python examples/hallucination_demo.py
```

## Viewing Results in the Dashboard

Agents with `monitor=True` auto-persist to `synapse.db` in the current working directory — no database config needed. Start the server from the same directory to explore runs, signals, and traces:

```bash
uv run synapse server
# Open http://localhost:8000
```

You can override the database location with:
- `SYNAPSE_DATABASE_URL` env var (e.g., `sqlite+aiosqlite:///path/to/my.db`)
- `--db` flag on the CLI (e.g., `uv run synapse server --db /path/to/my.db`)
- `database_url` parameter on the `Agent` constructor

## How Monitoring Works

When you set `monitor=True` on an agent:

1. **Signal Detection** — After each run completes, the monitoring pipeline scans for 8 built-in signals: `task_failure`, `user_frustration`, `forgetting`, `laziness`, `nsfw`, `jailbreaking`, `hallucination`, `wins`
2. **Embeddings** — Run content is embedded for semantic search
3. **Events** — Run lifecycle events are emitted via the event transport (SSE to dashboard)

View everything through:
- **Dashboard** at `http://localhost:8000` — Runs, Signals, Search, Experiments, Alerts
- **CLI** — `synapse runs list`, `synapse signals`, `synapse search "query"`
- **API** — `GET /api/v1/runs`, `GET /api/v1/signals`, `POST /api/v1/search`

## Architecture

```
┌──────────────────┐     ┌──────────────────┐
│  Coordinator     │────▶│  Sub-Agent 1     │  Sub-agent delegation
│  (tools)         │     │  (tools)         │  via parent_run_id
│                  │────▶│  Sub-Agent 2     │
└──────────────────┘     └──────────────────┘
        │
        ▼
┌──────────────────┐     ┌──────────────────┐
│  SQLite DB       │────▶│  Synapse Server  │──▶ Dashboard (React)
│  (runs, traces,  │     │  /api/v1/*       │    localhost:8000
│   signals, etc.) │     │  SSE streaming   │
└──────────────────┘     └──────────────────┘
```
