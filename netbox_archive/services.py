from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time
from typing import Any, cast
from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.utils.functional import Promise
from django.utils import timezone
from extras.models import JournalEntry

from .models import ArchivedDeletion
from .state import pop_cached_journal_entries


def build_archive_record(*, event: dict[str, Any], content_type: ContentType) -> ArchivedDeletion:
    object_id = event["object_id"]
    data = make_json_safe(event.get("data") or {})
    snapshots = make_json_safe(event.get("snapshots") or {})
    deleted_object = event.get("object")
    request = event.get("request")
    user = event.get("user")

    return ArchivedDeletion(
        deleted_at=timezone.now(),
        object_type=content_type,
        object_id=str(object_id),
        object_repr=str(event.get("object_repr") or data.get("display") or str(object_id)),
        request_id=getattr(request, "id", None) or event.get("request_id"),
        username=getattr(user, "username", None) or event.get("username") or "",
        user_id=getattr(user, "pk", None),
        changelog_message=_extract_message(event=event, snapshots=snapshots),
        source="event_pipeline",
        data=data,
        snapshots=snapshots,
        journal_entries=get_serialized_journal_entries(
            deleted_object=deleted_object,
            content_type=content_type,
            object_id=object_id,
        ),
    )


def get_serialized_journal_entries(
    *,
    deleted_object: Any,
    content_type: ContentType,
    object_id: int | str,
) -> list[dict[str, Any]]:
    serialized_entries = getattr(deleted_object, "_netbox_archive_journal_entries", None)
    if serialized_entries is not None:
        return cast(list[dict[str, Any]], make_json_safe(list(serialized_entries)))

    serialized_entries = pop_cached_journal_entries(
        app_label=content_type.app_label,
        model=content_type.model,
        object_id=object_id,
    )
    if serialized_entries is not None:
        return cast(list[dict[str, Any]], make_json_safe(serialized_entries))

    entries = JournalEntry.objects.filter(
        assigned_object_type=content_type,
        assigned_object_id=object_id,
    ).select_related("created_by")
    return cast(list[dict[str, Any]], make_json_safe(serialize_journal_entries(entries)))


def serialize_journal_entries(entries: Iterable[JournalEntry]) -> list[dict[str, Any]]:
    entries = list(entries)

    return [
        {
            "id": entry.pk,
            "created": entry.created.isoformat() if entry.created else None,
            "created_by_id": entry.created_by_id,
            "created_by_username": getattr(entry.created_by, "username", None),
            "kind": entry.kind,
            "comments": entry.comments,
            "tags": list(entry.tags.names()),
        }
        for entry in entries
    ]


def _extract_message(*, event: dict[str, Any], snapshots: dict[str, Any]) -> str:
    if message := event.get("message"):
        return str(message)

    prechange = snapshots.get("prechange") if isinstance(snapshots, dict) else None
    if isinstance(prechange, dict):
        message = prechange.get("_changelog_message")
        if message:
            return str(message)

    return ""


def make_json_safe(value: Any) -> Any:
    if value is None or isinstance(value, bool | int | float | str):
        return value

    if isinstance(value, Promise):
        return str(value)

    if isinstance(value, UUID):
        return str(value)

    if isinstance(value, datetime | date | time):
        return value.isoformat()

    if isinstance(value, dict):
        return {str(key): make_json_safe(item) for key, item in value.items()}

    if isinstance(value, list | tuple | set):
        return [make_json_safe(item) for item in value]

    return str(value)
