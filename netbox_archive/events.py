from __future__ import annotations

import logging
from typing import Any, cast
from uuid import UUID

from core.events import OBJECT_DELETED
from django.contrib.contenttypes.models import ContentType
from django.conf import settings
from django.utils import timezone

from .models import ArchiveCaptureFailure, ArchivedDeletion, ArchiveObservedEvent
from .plugin_config import is_archive_delete_events_enabled
from .retention import prune_archived_deletions
from .services import build_archive_record
from .services import make_json_safe
from .state import clear_journal_snapshot_cache

logger = logging.getLogger("netbox_archive.events")


def process_events(events: list[dict[str, Any]]) -> None:
    """
    Consume NetBox's queued events and persist an archive record for delete events.

    This handler is appended to NetBox's EVENTS_PIPELINE via PluginConfig.
    """
    try:
        prune_archived_deletions()

        for event in events:
            if event.get("event_type") != OBJECT_DELETED:
                continue

            if not is_archive_delete_events_enabled():
                continue

            _record_observed_event(event)

            object_type = event.get("object_type")
            object_id = event.get("object_id")
            if object_type is None or object_id is None:
                logger.warning("Skipping delete event with incomplete object identity: %s", event)
                _record_capture_failure(
                    event=event,
                    failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
                    failure_message="Delete event did not include both object_type and object_id.",
                )
                continue

            content_type = _coerce_content_type(object_type)
            if content_type is None:
                logger.warning(
                    "Skipping delete event with unsupported object_type payload: %s", object_type
                )
                _record_capture_failure(
                    event=event,
                    failure_reason=ArchiveCaptureFailure.FailureReason.UNSUPPORTED_OBJECT_TYPE,
                    failure_message="Delete event object_type could not be resolved to ContentType.",
                )
                continue

            if ArchivedDeletion.objects.filter(
                object_type=content_type,
                object_id=str(object_id),
                request_id=event.get("request_id") or None,
            ).exists():
                _resolve_capture_failures(
                    content_type=content_type,
                    object_id=object_id,
                    request_id=event.get("request_id") or None,
                )
                continue

            try:
                archive = build_archive_record(event=event, content_type=content_type)
                archive.save()
            except Exception as exc:
                logger.exception("Failed to persist archived deletion for event: %s", event)
                _record_capture_failure(
                    event=event,
                    failure_reason=ArchiveCaptureFailure.FailureReason.ARCHIVE_PERSIST_FAILED,
                    failure_message=str(exc),
                    content_type=content_type,
                )
                continue

            _resolve_capture_failures(
                content_type=content_type,
                object_id=object_id,
                request_id=event.get("request_id") or None,
            )
    finally:
        clear_journal_snapshot_cache()


def _coerce_content_type(object_type: Any) -> ContentType | None:
    if isinstance(object_type, ContentType):
        return object_type

    app_label = getattr(object_type, "app_label", None)
    model = getattr(object_type, "model", None)
    if app_label and model:
        try:
            return ContentType.objects.get(app_label=app_label, model=model)
        except ContentType.DoesNotExist:
            return None

    return None


def _record_capture_failure(
    *,
    event: dict[str, Any],
    failure_reason: str,
    failure_message: str,
    content_type: ContentType | None = None,
) -> ArchiveCaptureFailure:
    request_id = _coerce_request_id(event)
    object_id = event.get("object_id")
    object_type = event.get("object_type")
    object_type_label = _describe_object_type(content_type or object_type)

    existing_failure = ArchiveCaptureFailure.objects.filter(
        resolved_at__isnull=True,
        event_type=str(event.get("event_type") or ""),
        object_type=content_type,
        object_type_label=object_type_label,
        object_id=str(object_id) if object_id is not None else "",
        request_id=request_id,
        failure_reason=failure_reason,
    ).first()
    if existing_failure is not None:
        ArchiveCaptureFailure.objects.filter(pk=existing_failure.pk).update(
            last_seen_at=timezone.now(),
            failure_message=failure_message,
            event_payload=make_json_safe(event),
            occurrences=existing_failure.occurrences + 1,
        )
        existing_failure.refresh_from_db()
        return cast(ArchiveCaptureFailure, existing_failure)

    return ArchiveCaptureFailure.objects.create(
        event_type=str(event.get("event_type") or ""),
        object_type=content_type,
        object_type_label=object_type_label,
        object_id=str(object_id) if object_id is not None else "",
        request_id=request_id,
        failure_reason=failure_reason,
        failure_message=failure_message,
        event_payload=make_json_safe(event),
    )


def _resolve_capture_failures(
    *,
    content_type: ContentType,
    object_id: int | str,
    request_id: UUID | None,
) -> int:
    return ArchiveCaptureFailure.objects.filter(
        resolved_at__isnull=True,
        object_type=content_type,
        object_id=str(object_id),
        request_id=request_id,
    ).update(resolved_at=timezone.now())


def _describe_object_type(object_type: Any) -> str:
    if isinstance(object_type, ContentType):
        return f"{object_type.app_label}.{object_type.model}"

    app_label = getattr(object_type, "app_label", None)
    model = getattr(object_type, "model", None)
    if app_label and model:
        return f"{app_label}.{model}"

    return str(object_type or "")


def _coerce_request_id(event: dict[str, Any]) -> UUID | None:
    request_id = event.get("request_id")
    if isinstance(request_id, UUID):
        return request_id
    return None


def _record_observed_event(event: dict[str, Any]) -> None:
    if not _get_debug_capture_delete_events_enabled():
        return

    ArchiveObservedEvent.objects.create(
        event_type=str(event.get("event_type") or ""),
        object_type_label=_describe_object_type(event.get("object_type")),
        object_id=str(event.get("object_id") or ""),
        request_id=_coerce_request_id(event),
        username=str(event.get("username") or getattr(event.get("user"), "username", "") or ""),
        payload_keys=sorted(str(key) for key in event.keys()),
        event_payload=make_json_safe(event),
    )

    max_records = _get_debug_capture_delete_events_max_records()
    if max_records is None:
        return

    stale_event_ids = list(
        ArchiveObservedEvent.objects.order_by("-observed_at", "-pk").values_list("pk", flat=True)[
            max_records:
        ]
    )
    if stale_event_ids:
        ArchiveObservedEvent.objects.filter(pk__in=stale_event_ids).delete()


def _get_debug_capture_delete_events_enabled() -> bool:
    plugin_config = getattr(settings, "PLUGINS_CONFIG", {}).get("netbox_archive", {})
    return bool(plugin_config.get("debug_capture_delete_events", False))


def _get_debug_capture_delete_events_max_records() -> int | None:
    plugin_config = getattr(settings, "PLUGINS_CONFIG", {}).get("netbox_archive", {})
    raw_value = plugin_config.get("debug_capture_delete_events_max_records")
    if raw_value is None:
        return 100
    try:
        normalized = int(raw_value)
    except (TypeError, ValueError):
        logger.warning(
            "Ignoring invalid debug_capture_delete_events_max_records setting: %r",
            raw_value,
        )
        return 100
    return max(normalized, 0)
