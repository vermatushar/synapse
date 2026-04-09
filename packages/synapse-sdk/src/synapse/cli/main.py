"""Synapse CLI entry point.

Provides ops commands for inspecting agent runs, traces, and database.
Agents are started programmatically via ``agent.run()``; this CLI is
for monitoring, inspection, and server management.
"""

from __future__ import annotations

import asyncio

import typer
from rich.console import Console

from synapse.core.constants import (
    DEFAULT_CLASSIFIER_MODEL,
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_SERVER_PORT,
)

app = typer.Typer(
    name="synapse",
    help="Synapse — Agent runtime and monitoring platform.",
    no_args_is_help=True,
)
console = Console()


def _register_subcommands() -> None:
    """Register subcommand groups. Called after app is created."""
    from synapse.cli.db import app as db_app
    from synapse.cli.runs import app as runs_app
    from synapse.cli.traces import app as traces_app

    app.add_typer(db_app)
    app.add_typer(runs_app)
    app.add_typer(traces_app)


_register_subcommands()


def _resolve_db_url(db: str | None) -> str | None:
    """Resolve --db flag to a full database URL.

    Accepts:
      - None → returns None (use default)
      - Full database URL (contains ://) → pass through
      - Bare file path (./my.db, /path/to/db) → convert to sqlite+aiosqlite:///abs/path
    """
    if db is None:
        return None
    if "://" in db:
        return db
    from pathlib import Path

    return f"sqlite+aiosqlite:///{Path(db).resolve()}"


@app.callback(invoke_without_command=True)
def main(
    version: bool = typer.Option(False, "--version", "-v", help="Show version and exit."),
) -> None:
    """Synapse — Agent runtime and monitoring platform."""
    if version:
        from synapse import __version__

        typer.echo(f"synapse {__version__}")
        raise typer.Exit()


@app.command()
def server(
    port: int = typer.Option(DEFAULT_SERVER_PORT, "--port", "-p", help="Server port."),
    db: str | None = typer.Option(None, "--db", help="Database URL or SQLite file path."),
    classifier_model: str = typer.Option(
        DEFAULT_CLASSIFIER_MODEL, help="Classifier model for the monitoring pipeline."
    ),
    embedding_model: str = typer.Option(
        DEFAULT_EMBEDDING_MODEL, help="Embedding model for semantic search."
    ),
    redis: str | None = typer.Option(None, "--redis", help="Redis URL for event transport."),
    workers: int = typer.Option(1, "--workers", "-w", help="Number of uvicorn workers."),
) -> None:
    """Start the Synapse monitoring server."""
    import os

    try:
        import uvicorn  # noqa: F401

        from synapse.core.config import SynapseConfig
        from synapse.server.app import create_app
    except ImportError:
        console.print(
            "[red]Server requires FastAPI + uvicorn.[/red] Run: pip install synapse[server]"
        )
        raise typer.Exit(1) from None

    database_url = (
        _resolve_db_url(db)
        or os.environ.get("SYNAPSE_DATABASE_URL", "sqlite+aiosqlite:///synapse.db")
    )
    config = SynapseConfig(
        database_url=database_url,
        classifier_model=classifier_model,
        embedding_model=embedding_model,
        redis_url=redis,
        server_port=port,
    )

    console.print(
        f"[bold green]Synapse Server[/bold green] starting at "
        f"[link=http://localhost:{port}]http://localhost:{port}[/link]"
    )
    console.print(f"[dim]Database: {database_url}[/dim]")
    console.print("[dim]Press Ctrl+C to stop.[/dim]\n")

    app_instance = create_app(config)
    uvicorn.run(app_instance, host="0.0.0.0", port=port, workers=workers)


# ---------------------------------------------------------------------------
# Monitoring commands
# ---------------------------------------------------------------------------


@app.command()
def signals(
    run: str | None = typer.Option(None, help="Filter by run ID"),
    name: str | None = typer.Option(None, help="Filter by signal name"),
    db: str | None = typer.Option(None, "--db", help="Database URL"),
) -> None:
    """List detected signals."""
    asyncio.run(_list_signals(run, name, db))


