from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.db import DEFAULT_DB_ALIAS
from django.utils import timezone

from .models import ArchivedDeletion

logger = logging.getLogger("netbox_archive.events")


@dataclass(frozen=True)
class RetentionCleanupResult:
    retention_days: int | None
    cutoff: datetime | None
    expired_records: int
    deleted_records: int
    dry_run: bool = False


def prune_archived_deletions(
    *,
    retention_days: int | None = None,
    now: datetime | None = None,
    dry_run: bool = False,
) -> RetentionCleanupResult:
    retention_days = (
        get_retention_days()
        if retention_days is None
        else normalize_nonnegative_int(
            retention_days,
            setting_name="retention_days",
            log_invalid=False,
        )
    )
    if retention_days is None:
        return RetentionCleanupResult(
            retention_days=None,
            cutoff=None,
            expired_records=0,
            deleted_records=0,
            dry_run=dry_run,
        )

    current_time = now or timezone.now()
    cutoff = current_time - timedelta(days=retention_days)
    expired_records = ArchivedDeletion.objects.filter(deleted_at__lt=cutoff)
    expired_count = expired_records.count()
    if dry_run or not expired_count:
        return RetentionCleanupResult(
            retention_days=retention_days,
            cutoff=cutoff,
            expired_records=expired_count,
            deleted_records=0 if dry_run else expired_count,
            dry_run=dry_run,
        )

    deleted_count = expired_records._raw_delete(using=DEFAULT_DB_ALIAS)
    return RetentionCleanupResult(
        retention_days=retention_days,
        cutoff=cutoff,
        expired_records=expired_count,
        deleted_records=deleted_count,
        dry_run=dry_run,
    )


def get_retention_days() -> int | None:
    plugin_config = getattr(settings, "PLUGINS_CONFIG", {}).get("netbox_archive", {})
    return normalize_nonnegative_int(
        plugin_config.get("retention_days"), setting_name="retention_days"
    )


def get_retention_cleanup_job_interval_minutes() -> int | None:
    plugin_config = getattr(settings, "PLUGINS_CONFIG", {}).get("netbox_archive", {})
    value = plugin_config.get("retention_cleanup_job_interval_minutes")
    normalized = normalize_nonnegative_int(
        value,
        setting_name="retention_cleanup_job_interval_minutes",
    )
    if normalized in (None, 0):
        return None
    return normalized


def normalize_nonnegative_int(
    value: object, *, setting_name: str, log_invalid: bool = True
) -> int | None:
    if value is None:
        return None

    if not isinstance(value, int | str | bytes | bytearray):
        if log_invalid:
            logger.warning("Ignoring invalid %s setting: %r", setting_name, value)
        return None

    try:
        normalized = int(value)
    except (TypeError, ValueError):
        if log_invalid:
            logger.warning("Ignoring invalid %s setting: %r", setting_name, value)
        return None

    return max(normalized, 0)
