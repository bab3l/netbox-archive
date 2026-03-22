from datetime import datetime

class ScheduledJob:
    interval: int | None

    def delete(self) -> None: ...

class ScheduledJobQuerySet:
    def filter(self, **kwargs: object) -> ScheduledJobQuerySet: ...
    def first(self) -> ScheduledJob | None: ...

class JobRunner:
    name: str

    @classmethod
    def get_jobs(cls) -> ScheduledJobQuerySet: ...
    @classmethod
    def enqueue(
        cls,
        *,
        name: str,
        schedule_at: datetime,
        interval: int | None = ...,
    ) -> ScheduledJob: ...
