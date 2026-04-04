from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from .models import ArchivedDeletion

logger = logging.getLogger("netbox_archive.events")


@dataclass(frozen=True)
class RetentionCleanupResult:
    retention_days: int | None
    cutoff: datetime | None
    expired_records: int
    marked_records: int
    pending_records: int
    held_records: int
    dry_run: bool = False
    # True when global retention_days was unset: only rows with non-null retention_until past due were evaluated.
    uses_per_record_retention_until: bool = False


def is_retention_prune_configured() -> bool:
    """
    True when automated prune has a policy: global ``retention_days`` and/or ``retention_class_days`` mapping.

    Used to decide whether a recurring cleanup job may be scheduled. Rows can still carry ``retention_until``
    from older config; operators may run ``prune_archived_deletions`` manually in that case.
    """

    return get_retention_days() is not None or bool(get_retention_class_days())


def prune_archived_deletions(
    *,
    retention_days: int | None = None,
    now: datetime | None = None,
    dry_run: bool = False,
) -> RetentionCleanupResult:
    current_time = now or timezone.now()

    if retention_days is not None:
        override = normalize_nonnegative_int(
            retention_days,
            setting_name="retention_days",
            log_invalid=False,
        )
        if override is not None:
            return _prune_with_global_cutoff(
                override, current_time, dry_run, uses_per_record_retention_until=False
            )

    configured_global = get_retention_days()
    if configured_global is not None:
        return _prune_with_global_cutoff(
            configured_global, current_time, dry_run, uses_per_record_retention_until=False
        )

    return _prune_retention_until_only(current_time, dry_run)


def _prune_with_global_cutoff(
    retention_days: int,
    current_time: datetime,
    dry_run: bool,
    *,
    uses_per_record_retention_until: bool,
) -> RetentionCleanupResult:
    cutoff = current_time - timedelta(days=retention_days)
    held_records = ArchivedDeletion.objects.filter(legal_hold=True).count()
    expired_records = ArchivedDeletion.objects.filter(
        legal_hold=False,
        retention_disposition=ArchivedDeletion.RetentionDisposition.ACTIVE,
    ).filter(
        Q(retention_until__lt=current_time) | Q(retention_until__isnull=True, deleted_at__lt=cutoff)
    )
    expired_count = expired_records.count()
    pending_records = ArchivedDeletion.objects.filter(
        retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL
    ).count()
    if dry_run or not expired_count:
        return RetentionCleanupResult(
            retention_days=retention_days,
            cutoff=cutoff,
            expired_records=expired_count,
            marked_records=0 if dry_run else expired_count,
            pending_records=pending_records,
            held_records=held_records,
            dry_run=dry_run,
            uses_per_record_retention_until=uses_per_record_retention_until,
        )

    marked_count = expired_records.update(
        retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
        disposal_eligible_at=current_time,
    )
    return RetentionCleanupResult(
        retention_days=retention_days,
        cutoff=cutoff,
        expired_records=expired_count,
        marked_records=marked_count,
        pending_records=pending_records + marked_count,
        held_records=held_records,
        dry_run=dry_run,
        uses_per_record_retention_until=uses_per_record_retention_until,
    )


def _prune_retention_until_only(
    current_time: datetime,
    dry_run: bool,
) -> RetentionCleanupResult:
    held_records = ArchivedDeletion.objects.filter(legal_hold=True).count()
    expired_records = ArchivedDeletion.objects.filter(
        legal_hold=False,
        retention_disposition=ArchivedDeletion.RetentionDisposition.ACTIVE,
        retention_until__isnull=False,
        retention_until__lt=current_time,
    )
    expired_count = expired_records.count()
    pending_records = ArchivedDeletion.objects.filter(
        retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL
    ).count()
    if dry_run or not expired_count:
        return RetentionCleanupResult(
            retention_days=None,
            cutoff=None,
            expired_records=expired_count,
            marked_records=0 if dry_run else expired_count,
            pending_records=pending_records,
            held_records=held_records,
            dry_run=dry_run,
            uses_per_record_retention_until=True,
        )

    marked_count = expired_records.update(
        retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
        disposal_eligible_at=current_time,
    )
    return RetentionCleanupResult(
        retention_days=None,
        cutoff=None,
        expired_records=expired_count,
        marked_records=marked_count,
        pending_records=pending_records + marked_count,
        held_records=held_records,
        dry_run=dry_run,
        uses_per_record_retention_until=True,
    )


def get_retention_days() -> int | None:
    plugin_config = getattr(settings, "PLUGINS_CONFIG", {}).get("netbox_archive", {})
    return normalize_nonnegative_int(
        plugin_config.get("retention_days"), setting_name="retention_days"
    )


def get_retention_class_days() -> dict[str, int | None]:
    plugin_config = getattr(settings, "PLUGINS_CONFIG", {}).get("netbox_archive", {})
    raw_mapping = plugin_config.get("retention_class_days")
    if raw_mapping is None:
        return {}
    if not isinstance(raw_mapping, dict):
        logger.warning("Ignoring invalid retention_class_days setting: %r", raw_mapping)
        return {}

    normalized_mapping: dict[str, int | None] = {}
    for retention_class, retention_days in raw_mapping.items():
        if not isinstance(retention_class, str):
            logger.warning("Ignoring invalid retention class key: %r", retention_class)
            continue
        normalized_mapping[retention_class] = normalize_nonnegative_int(
            retention_days,
            setting_name=f"retention_class_days[{retention_class}]",
        )
    return normalized_mapping


def get_retention_days_for_class(retention_class: str) -> int | None:
    class_days = get_retention_class_days().get(retention_class)
    if class_days is not None:
        return class_days
    return get_retention_days()


def get_retention_until(*, deleted_at: datetime, retention_class: str) -> datetime | None:
    retention_days = get_retention_days_for_class(retention_class)
    if retention_days is None:
        return None
    return deleted_at + timedelta(days=retention_days)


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
