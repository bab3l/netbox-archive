from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


class _JobQuerySet(list[object]):
    def filter(self, **kwargs: object) -> _JobQuerySet:
        return self

    def first(self) -> object | None:
        return self[0] if self else None


@dataclass
class _EnqueuedJob:
    interval: int | None = None

    def delete(self) -> None:
        return None


class JobRunner:
    name = ""

    @classmethod
    def get_jobs(cls) -> _JobQuerySet:
        return _JobQuerySet()

    @classmethod
    def enqueue(
        cls,
        *,
        name: str,
        schedule_at: datetime,
        interval: int | None = None,
    ) -> _EnqueuedJob:
        return _EnqueuedJob(interval=interval)
