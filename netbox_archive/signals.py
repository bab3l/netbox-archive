from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar, cast

from django.db.models.signals import pre_delete
from django.dispatch import receiver

from .services import serialize_journal_entries
from .state import cache_journal_entries


SignalHandler = TypeVar("SignalHandler", bound=Callable[..., Any])
typed_receiver: Callable[..., Callable[[SignalHandler], SignalHandler]] = cast(
    Callable[..., Callable[[SignalHandler], SignalHandler]],
    receiver,
)


@typed_receiver(pre_delete)
def snapshot_journal_entries(sender: Any, instance: Any, **kwargs: Any) -> None:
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
