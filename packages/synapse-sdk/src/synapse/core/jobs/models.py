# packages/synapse-sdk/src/synapse/core/jobs/models.py
"""Job data models."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    DEAD = "dead"


@dataclass
class RetryPolicy:
    max_attempts: int = 3
    initial_interval_ms: int = 1000
    backoff_coefficient: float = 2.0
    max_interval_ms: int = 60_000
    non_retryable_errors: list[type[Exception]] = field(default_factory=list)
    timeout_ms: int = 300_000

    def compute_delay_ms(self, attempt: int) -> int:
        delay = self.initial_interval_ms * (self.backoff_coefficient ** attempt)
        return int(min(delay, self.max_interval_ms))


@dataclass
class JobDef:
    id: str
    queue: str
    handler: str
    payload: dict[str, Any]
    retry_policy: RetryPolicy
    status: JobStatus = JobStatus.PENDING
    attempt: int = 0
    last_error: str | None = None
    next_retry_at: datetime | None = None
    heartbeat_at: datetime | None = None
    heartbeat_timeout_ms: int = 60_000
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
    completed_at: datetime | None = None
    parent_job_id: str | None = None
