# packages/synapse-sdk/src/synapse/core/jobs/sweep.py
"""Job sweep — detect stale RUNNING jobs and re-enqueue."""
from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from .models import JobDef, JobStatus

logger = logging.getLogger(__name__)


def find_stale_jobs(
    jobs: dict[str, JobDef],
    heartbeat_timeout: timedelta = timedelta(minutes=5),
) -> list[JobDef]:
    """Find jobs that are RUNNING but haven't heartbeated recently."""
    now = datetime.now(UTC)
    stale = []
    for job in jobs.values():
        if job.status != JobStatus.RUNNING:
            continue
        if job.heartbeat_at and (now - job.heartbeat_at) > heartbeat_timeout:
            stale.append(job)
        elif job.started_at and not job.heartbeat_at and (now - job.started_at) > heartbeat_timeout:
            stale.append(job)
    return stale
