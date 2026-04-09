"""FastAPI application factory for the Synapse server."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from synapse.core.config import SynapseConfig
from synapse.server.middleware.cors import add_cors
from synapse.server.routers import alerts, events, experiments, jobs, runs, search, signals

logger = logging.getLogger(__name__)


def _make_lifespan(cfg: SynapseConfig):
    """Build a lifespan context manager that captures *cfg* from the factory."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Deferred imports to avoid circular dependencies at module level.
        from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

        from synapse.core.embeddings import MockEmbeddingProvider  # noqa: F811
        from synapse.core.events import resolve_transport
        from synapse.core.jobs import JobExecutor
        from synapse.monitor.pipeline import MonitorPipeline
        from synapse.runtime.state import SQLAlchemyStateStore

        engine: AsyncEngine | None = None
        store: SQLAlchemyStateStore | None = None
        pipeline: MonitorPipeline | None = None
        transport = None
        executor: JobExecutor | None = None

        # -- Initialise store --------------------------------------------------
        try:
            connect_args: dict = {}
            if cfg.database_url.startswith("sqlite"):
                connect_args["check_same_thread"] = False

            engine = create_async_engine(
                cfg.database_url,
                echo=False,
                connect_args=connect_args,
            )

            # Auto-create tables for SQLite (zero-config promise)
            if cfg.database_url.startswith("sqlite"):
                from pathlib import Path

                from synapse.db.models import Base

                db_path = (
                    cfg.database_url.split("///", 1)[-1]
                    if "///" in cfg.database_url
                    else None
                )
                if db_path:
                    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
                async with engine.begin() as conn:
                    await conn.run_sync(Base.metadata.create_all)

            store = SQLAlchemyStateStore(engine)
            logger.info("State store initialised (%s)", cfg.database_url.split("://")[0])
        except Exception:
            logger.warning("Failed to initialise state store — running without persistence", exc_info=True)
            store = None

        # -- Initialise event transport ----------------------------------------
        try:
            transport = resolve_transport(cfg)
        except Exception:
            logger.warning("Failed to resolve event transport — using None", exc_info=True)
            transport = None

        # -- Initialise job executor -------------------------------------------
        try:
            executor = JobExecutor(concurrency=cfg.job_concurrency)
        except Exception:
            logger.warning("Failed to create job executor", exc_info=True)
            executor = None

        # -- Resolve LLM provider for classifiers --------------------------------
        classifier_provider = None
        try:
            import os

            api_key = os.environ.get("ANTHROPIC_API_KEY")
            if api_key:
                from synapse.llm.anthropic import AnthropicProvider

                classifier_provider = AnthropicProvider(
                    model=cfg.classifier_model or "claude-haiku-4-5-20251001"
                )
                logger.info("Classifier LLM provider: Anthropic (%s)", cfg.classifier_model)
            else:
                logger.info("No ANTHROPIC_API_KEY — signal classifiers will be inactive")
        except Exception:
            logger.warning("Failed to create classifier provider", exc_info=True)

        # -- Resolve embedding provider ----------------------------------------
        embedder = None
        try:
            import os as _os

            # Support both GOOGLE_API_KEY and GEMINI_API_KEY
            gemini_key = _os.environ.get("GEMINI_API_KEY")
            if gemini_key and not _os.environ.get("GOOGLE_API_KEY"):
                _os.environ["GOOGLE_API_KEY"] = gemini_key
            if _os.environ.get("GOOGLE_API_KEY") or _os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
                from synapse.monitor.embeddings.google_provider import GoogleEmbeddingProvider

                embedder = GoogleEmbeddingProvider(
                    model=cfg.embedding_model or "gemini-embedding-001",
                    dimensions=cfg.embedding_dimensions,
                )
                logger.info("Embedding provider: Google (%s)", cfg.embedding_model)
            else:
                embedder = MockEmbeddingProvider(dimensions=cfg.embedding_dimensions)
                logger.info("No GOOGLE_API_KEY — using MockEmbeddingProvider (search quality will be limited)")
        except Exception:
            embedder = MockEmbeddingProvider(dimensions=cfg.embedding_dimensions)
            logger.warning("Failed to create Google embedding provider, using mock", exc_info=True)

        # -- Resolve vector store (ChromaDB) -----------------------------------
        vector_store = None
        try:
            from synapse.monitor.search.vector_store import ChromaVectorStore

            # Store ChromaDB data alongside the SQLite file
            db_path = cfg.database_url.split("///", 1)[-1] if "///" in cfg.database_url else None
            if db_path:
                from pathlib import Path

                chroma_dir = Path(db_path).parent / ".synapse_vectors"
                vector_store = ChromaVectorStore(persist_dir=chroma_dir)
            else:
                import tempfile

                chroma_dir = Path(tempfile.mkdtemp(prefix="synapse_vectors_"))
                vector_store = ChromaVectorStore(persist_dir=chroma_dir)
            logger.info("Vector store: ChromaDB at %s", chroma_dir)
        except ImportError:
            logger.info("chromadb not installed — search will be unavailable (pip install synapse[search])")
        except Exception:
            logger.warning("Failed to initialize ChromaDB vector store", exc_info=True)

        # -- Resolve reranker (FlashRank) --------------------------------------
        reranker = None
        try:
            from synapse.monitor.search.reranker import FlashReranker

            reranker = FlashReranker()
            logger.info("Reranker: FlashRank")
        except ImportError:
            logger.info("flashrank not installed — search will use vector similarity only")
        except Exception:
            logger.warning("Failed to initialize FlashRank reranker", exc_info=True)

        # -- Initialise monitor pipeline ---------------------------------------
        poll_task = None
        try:
            if store is not None and executor is not None:
                pipeline = MonitorPipeline(
                    store=store,
                    executor=executor,
                    classifier_provider=classifier_provider,
                    search_provider=classifier_provider,
                    embedder=embedder,
                    event_transport=transport,
                    vector_store=vector_store,
                    reranker=reranker,
                )
                await pipeline.start()
                logger.info("Monitor pipeline started")

                # Poll DB for completed runs that need signal classification.
                # This handles the case where agents write to the DB from
                # a separate process and the in-memory event bus never fires.
                if classifier_provider is not None:
                    import asyncio

                    async def _poll_for_completed_runs() -> None:
                        seen: set[str] = set()
                        while True:
                            try:
                                await asyncio.sleep(10)
                                runs = await store.list_runs(limit=100, status="success")
                                for run in runs:
                                    rid = run.id
                                    if rid not in seen:
                                        seen.add(rid)
                                        await pipeline.on_run_completed({"run_id": rid})
                            except asyncio.CancelledError:
                                break
                            except Exception:
                                logger.debug("Poll cycle error", exc_info=True)

                    poll_task = asyncio.create_task(_poll_for_completed_runs())
            else:
                logger.warning(
                    "Monitor pipeline not started (store=%s, executor=%s)",
                    "ok" if store else "missing",
                    "ok" if executor else "missing",
                )
        except Exception:
            logger.warning("Failed to start monitor pipeline", exc_info=True)
            pipeline = None

        # -- Expose components on sub-app state for routers --------------------
        app.state.store = store
        app.state.transport = transport
        app.state.executor = executor
        app.state.pipeline = pipeline
        app.state.config = cfg

        yield

        # -- Shutdown ----------------------------------------------------------
        if poll_task is not None:
            poll_task.cancel()
            try:
                await poll_task
            except asyncio.CancelledError:
                pass

        # -- Shutdown ----------------------------------------------------------
        if pipeline is not None:
            try:
                await pipeline.stop()
                logger.info("Monitor pipeline stopped")
            except Exception:
                logger.warning("Error stopping monitor pipeline", exc_info=True)

        if engine is not None:
            try:
                await engine.dispose()
                logger.info("Database engine disposed")
            except Exception:
                logger.warning("Error disposing database engine", exc_info=True)

    return lifespan