async def _list_signals(
    run_id: str | None,
    signal_name: str | None,
    db_url: str | None,
) -> None:
    from synapse.db.session import get_database_url, get_engine, reset_engine
    from synapse.runtime.state import SQLAlchemyStateStore

    resolved = _resolve_db_url(db_url) or get_database_url()
    engine = await get_engine(url=resolved)
    _store = SQLAlchemyStateStore(engine)
    console.print("[bold]Signals[/bold]")
    console.print(f"[dim]Database: {resolved}[/dim]")
    if run_id:
        console.print(f"[dim]Filter run: {run_id}[/dim]")
    if signal_name:
        console.print(f"[dim]Filter name: {signal_name}[/dim]")
    # Future: query store for signals
    await reset_engine()


@app.command()
def search(
    query: str = typer.Argument(..., help="Natural language search query"),
    limit: int = typer.Option(10, help="Max results"),
    db: str | None = typer.Option(None, "--db", help="Database URL"),
) -> None:
    """Search across agent interactions."""
    asyncio.run(_run_search(query, limit, db))


async def _run_search(query: str, limit: int, db_url: str | None) -> None:
    import logging
    import os

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("synapse.monitor.search.reranker").setLevel(logging.WARNING)

    # Support GEMINI_API_KEY as alias for GOOGLE_API_KEY
    if os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]

    from synapse.core.constants import resolve_database_url
    from synapse.db.session import get_engine, reset_engine
    from synapse.runtime.state import SQLAlchemyStateStore

    resolved = _resolve_db_url(db_url) or resolve_database_url()
    engine = await get_engine(url=resolved)
    store = SQLAlchemyStateStore(engine)

    console.print(f"[bold]Searching:[/bold] {query}")
    console.print(f"[dim]Database: {resolved}[/dim]")

    # Build embedding provider
    embedder = None
    if os.environ.get("GOOGLE_API_KEY") or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        try:
            from synapse.monitor.embeddings.google_provider import GoogleEmbeddingProvider

            embedder = GoogleEmbeddingProvider()
        except Exception:
            pass
    if embedder is None:
        from synapse.core.embeddings import MockEmbeddingProvider

        embedder = MockEmbeddingProvider()
        console.print("[dim yellow]No GOOGLE_API_KEY set — using mock embeddings (results may be poor)[/dim yellow]")

    # Build vector store
    from pathlib import Path

    from synapse.monitor.search.vector_store import ChromaVectorStore

    db_path = resolved.split("///", 1)[-1] if "///" in resolved else None
    if db_path:
        chroma_dir = Path(db_path).parent / ".synapse_vectors"
    else:
        chroma_dir = Path.cwd() / ".synapse_vectors"
    vector_store = ChromaVectorStore(persist_dir=chroma_dir)

    # Build reranker
    reranker = None
    try:
        from synapse.monitor.search.reranker import FlashReranker

        reranker = FlashReranker()
    except ImportError:
        pass

    # Run search
    from synapse.core.types import SearchQuery
    from synapse.monitor.search.engine import SearchEngine

    engine_search = SearchEngine(
        store=store, embedder=embedder, vector_store=vector_store, reranker=reranker
    )
    results = await engine_search.search(SearchQuery(text=query, limit=limit, filters={}))

    if not results:
        console.print("\n[yellow]No results found.[/yellow]")
        console.print("[dim]Hint: Run `synapse embed-backfill` first to index existing runs.[/dim]")
    else:
        console.print(f"\n[bold green]{len(results)} results[/bold green]\n")
        for i, r in enumerate(results, 1):
            score = r.relevance_score
            color = "green" if score > 0.7 else "yellow" if score > 0.4 else "red"
            agent = r.meta.get("agent_name", "unknown")
            status = r.meta.get("status", "?")
            created = r.meta.get("created_at", "")
            console.print(
                f"  [{color}]{i}. [{score:.2%}][/{color}] "
                f"[bold]{agent}[/bold] ({status}) — {r.run_id[:12]}…"
            )
            snippet = r.snippet[:120].replace("\n", " ")
            if snippet:
                console.print(f"     [dim]{snippet}[/dim]")
            if created:
                console.print(f"     [dim]Created: {created}[/dim]")
            console.print()

    await reset_engine()


