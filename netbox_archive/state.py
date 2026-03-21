from __future__ import annotations

from contextvars import ContextVar
from typing import Any


_journal_snapshot_cache: ContextVar[dict[tuple[str, str, str], list[dict[str, Any]]]] = ContextVar(
    "netbox_archive_journal_snapshot_cache",
    default={},
)


def cache_journal_entries(
    *, app_label: str, model: str, object_id: Any, journal_entries: list[dict[str, Any]]
) -> None:
    cache = dict(_journal_snapshot_cache.get())
    cache[_build_cache_key(app_label=app_label, model=model, object_id=object_id)] = list(
        journal_entries
    )
    _journal_snapshot_cache.set(cache)


def pop_cached_journal_entries(
    *, app_label: str, model: str, object_id: Any
) -> list[dict[str, Any]] | None:
    cache = dict(_journal_snapshot_cache.get())
    value = cache.pop(_build_cache_key(app_label=app_label, model=model, object_id=object_id), None)
    _journal_snapshot_cache.set(cache)
    return value


def clear_journal_snapshot_cache() -> None:
    _journal_snapshot_cache.set({})


def _build_cache_key(*, app_label: str, model: str, object_id: Any) -> tuple[str, str, str]:
    return app_label, model, str(object_id)
