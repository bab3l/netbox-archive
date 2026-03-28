from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.utils import timezone

from .models import ArchivedDeletion
from .models import ArchivedDeletionLegalHoldAction


@dataclass(frozen=True)
class LegalHoldResult:
    action: str
    updated_records: int


def set_archived_deletion_legal_hold(
    *,
    record_pks: list[int],
    legal_hold: bool,
    actor: str,
    reason: str,
    now: datetime | None = None,
) -> LegalHoldResult:
    action = (
        ArchivedDeletionLegalHoldAction.Action.APPLIED
        if legal_hold
        else ArchivedDeletionLegalHoldAction.Action.RELEASED
    )
    current_time = now or timezone.now()
    archived_deletions = list(
        ArchivedDeletion.objects.filter(pk__in=record_pks)
        .select_related("object_type")
        .order_by("pk")
    )
    if not archived_deletions:
        return LegalHoldResult(action=action, updated_records=0)

    ArchivedDeletion.objects.filter(pk__in=[archived.pk for archived in archived_deletions]).update(
        legal_hold=legal_hold,
        legal_hold_reason=reason if legal_hold else "",
    )
    ArchivedDeletionLegalHoldAction.objects.bulk_create(
        [
            ArchivedDeletionLegalHoldAction(
                occurred_at=current_time,
                archived_deletion_pk=archived_deletion.pk,
                object_type=archived_deletion.object_type,
                object_type_label=(
                    f"{archived_deletion.object_type.app_label}."
                    f"{archived_deletion.object_type.model}"
                ),
                object_id=archived_deletion.object_id,
                object_repr=archived_deletion.object_repr,
                action=action,
                actor=actor,
                reason=reason,
                legal_hold=legal_hold,
            )
            for archived_deletion in archived_deletions
        ]
    )
    return LegalHoldResult(action=action, updated_records=len(archived_deletions))