def create_app(config: SynapseConfig | None = None) -> FastAPI:
    """Create and configure the Synapse FastAPI application.

    Args:
        config: Optional SynapseConfig. If None, resolves from environment.

    Returns:
        Configured FastAPI application with all routers and middleware.
    """
    from synapse.server.config import resolve_server_config

    cfg = resolve_server_config(config)

    # API v1 sub-app — routers access request.app.state (which is api_v1.state)
    api_v1 = FastAPI(title="Synapse API v1")

    # Health check on the v1 sub-app
    @api_v1.get("/health")
    async def health_check():
        return {"status": "ok"}

    # Mount all routers on the v1 sub-app
    api_v1.include_router(runs.router)
    api_v1.include_router(signals.router)
    api_v1.include_router(search.router)
    api_v1.include_router(experiments.router)
    api_v1.include_router(alerts.router)
    api_v1.include_router(jobs.router)
    api_v1.include_router(events.router)

    # Build lifespan for the main app — sets state on api_v1 so routers can find it.
    # Sub-app lifespans don't trigger when mounted, so the main app owns initialization.
    _raw_lifespan = _make_lifespan(cfg)

    @asynccontextmanager
    async def main_lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with _raw_lifespan(api_v1):
            yield

    app = FastAPI(
        title="Synapse API",
        version="0.1.0",
        description="Synapse agent runtime and monitoring API",
        lifespan=main_lifespan,
    )

    # Store config on app state for access by route handlers
    app.state.config = cfg

    # Middleware
    add_cors(app)

    # Mount v1 under /api/v1
    app.mount("/api/v1", api_v1)

    # Serve dashboard — SPA with client-side routing.
    # StaticFiles handles real files (JS/CSS/assets). A catch-all route
    # returns index.html for any other path so react-router can handle it.
    import os

    from fastapi.responses import FileResponse
    from starlette.staticfiles import StaticFiles

    dashboard_dist = os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "dashboard", "dist")
    )
    if os.path.isdir(dashboard_dist):
        index_html = os.path.join(dashboard_dist, "index.html")
        app.mount("/assets", StaticFiles(directory=os.path.join(dashboard_dist, "assets")), name="assets")

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str) -> FileResponse:
            # Serve actual files if they exist, otherwise return index.html
            file_path = os.path.join(dashboard_dist, full_path)
            if full_path and os.path.isfile(file_path):
                return FileResponse(file_path)
            return FileResponse(index_html)

    return app
