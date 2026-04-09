# packages/synapse-sdk/tests/core/test_jobs.py
"""Tests for synapse.core.jobs — durable job executor."""
import asyncio
from datetime import datetime, timedelta

import pytest


def test_retry_policy_defaults():
    from synapse.core.jobs.models import RetryPolicy
    rp = RetryPolicy()
    assert rp.max_attempts == 3
    assert rp.initial_interval_ms == 1000
    assert rp.backoff_coefficient == 2.0
    assert rp.max_interval_ms == 60_000
    assert rp.timeout_ms == 300_000
    assert rp.non_retryable_errors == []


def test_retry_policy_custom():
    from synapse.core.jobs.models import RetryPolicy
    rp = RetryPolicy(max_attempts=5, initial_interval_ms=2000, non_retryable_errors=[ValueError])
    assert rp.max_attempts == 5
    assert ValueError in rp.non_retryable_errors


def test_job_status_values():
    from synapse.core.jobs.models import JobStatus
    assert JobStatus.PENDING == "pending"
    assert JobStatus.RUNNING == "running"
    assert JobStatus.COMPLETED == "completed"
    assert JobStatus.FAILED == "failed"
    assert JobStatus.DEAD == "dead"


def test_job_def_creation():
    from synapse.core.jobs.models import JobDef, JobStatus, RetryPolicy
    job = JobDef(
        id="01JRZ000000000000000000000",
        queue="signals",
        handler="synapse.monitor.signals.engine:evaluate_run",
        payload={"run_id": "run_123"},
        retry_policy=RetryPolicy(),
        status=JobStatus.PENDING,
    )
    assert job.queue == "signals"
    assert job.status == JobStatus.PENDING
    assert job.attempt == 0
    assert job.last_error is None


def test_retry_policy_compute_delay():
    from synapse.core.jobs.models import RetryPolicy
    rp = RetryPolicy(initial_interval_ms=1000, backoff_coefficient=2.0, max_interval_ms=10_000)
    assert rp.compute_delay_ms(attempt=0) == 1000
    assert rp.compute_delay_ms(attempt=1) == 2000
    assert rp.compute_delay_ms(attempt=2) == 4000
    assert rp.compute_delay_ms(attempt=3) == 8000
    assert rp.compute_delay_ms(attempt=4) == 10_000  # capped


async def test_job_executor_register_and_enqueue():
    from synapse.core.jobs.executor import JobExecutor
    from synapse.core.jobs.models import JobStatus
    executor = JobExecutor()
    executed = []
    async def my_handler(payload: dict, ctx):
        executed.append(payload)
    executor.register("test:handler", my_handler)
    job_id = await executor.enqueue(queue="test", handler="test:handler", payload={"key": "value"})
    assert job_id is not None
    await executor.process_one()
    assert len(executed) == 1
    assert executed[0] == {"key": "value"}
    job = executor.get_job(job_id)
    assert job.status == JobStatus.COMPLETED


async def test_job_executor_retry_on_failure():
    from synapse.core.jobs.executor import JobExecutor
    from synapse.core.jobs.models import RetryPolicy, JobStatus
    executor = JobExecutor()
    attempts = []
    async def failing_handler(payload: dict, ctx):
        attempts.append(1)
        if len(attempts) < 3:
            raise RuntimeError("transient error")
    executor.register("test:fail", failing_handler)
    job_id = await executor.enqueue(
        queue="test",
        handler="test:fail",
        payload={},
        retry_policy=RetryPolicy(max_attempts=5, initial_interval_ms=0),
    )
    for _ in range(5):
        await executor.process_one()
    job = executor.get_job(job_id)
    assert job.status == JobStatus.COMPLETED
    assert len(attempts) == 3


async def test_job_executor_dead_letter_after_max_attempts():
    from synapse.core.jobs.executor import JobExecutor
    from synapse.core.jobs.models import RetryPolicy, JobStatus
    executor = JobExecutor()
    async def always_fails(payload: dict, ctx):
        raise RuntimeError("permanent error")
    executor.register("test:dead", always_fails)
    job_id = await executor.enqueue(
        queue="test",
        handler="test:dead",
        payload={},
        retry_policy=RetryPolicy(max_attempts=2, initial_interval_ms=0),
    )
    for _ in range(3):
        await executor.process_one()
    job = executor.get_job(job_id)
    assert job.status == JobStatus.DEAD
    assert job.last_error == "permanent error"


async def test_job_executor_non_retryable_error():
    from synapse.core.jobs.executor import JobExecutor
    from synapse.core.jobs.models import RetryPolicy, JobStatus
    executor = JobExecutor()
    async def raises_value_error(payload: dict, ctx):
        raise ValueError("bad input")
    executor.register("test:noretry", raises_value_error)
    job_id = await executor.enqueue(
        queue="test",
        handler="test:noretry",
        payload={},
        retry_policy=RetryPolicy(max_attempts=5, initial_interval_ms=0, non_retryable_errors=[ValueError]),
    )
    await executor.process_one()
    job = executor.get_job(job_id)
    assert job.status == JobStatus.DEAD
    assert "bad input" in job.last_error


async def test_job_context_heartbeat():
    from synapse.core.jobs.executor import JobExecutor
    executor = JobExecutor()
    heartbeat_count = 0
    async def heartbeating_handler(payload: dict, ctx):
        nonlocal heartbeat_count
        for _ in range(3):
            await ctx.heartbeat()
            heartbeat_count += 1
    executor.register("test:hb", heartbeating_handler)
    job_id = await executor.enqueue(queue="test", handler="test:hb", payload={})
    await executor.process_one()
    assert heartbeat_count == 3
    job = executor.get_job(job_id)
    assert job.heartbeat_at is not None
