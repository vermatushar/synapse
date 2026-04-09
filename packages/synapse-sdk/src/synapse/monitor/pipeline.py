"""Monitor pipeline orchestrator — ties signals, embeddings, search, experiments, alerts together."""
from __future__ import annotations

import logging
from typing import Any

from synapse.core.embeddings import EmbeddingProvider
from synapse.core.events.bus import EventTransport, Unsubscribe
from synapse.core.jobs import JobExecutor, RetryPolicy
from synapse.monitor.alerts.engine import AlertEngine
from synapse.monitor.embeddings.worker import EmbeddingsWorker
from synapse.monitor.experiments.engine import ExperimentEngine
from synapse.monitor.search.engine import SearchEngine
from synapse.monitor.signals.classifiers import get_all_classifiers
from synapse.monitor.signals.engine import SignalEngine

logger = logging.getLogger(__name__)

SIGNAL_RETRY = RetryPolicy(max_attempts=3, initial_interval_ms=2000, timeout_ms=120_000)
EMBEDDING_RETRY = RetryPolicy(max_attempts=5, initial_interval_ms=3000, timeout_ms=300_000)


class MonitorPipeline:
    """Orchestrates all monitoring jobs."""

    def __init__(
        self,
        store: Any,
        executor: JobExecutor,
        classifier_provider: Any,
        search_provider: Any,
        embedder: EmbeddingProvider,
        event_transport: EventTransport | None = None,
        vector_store: Any | None = None,
        reranker: Any | None = None,
    ) -> None:
        self._store = store
        self._executor = executor
        self._event_transport = event_transport
        self._unsubs: list[Unsubscribe] = []

        self._signal_engine = SignalEngine(store=store, provider=classifier_provider)
        self._search_engine = SearchEngine(
            store=store,
            embedder=embedder,
            vector_store=vector_store,
            reranker=reranker,
            provider=search_provider,
        )
        self._experiment_engine = ExperimentEngine(store=store, provider=classifier_provider)
        self._alert_engine = AlertEngine(store=store)
        self._embeddings_worker = EmbeddingsWorker(
            store=store, embedder=embedder, vector_store=vector_store,
        )

        for classifier in get_all_classifiers():
            self._signal_engine.register(classifier)

    def setup_handlers(self) -> None:
        self._executor.register("embeddings:process_run", self._embeddings_worker.process_run)
        self._executor.register("signals:evaluate_run", self._evaluate_run_job)

    async def _evaluate_run_job(self, payload: dict[str, Any], ctx: Any) -> None:
        run_id = payload["run_id"]
        if ctx:
            await ctx.heartbeat()
        results = await self._signal_engine.evaluate_run(run_id)
        for result in results:
            if result.matched:
                alerts = await self._alert_engine.evaluate(result, run_id)
                for alert in alerts:
                    rules = await self._store.get_active_alert_rules()
                    for rule in rules:
                        if rule.id == alert.rule_id:
                            channel_config = (
                                rule.notification_channel
                                if isinstance(rule.notification_channel, dict)
                                else {}
                            )
                            await self._alert_engine.notify(alert, channel_config)
                            break

    async def on_run_completed(self, data: dict[str, Any]) -> None:
        run_id = data["run_id"]
        await self._executor.enqueue(
            queue="embeddings",
            handler="embeddings:process_run",
            payload={"run_id": run_id},
            retry_policy=EMBEDDING_RETRY,
        )
        await self._executor.enqueue(
            queue="signals",
            handler="signals:evaluate_run",
            payload={"run_id": run_id},
            retry_policy=SIGNAL_RETRY,
        )

    async def start(self) -> None:
        self.setup_handlers()
        if self._event_transport:
            unsub = self._event_transport.subscribe("run.completed", self.on_run_completed)
            self._unsubs.append(unsub)
            logger.info("Monitor pipeline started (event transport mode)")
        else:
            logger.info("Monitor pipeline started (standalone/polling mode)")
        await self._executor.start()

    async def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        await self._executor.stop()
        logger.info("Monitor pipeline stopped")

    @property
    def signal_engine(self) -> SignalEngine:
        return self._signal_engine

    @property
    def search_engine(self) -> SearchEngine:
        return self._search_engine

    @property
    def experiment_engine(self) -> ExperimentEngine:
        return self._experiment_engine

    @property
    def alert_engine(self) -> AlertEngine:
        return self._alert_engine
