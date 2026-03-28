from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.db import DEFAULT_DB_ALIAS, transaction
from django.utils import timezone

from .models import ArchivedDeletion
from .models import ArchivedDeletionDisposal


@dataclass(frozen=True)
class DisposalResult:
    candidate_records: int
    disposed_records: int
    skipped_held_records: int
    dry_run: bool = False


def dispose_archived_deletions(
    *,
    record_pks: list[int] | None = None,
    all_pending: bool = False,
    approved_by: str,
    disposal_reason: str,
    disposed_by: str,
    now: datetime | None = None,
    dry_run: bool = False,
) -> DisposalResult:
    normalized_approved_by = approved_by.strip()
    normalized_disposed_by = disposed_by.strip()
    if not normalized_approved_by:
        raise ValueError("approved_by is required")
    if not normalized_disposed_by:
        raise ValueError("disposed_by is required")
    if normalized_approved_by == normalized_disposed_by:
        raise ValueError("approved_by and disposed_by must be different users")

    base_queryset = ArchivedDeletion.objects.filter(
        retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL
    )
    if record_pks:
        base_queryset = base_queryset.filter(pk__in=record_pks)
    elif not all_pending:
        return DisposalResult(
            candidate_records=0,
            disposed_records=0,
            skipped_held_records=0,
            dry_run=dry_run,
        )

    held_records = base_queryset.filter(legal_hold=True).count()
    candidates = list(
        base_queryset.filter(legal_hold=False).select_related("object_type").order_by("pk")
    )
    if dry_run or not candidates:
        return DisposalResult(
            candidate_records=len(candidates),
            disposed_records=0,
            skipped_held_records=held_records,
            dry_run=dry_run,
        )

    approved_at = now or timezone.now()

    with transaction.atomic():
        archived_ids = [archived_deletion.pk for archived_deletion in candidates]
        ArchivedDeletion.objects.filter(pk__in=archived_ids).update(
            disposal_approved_at=approved_at,
            disposal_approved_by=normalized_approved_by,
            disposal_reason=disposal_reason,
        )
        ArchivedDeletionDisposal.objects.bulk_create(
            [
                ArchivedDeletionDisposal(
                    disposed_at=approved_at,
                    archived_deletion_pk=archived_deletion.pk,
                    object_type=archived_deletion.object_type,
                    object_type_label=(
                        f"{archived_deletion.object_type.app_label}."
                        f"{archived_deletion.object_type.model}"
                    ),
                    object_id=archived_deletion.object_id,
                    object_repr=archived_deletion.object_repr,
                    request_id=archived_deletion.request_id,
                    username=archived_deletion.username,
                    user_id=archived_deletion.user_id,
                    source=archived_deletion.source,
                    retention_class=archived_deletion.retention_class,
                    retention_until=archived_deletion.retention_until,
                    disposal_eligible_at=archived_deletion.disposal_eligible_at,
                    disposal_approved_at=approved_at,
                    disposal_approved_by=normalized_approved_by,
                    disposed_by=normalized_disposed_by,
                    disposal_reason=disposal_reason,
                    record_hash=archived_deletion.record_hash,
                )
                for archived_deletion in candidates
            ]
        )
        disposed_count = ArchivedDeletion.objects.filter(pk__in=archived_ids)._raw_delete(
            using=DEFAULT_DB_ALIAS
        )

    return DisposalResult(
        candidate_records=len(candidates),
        disposed_records=disposed_count,
        skipped_held_records=held_records,
        dry_run=dry_run,
    )
