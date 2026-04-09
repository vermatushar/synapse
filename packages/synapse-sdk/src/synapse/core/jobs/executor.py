# packages/synapse-sdk/src/synapse/core/jobs/executor.py
"""Durable job executor — in-memory implementation for embedded mode."""
from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Callable

from ulid import ULID

from .models import JobDef, JobStatus, RetryPolicy

logger = logging.getLogger(__name__)

DEFAULT_RETRY_POLICY = RetryPolicy()


class JobContext:
    """Passed to job handlers. Enables heartbeating and child job creation."""

    def __init__(self, job: JobDef, executor: JobExecutor) -> None:
        self._job = job
        self._executor = executor

    async def heartbeat(self) -> None:
        """Signal that the job is still alive."""
        self._job.heartbeat_at = datetime.now(UTC)

    async def enqueue_child(
        self,
        queue: str,
        handler: str,
        payload: dict[str, Any],
        retry_policy: RetryPolicy | None = None,
    ) -> str:
        """Create a child job."""
        return await self._executor.enqueue(
            queue=queue,
            handler=handler,
            payload=payload,
            retry_policy=retry_policy,
            parent_job_id=self._job.id,
        )


class JobExecutor:
    """In-memory job executor with Temporal-like semantics."""

    def __init__(self, concurrency: int = 10) -> None:
        self._handlers: dict[str, Callable] = {}
        self._jobs: dict[str, JobDef] = {}
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._semaphore = asyncio.Semaphore(concurrency)
        self._running = False

    def register(self, handler_path: str, fn: Callable) -> None:
        self._handlers[handler_path] = fn

    async def enqueue(
        self,
        queue: str,
        handler: str,
        payload: dict[str, Any],
        retry_policy: RetryPolicy | None = None,
        parent_job_id: str | None = None,
    ) -> str:
        job_id = str(ULID())
        job = JobDef(
            id=job_id,
            queue=queue,
            handler=handler,
            payload=payload,
            retry_policy=retry_policy or DEFAULT_RETRY_POLICY,
            status=JobStatus.PENDING,
            parent_job_id=parent_job_id,
        )
        self._jobs[job_id] = job
        await self._queue.put(job_id)
        return job_id

    def get_job(self, job_id: str) -> JobDef | None:
        return self._jobs.get(job_id)

    async def process_one(self) -> bool:
        try:
            job_id = self._queue.get_nowait()
        except asyncio.QueueEmpty:
            return False
        job = self._jobs.get(job_id)
        if not job:
            return False
        if job.next_retry_at and datetime.now(UTC) < job.next_retry_at:
            await self._queue.put(job_id)
            return False
        await self._execute(job)
        return True

    async def _execute(self, job: JobDef) -> None:
        handler = self._handlers.get(job.handler)
        if not handler:
            logger.error("No handler registered for %s", job.handler)
            job.status = JobStatus.DEAD
            job.last_error = f"No handler registered: {job.handler}"
            return
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(UTC)
        job.attempt += 1
        ctx = JobContext(job=job, executor=self)
        try:
            await handler(job.payload, ctx)
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now(UTC)
        except Exception as e:
            is_non_retryable = any(
                isinstance(e, err_type) for err_type in job.retry_policy.non_retryable_errors
            )
            if is_non_retryable or job.attempt >= job.retry_policy.max_attempts:
                job.status = JobStatus.DEAD
                job.last_error = str(e)
                job.completed_at = datetime.now(UTC)
                logger.warning("Job %s dead after %d attempts: %s", job.id, job.attempt, e)
            else:
                delay_ms = job.retry_policy.compute_delay_ms(job.attempt - 1)
                job.status = JobStatus.PENDING
                job.last_error = str(e)
                job.next_retry_at = datetime.now(UTC) + timedelta(milliseconds=delay_ms)
                await self._queue.put(job.id)
                logger.info("Job %s attempt %d failed, retrying in %dms: %s", job.id, job.attempt, delay_ms, e)

    async def start(self) -> None:
        self._running = True
        asyncio.create_task(self._process_loop())

    async def stop(self) -> None:
        self._running = False

    async def _process_loop(self) -> None:
        while self._running:
            async with self._semaphore:
                processed = await self.process_one()
            if not processed:
                await asyncio.sleep(0.1)
