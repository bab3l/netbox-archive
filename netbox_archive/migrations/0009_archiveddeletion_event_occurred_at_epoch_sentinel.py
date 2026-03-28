# Backfill NULL event_occurred_at with UTC Unix epoch (not for audit-time review),
# recompute record_hash, then enforce non-null column default.

from __future__ import annotations

import datetime

from django.db import migrations, models

from netbox_archive.integrity import calculate_archived_deletion_hash

# Must match netbox_archive.models.EVENT_OCCURRED_AT_NOT_FOR_REVIEW (integrity hashing).
EVENT_OCCURRED_AT_NOT_FOR_REVIEW = datetime.datetime(1970, 1, 1, 0, 0, tzinfo=datetime.timezone.utc)


def _integrity_payload(archived, object_type, *, event_occurred_at_iso: str) -> dict:
    return {
        "archive_schema_version": archived.archive_schema_version,
        "hash_algorithm": archived.hash_algorithm,
        "deleted_at": archived.deleted_at.isoformat(),
        "captured_at": archived.captured_at.isoformat(),
        "object_type": {
            "app_label": object_type.app_label,
            "model": object_type.model,
        },
        "object_id": archived.object_id,
        "object_repr": archived.object_repr,
        "request_id": str(archived.request_id) if archived.request_id else None,
        "username": archived.username,
        "user_id": archived.user_id,
        "actor_display_name": archived.actor_display_name,
        "request_path": archived.request_path,
        "request_method": archived.request_method,
        "source_ip": archived.source_ip,
        "event_occurred_at": event_occurred_at_iso,
        "event_occurred_at_status": archived.event_occurred_at_status,
        "change_reference": archived.change_reference,
        "changelog_message": archived.changelog_message,
        "source": archived.source,
        "data": archived.data,
        "snapshots": archived.snapshots,
        "journal_entries": archived.journal_entries,
    }


def forwards(apps, schema_editor):
    ArchivedDeletion = apps.get_model("netbox_archive", "ArchivedDeletion")
    qs = (
        ArchivedDeletion.objects.filter(event_occurred_at__isnull=True)
        .select_related("object_type")
        .order_by("pk")
    )
    epoch_iso = EVENT_OCCURRED_AT_NOT_FOR_REVIEW.isoformat()
    for archived in qs.iterator():
        payload = _integrity_payload(
            archived,
            archived.object_type,
            event_occurred_at_iso=epoch_iso,
        )
        new_hash = calculate_archived_deletion_hash(payload)
        ArchivedDeletion.objects.filter(pk=archived.pk).update(
            event_occurred_at=EVENT_OCCURRED_AT_NOT_FOR_REVIEW,
            record_hash=new_hash,
        )


def backwards_noop(apps, schema_editor):
    """Irreversible: restoring NULL would break integrity hashes again."""


class Migration(migrations.Migration):
    dependencies = [
        ("netbox_archive", "0008_archiveobservedevent"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards_noop),
        migrations.AlterField(
            model_name="archiveddeletion",
            name="event_occurred_at",
            field=models.DateTimeField(
                db_index=True,
                default=EVENT_OCCURRED_AT_NOT_FOR_REVIEW,
            ),
        ),
    ]
