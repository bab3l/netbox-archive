from __future__ import annotations

import logging
from typing import Any

from core.events import OBJECT_DELETED
from django.contrib.contenttypes.models import ContentType

from .models import ArchivedDeletion
from .retention import prune_archived_deletions
from .services import build_archive_record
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

            object_type = event.get("object_type")
            object_id = event.get("object_id")
            if object_type is None or object_id is None:
                logger.warning("Skipping delete event with incomplete object identity: %s", event)
                continue

            content_type = _coerce_content_type(object_type)
            if content_type is None:
                logger.warning(
                    "Skipping delete event with unsupported object_type payload: %s", object_type
                )
                continue

            if ArchivedDeletion.objects.filter(
                object_type=content_type,
                object_id=str(object_id),
                request_id=event.get("request_id") or None,
            ).exists():
                continue

            archive = build_archive_record(event=event, content_type=content_type)
            archive.save()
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
