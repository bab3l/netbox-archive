from datetime import datetime
from typing import Any, ClassVar

from django.db import models

class TagManager:
    def names(self) -> list[str]: ...

class JournalEntry(models.Model):
    created: datetime | None
    created_by: Any
    created_by_id: int | None
    kind: str
    comments: str
    tags: TagManager
    objects: ClassVar[models.Manager[JournalEntry]]
