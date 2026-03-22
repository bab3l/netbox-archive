from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.urls import reverse
from django.utils import timezone
from netbox.models import NetBoxModel


class ArchivedDeletion(NetBoxModel):
    """
    Immutable archive record for a deleted NetBox object.
    """

    _netbox_private = False

    if TYPE_CHECKING:
        deleted_at: datetime
        object_type: ContentType
        object_id: str
        object_repr: str
        request_id: UUID | None
        username: str
        user_id: int | None
        changelog_message: str
        source: str
        data: dict[str, Any]
        snapshots: dict[str, Any]
        journal_entries: list[dict[str, Any]]

    deleted_at = models.DateTimeField(default=timezone.now, db_index=True)
    object_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        related_name="netbox_archive_deleted_objects",
    )
    object_id = models.CharField(max_length=64, db_index=True)
    object_repr = models.CharField(max_length=200)
    request_id = models.UUIDField(blank=True, null=True, db_index=True)
    username = models.CharField(max_length=150, blank=True)
    user_id = models.PositiveBigIntegerField(blank=True, null=True)
    changelog_message = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=30, default="event_pipeline")
    data = models.JSONField(default=dict, blank=True)
    snapshots = models.JSONField(default=dict, blank=True)
    journal_entries = models.JSONField(default=list, blank=True)

    clone_fields: tuple[str, ...] = ()

    class Meta:
        ordering = ("-deleted_at", "-pk")
        verbose_name = "archived deletion"
        verbose_name_plural = "archived deletions"
        indexes = (
            models.Index(fields=("object_type", "object_id")),
            models.Index(fields=("deleted_at",)),
        )

    def __str__(self) -> str:
        app_label = self.object_type.app_label
        model = self.object_type.model
        return f"{app_label}.{model} {self.object_repr}"

    def get_absolute_url(self) -> str:
        return reverse("plugins:netbox_archive:archiveddeletion", kwargs={"pk": self.pk})