@app.command()
def experiments(
    status: str | None = typer.Option(None, help="Filter by status (active|paused|completed)"),
    db: str | None = typer.Option(None, "--db", help="Database URL"),
) -> None:
    """List experiments."""
    console.print("[bold]Experiments[/bold]")
    if status:
        console.print(f"[dim]Filter status: {status}[/dim]")
    console.print("[dim]Use the API for full experiment management[/dim]")


@app.command()
def alerts(
    enabled: bool | None = typer.Option(None, help="Filter by enabled status"),
    signal: str | None = typer.Option(None, help="Filter by signal name"),
    db: str | None = typer.Option(None, "--db", help="Database URL"),
) -> None:
    """List alert rules."""
    console.print("[bold]Alert Rules[/bold]")
    if signal:
        console.print(f"[dim]Filter signal: {signal}[/dim]")
    console.print("[dim]Use the API for full alert management[/dim]")


@app.command()
def jobs(
    queue: str | None = typer.Option(None, help="Filter by queue"),
    status: str | None = typer.Option(None, help="Filter by status"),
    db: str | None = typer.Option(None, "--db", help="Database URL"),
) -> None:
    """List monitoring pipeline jobs."""
    console.print("[bold]Jobs[/bold]")
    if queue:
        console.print(f"[dim]Filter queue: {queue}[/dim]")
    if status:
        console.print(f"[dim]Filter status: {status}[/dim]")
    console.print("[dim]Use the API for full job management[/dim]")


@app.command("jobs-replay")
def jobs_replay(
    job_id: str | None = typer.Argument(None, help="Job ID to replay"),
    queue: str | None = typer.Option(None, help="Replay all dead jobs in queue"),
    status: str = typer.Option("dead", help="Job status to replay"),
    db: str | None = typer.Option(None, "--db", help="Database URL"),
) -> None:
    """Replay failed/dead monitoring jobs."""
    if job_id:
        console.print(f"Replaying job {job_id}")
    elif queue:
        console.print(f"Replaying all {status} jobs in queue {queue}")
    else:
        console.print("[red]Specify a job_id or --queue[/red]")


@app.command("signals-backfill")
def signals_backfill(
    since: str | None = typer.Option(None, help="Backfill since date (YYYY-MM-DD)"),
    signal: str | None = typer.Option(None, help="Specific signal to backfill"),
    db: str | None = typer.Option(None, "--db", help="Database URL"),
) -> None:
    """Backfill signal detection for historical runs."""
    console.print(f"[bold]Backfilling signals[/bold] since={since} signal={signal}")
    console.print("[dim]Requires configured LLM provider[/dim]")


@app.command("embed-backfill")
def embed_backfill(
    db: str | None = typer.Option(None, "--db", help="Database URL"),
) -> None:
    """Generate embeddings for all existing runs and store in ChromaDB.

    Run this once after enabling search, or whenever you add runs
    from external sources. Already-indexed runs are upserted (safe to re-run).
    """
    asyncio.run(_embed_backfill(db))


