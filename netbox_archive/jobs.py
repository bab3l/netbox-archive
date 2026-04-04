from __future__ import annotations

from datetime import timedelta
from typing import Any

from core.choices import JobStatusChoices
from django.utils import timezone
from netbox.jobs import JobRunner

from .retention import (
    get_retention_cleanup_job_interval_minutes,
    is_retention_prune_configured,
    prune_archived_deletions,
)


class ArchiveRetentionCleanupJob(JobRunner):
    class Meta:
        name = "Archive retention cleanup"

    def run(self, *args: Any, **kwargs: Any) -> None:
        prune_archived_deletions()


def schedule_retention_cleanup_job() -> Any | None:
    interval_minutes = get_retention_cleanup_job_interval_minutes()
    if interval_minutes is None or not is_retention_prune_configured():
        return None

    existing_job = (
        ArchiveRetentionCleanupJob.get_jobs()
        .filter(status__in=JobStatusChoices.ENQUEUED_STATE_CHOICES)
        .first()
    )
    if existing_job:
        if existing_job.interval == interval_minutes:
            return existing_job
        existing_job.delete()

    return ArchiveRetentionCleanupJob.enqueue(
        name=ArchiveRetentionCleanupJob.name,
        schedule_at=timezone.now() + timedelta(minutes=interval_minutes),
        interval=interval_minutes,
    )
