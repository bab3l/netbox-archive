from __future__ import annotations

from django.contrib.contenttypes.models import ContentType
from django.conf import settings
from django.db import models
from django.utils import timezone


class _TagProxy:
    def names(self) -> list[str]:
        return []


class JournalEntry(models.Model):
    created = models.DateTimeField(default=timezone.now, null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    assigned_object_type = models.ForeignKey(
        ContentType,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
    )
    assigned_object_id = models.CharField(max_length=64, blank=True)
    kind = models.CharField(max_length=50, default="info")
    comments = models.TextField(blank=True)

    @property
    def tags(self) -> _TagProxy:
        return _TagProxy()
