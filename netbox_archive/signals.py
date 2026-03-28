from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar, cast

from django.db.models.signals import pre_delete
from django.dispatch import receiver

from .plugin_config import is_archive_delete_events_enabled, is_archive_journal_entries_enabled
from .services import serialize_journal_entries
from .state import cache_journal_entries


def _enqueue_netbox_delete_event(instance: object) -> None:
    """
    Mirror extras.events.enqueue_event for models NetBox excludes from the event_rules registry.

    Without this, deletes succeed but never reach EVENTS_PIPELINE (so the archive sees nothing).
    """
    from django.contrib.contenttypes.models import ContentType

    from core.events import OBJECT_DELETED
    from extras.events import get_snapshots, serialize_for_event
    from netbox.context import current_request, events_queue

    request = current_request.get()
    if request is None or instance.pk is None:
        return

    queue = events_queue.get()
    app_label = instance._meta.app_label
    model_name = instance._meta.model_name
    key = f"{app_label}.{model_name}:{instance.pk}"
    if key in queue:
        queue[key]["data"] = serialize_for_event(instance)
        queue[key]["snapshots"]["postchange"] = get_snapshots(instance, OBJECT_DELETED)[
            "postchange"
        ]
        queue[key]["event_type"] = OBJECT_DELETED
    else:
        queue[key] = {
            "object_type": ContentType.objects.get_for_model(instance),
            "object_id": instance.pk,
            "event_type": OBJECT_DELETED,
            "data": serialize_for_event(instance),
            "snapshots": get_snapshots(instance, OBJECT_DELETED),
            "username": request.user.username,
            "request_id": request.id,
        }
    events_queue.set(queue)


SignalHandler = TypeVar("SignalHandler", bound=Callable[..., Any])
typed_receiver: Callable[..., Callable[[SignalHandler], SignalHandler]] = cast(
    Callable[..., Callable[[SignalHandler], SignalHandler]],
    receiver,
)


@typed_receiver(pre_delete)
def snapshot_journal_entries(sender: Any, instance: Any, **kwargs: Any) -> None:
    if not is_archive_journal_entries_enabled():
        return

    journal_entries = getattr(instance, "journal_entries", None)
    if journal_entries is None or not hasattr(journal_entries, "all"):
        return

    serialized_entries = serialize_journal_entries(
        journal_entries.all().select_related("created_by")
    )
    instance._netbox_archive_journal_entries = serialized_entries
    cache_journal_entries(
        app_label=instance._meta.app_label,
        model=instance._meta.model_name,
        object_id=instance.pk,
        journal_entries=serialized_entries,
    )


@typed_receiver(pre_delete)
def enqueue_non_event_rule_delete_events(sender: Any, instance: Any, **kwargs: Any) -> None:
    if not is_archive_delete_events_enabled():
        return

    from extras.models import Bookmark
    from extras.models.notifications import Notification, Subscription

    if not isinstance(instance, (Bookmark, Notification, Subscription)):
        return

    _enqueue_netbox_delete_event(instance)