async def _embed_backfill(db_url: str | None) -> None:
    import logging
    import os

    logging.getLogger("httpx").setLevel(logging.WARNING)

    # Support GEMINI_API_KEY as alias for GOOGLE_API_KEY
    if os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]

    from synapse.core.constants import resolve_database_url
    from synapse.db.session import get_engine, reset_engine
    from synapse.runtime.state import SQLAlchemyStateStore

    resolved = _resolve_db_url(db_url) or resolve_database_url()
    engine = await get_engine(url=resolved)
    store = SQLAlchemyStateStore(engine)

    console.print("[bold]Embedding backfill[/bold]")
    console.print(f"[dim]Database: {resolved}[/dim]")

    # Embedding provider
    embedder = None
    if os.environ.get("GOOGLE_API_KEY") or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        try:
            from synapse.monitor.embeddings.google_provider import GoogleEmbeddingProvider

            embedder = GoogleEmbeddingProvider()
            console.print(f"[dim]Embedding provider: Google ({DEFAULT_EMBEDDING_MODEL})[/dim]")
        except Exception:
            pass
    if embedder is None:
        from synapse.core.embeddings import MockEmbeddingProvider

        embedder = MockEmbeddingProvider()
        console.print("[dim yellow]No GOOGLE_API_KEY — using mock embeddings[/dim yellow]")

    # Vector store
    from pathlib import Path

    from synapse.monitor.search.vector_store import ChromaVectorStore

    db_path = resolved.split("///", 1)[-1] if "///" in resolved else None
    if db_path:
        chroma_dir = Path(db_path).parent / ".synapse_vectors"
    else:
        chroma_dir = Path.cwd() / ".synapse_vectors"
    vector_store = ChromaVectorStore(persist_dir=chroma_dir)
    console.print(f"[dim]Vector store: {chroma_dir}[/dim]")

    # Fetch all runs
    from synapse.monitor.embeddings.worker import EmbeddingsWorker

    worker = EmbeddingsWorker(store=store, embedder=embedder, vector_store=vector_store)

    runs_resp = await store.list_runs(limit=10000)
    runs = runs_resp if isinstance(runs_resp, list) else getattr(runs_resp, "runs", [])
    console.print(f"\nFound [bold]{len(runs)}[/bold] runs to index\n")

    indexed = 0
    for run in runs:
        run_id = run.id if hasattr(run, "id") else run
        try:
            await worker.process_run({"run_id": run_id}, ctx=None)
            indexed += 1
            console.print(f"  [green]✓[/green] {run_id}")
        except Exception as e:
            console.print(f"  [red]✗[/red] {run_id} — {e}")

    console.print(f"\n[bold green]Done![/bold green] Indexed {indexed}/{len(runs)} runs")
    console.print(f"[dim]Vectors stored at: {chroma_dir}[/dim]")
    console.print("[dim]You can now run: synapse search \"your query\"[/dim]")

    await reset_engine()


# ---------------------------------------------------------------------------
# Dashboard & Server
# ---------------------------------------------------------------------------


@app.command()
def dashboard(
    port: int = typer.Option(8001, "--port", "-p", help="Port to serve on."),
    db: str | None = typer.Option(None, "--db", help="Database URL or SQLite file path."),
    open_browser: bool = typer.Option(False, "--open", help="Open browser on start."),
) -> None:
    """Launch the Synapse observability dashboard.

    Starts a local server that reads from the same database as
    your agent runs. All data is read-only.

    Examples:
        synapse dashboard
        synapse dashboard --db ./my-agent.db
        synapse dashboard --db sqlite+aiosqlite:///path/to/synapse.db
    """
    try:
        import uvicorn  # noqa: F401

        from synapse.dashboard.api import create_dashboard_api
    except ImportError:
        console.print(
            "[red]Dashboard requires FastAPI + uvicorn.[/red] Run: pip install synapse[server]"
        )
        raise typer.Exit(1) from None

    async def _start() -> None:
        from synapse.db.session import get_engine
        from synapse.runtime.state import SQLAlchemyStateStore

        db_url = _resolve_db_url(db)
        engine = await get_engine(url=db_url)
        store = SQLAlchemyStateStore(engine)
        api = create_dashboard_api(store)

        from synapse.db.session import get_database_url

        resolved = db_url or get_database_url()
        console.print(
            f"[bold green]Synapse Dashboard[/bold green] running at "
            f"[link=http://localhost:{port}]http://localhost:{port}[/link]"
        )
        console.print(f"[dim]Database: {resolved}[/dim]")
        console.print("[dim]Press Ctrl+C to stop.[/dim]\n")

        if open_browser:
            import webbrowser

            webbrowser.open(f"http://localhost:{port}")

        config = uvicorn.Config(api, host="0.0.0.0", port=port, log_level="warning")
        server = uvicorn.Server(config)
        await server.serve()

    asyncio.run(_start())
