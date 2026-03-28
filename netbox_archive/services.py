from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time
from typing import Any, cast
from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.functional import Promise
from extras.models import JournalEntry

from .models import EVENT_OCCURRED_AT_NOT_FOR_REVIEW
from .models import ArchivedDeletion
from .plugin_config import is_archive_journal_entries_enabled
from .retention import get_retention_until
from .state import pop_cached_journal_entries


def build_archive_record(*, event: dict[str, Any], content_type: ContentType) -> ArchivedDeletion:
    object_id = event["object_id"]
    data = make_json_safe(event.get("data") or {})
    snapshots = make_json_safe(event.get("snapshots") or {})
    deleted_object = event.get("object")
    request = event.get("request")
    user = event.get("user")
    retention_class = _extract_retention_class(event)
    deleted_at = timezone.now()
    raw_event_occurred_at = _extract_event_occurred_at(event)
    event_occurred_at = (
        raw_event_occurred_at
        if raw_event_occurred_at is not None
        else EVENT_OCCURRED_AT_NOT_FOR_REVIEW
    )

    return ArchivedDeletion(
        deleted_at=deleted_at,
        object_type=content_type,
        object_id=str(object_id),
        object_repr=str(event.get("object_repr") or data.get("display") or str(object_id)),
        request_id=getattr(request, "id", None) or event.get("request_id"),
        username=getattr(user, "username", None) or event.get("username") or "",
        user_id=getattr(user, "pk", None),
        actor_display_name=_extract_actor_display_name(user=user, event=event),
        request_path=_extract_request_path(request=request, event=event),
        request_method=_extract_request_method(request=request, event=event),
        source_ip=_extract_source_ip(request=request, event=event),
        event_occurred_at=event_occurred_at,
        event_occurred_at_status=(
            ArchivedDeletion.ProvenanceAvailability.PRESENT
            if raw_event_occurred_at is not None
            else ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE
        ),
        change_reference=_extract_change_reference(event=event, data=data, snapshots=snapshots),
        changelog_message=_extract_message(event=event, snapshots=snapshots),
        source="event_pipeline",
        data=data,
        snapshots=snapshots,
        retention_class=retention_class,
        retention_until=get_retention_until(
            deleted_at=deleted_at,
            retention_class=retention_class,
        ),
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
    if not is_archive_journal_entries_enabled():
        return []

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


def _extract_retention_class(event: dict[str, Any]) -> str:
    retention_class = event.get("retention_class")
    if isinstance(retention_class, str) and retention_class:
        return retention_class
    return ArchivedDeletion.RetentionClass.OPERATIONAL


def _extract_actor_display_name(*, user: Any, event: dict[str, Any]) -> str:
    if user is not None:
        get_full_name = getattr(user, "get_full_name", None)
        if callable(get_full_name):
            full_name = str(get_full_name() or "").strip()
            if full_name:
                return full_name
    for key in ("user_display_name", "actor_display_name", "full_name", "username"):
        value = event.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE


def _extract_request_path(*, request: Any, event: dict[str, Any]) -> str:
    get_full_path = getattr(request, "get_full_path", None)
    if callable(get_full_path):
        path = str(get_full_path() or "").strip()
        if path:
            return path
    for attribute in ("path", "path_info"):
        value = getattr(request, attribute, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    for key in ("request_path", "path"):
        value = event.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE


def _extract_request_method(*, request: Any, event: dict[str, Any]) -> str:
    value = getattr(request, "method", None) or event.get("request_method") or event.get("method")
    if isinstance(value, str) and value.strip():
        return value.strip().upper()
    return ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE


def _extract_source_ip(*, request: Any, event: dict[str, Any]) -> str:
    request_meta = getattr(request, "META", None)
    if isinstance(request_meta, dict):
        forwarded_for = request_meta.get("HTTP_X_FORWARDED_FOR")
        if isinstance(forwarded_for, str) and forwarded_for.strip():
            return forwarded_for.split(",", maxsplit=1)[0].strip()
        remote_addr = request_meta.get("REMOTE_ADDR")
        if isinstance(remote_addr, str) and remote_addr.strip():
            return remote_addr.strip()
    for key in ("source_ip", "remote_addr", "client_ip"):
        value = event.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE


def _extract_event_occurred_at(event: dict[str, Any]) -> datetime | None:
    for key in ("event_occurred_at", "occurred_at", "timestamp", "created"):
        value = event.get(key)
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            parsed = parse_datetime(value)
            if parsed is not None:
                return parsed
    return None


def _extract_change_reference(
    *,
    event: dict[str, Any],
    data: dict[str, Any],
    snapshots: dict[str, Any],
) -> str:
    candidate_keys = ("change_reference", "ticket", "ticket_id", "change_ticket", "change_id")
    for key in candidate_keys:
        value = event.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    for source in (data, snapshots.get("prechange") if isinstance(snapshots, dict) else None):
        if not isinstance(source, dict):
            continue
        for key in ("_change_reference", "change_reference", "ticket", "ticket_id"):
            value = source.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE
