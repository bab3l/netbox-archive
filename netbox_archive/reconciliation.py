"""
Reconcile archived deletions with NetBox core change log (ObjectChange) delete rows.

Requires NetBox 4.x where ``ObjectChange`` lives in ``core.models``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

if TYPE_CHECKING:
    from .models import ArchiveReconciliationRun


@dataclass(frozen=True)
class ObjectChangeDeleteSnapshot:
    pk: int
    time: datetime
    request_id: UUID | None
    changed_object_type_id: int
    changed_object_id: int
    object_repr: str


@dataclass(frozen=True)
class ArchivedDeletionSnapshot:
    pk: int
    captured_at: datetime
    request_id: UUID | None
    object_type_id: int
    object_id: str


@dataclass(frozen=True)
class ObjectChangeReconciliationResult:
    window_start: datetime
    window_end: datetime
    proximity_seconds: int
    changelog_delete_count: int
    archive_count: int
    matched_by_request_id: int
    matched_by_time_proximity: int
    missing_archive_for_changelog: list[ObjectChangeDeleteSnapshot]
    duplicate_archive_keys: list[tuple[int, str, int]]
    archives_without_changelog_delete: list[ArchivedDeletionSnapshot]
    sample_limit: int = 20

    def to_dict(self) -> dict[str, Any]:
        return {
            "window_start": self.window_start.isoformat(),
            "window_end": self.window_end.isoformat(),
            "proximity_seconds": self.proximity_seconds,
            "changelog_delete_count": self.changelog_delete_count,
            "archive_count": self.archive_count,
            "matched_by_request_id": self.matched_by_request_id,
            "matched_by_time_proximity": self.matched_by_time_proximity,
            "missing_archive_for_changelog_count": len(self.missing_archive_for_changelog),
            "missing_archive_for_changelog_sample": [
                _objectchange_snapshot_to_dict(s)
                for s in self.missing_archive_for_changelog[: self.sample_limit]
            ],
            "duplicate_archive_keys": [
                {"object_type_id": ct, "object_id": oid, "count": c}
                for ct, oid, c in self.duplicate_archive_keys[: self.sample_limit]
            ],
            "duplicate_archive_key_count": len(self.duplicate_archive_keys),
            "archives_without_changelog_delete_count": len(self.archives_without_changelog_delete),
            "archives_without_changelog_delete_sample": [
                _archive_snapshot_to_dict(s)
                for s in self.archives_without_changelog_delete[: self.sample_limit]
            ],
        }


def _objectchange_snapshot_to_dict(s: ObjectChangeDeleteSnapshot) -> dict[str, Any]:
    return {
        "objectchange_id": s.pk,
        "time": s.time.isoformat(),
        "request_id": str(s.request_id) if s.request_id is not None else None,
        "changed_object_type_id": s.changed_object_type_id,
        "changed_object_id": s.changed_object_id,
        "object_repr": s.object_repr,
    }


def _archive_snapshot_to_dict(s: ArchivedDeletionSnapshot) -> dict[str, Any]:
    return {
        "archived_deletion_id": s.pk,
        "captured_at": s.captured_at.isoformat(),
        "request_id": str(s.request_id) if s.request_id is not None else None,
        "object_type_id": s.object_type_id,
        "object_id": s.object_id,
    }


def analyze_objectchange_vs_archives(
    *,
    changelog_deletes: list[ObjectChangeDeleteSnapshot],
    archives: list[ArchivedDeletionSnapshot],
    window_start: datetime,
    window_end: datetime,
    proximity_seconds: int = 300,
) -> ObjectChangeReconciliationResult:
    """
    Match changelog delete rows to archive rows by (content type, object id), preferring
    matching ``request_id`` when both sides have one, otherwise closest ``captured_at`` to
    changelog ``time`` within ``proximity_seconds``.
    """

    by_type_id: dict[tuple[int, str], list[ArchivedDeletionSnapshot]] = {}
    for archive in archives:
        key = (archive.object_type_id, archive.object_id)
        by_type_id.setdefault(key, []).append(archive)

    duplicate_keys: list[tuple[int, str, int]] = []
    for (ct_id, oid), group in by_type_id.items():
        if len(group) > 1:
            duplicate_keys.append((ct_id, oid, len(group)))

    duplicate_keys.sort(key=lambda item: (-item[2], item[0], item[1]))

    available_archive_pks = {a.pk for a in archives}
    matched_by_request_id = 0
    matched_by_time = 0
    missing: list[ObjectChangeDeleteSnapshot] = []

    for oc in sorted(changelog_deletes, key=lambda row: (row.time, row.pk)):
        key = (oc.changed_object_type_id, str(oc.changed_object_id))
        candidates = [a for a in by_type_id.get(key, []) if a.pk in available_archive_pks]
        if not candidates:
            missing.append(oc)
            continue

        chosen: ArchivedDeletionSnapshot | None = None
        if oc.request_id is not None:
            req_matches = [a for a in candidates if a.request_id == oc.request_id]
            if len(req_matches) == 1:
                chosen = req_matches[0]
                matched_by_request_id += 1
            elif len(req_matches) > 1:
                chosen = min(
                    req_matches,
                    key=lambda a: abs((a.captured_at - oc.time).total_seconds()),
                )
                matched_by_request_id += 1

        if chosen is None:
            proximity = timedelta(seconds=proximity_seconds)
            in_window = [
                a
                for a in candidates
                if abs((a.captured_at - oc.time).total_seconds()) <= proximity.total_seconds()
            ]
            if in_window:
                chosen = min(
                    in_window,
                    key=lambda a: (
                        abs((a.captured_at - oc.time).total_seconds()),
                        a.pk,
                    ),
                )
                matched_by_time += 1

        if chosen is None:
            missing.append(oc)
            continue

        available_archive_pks.discard(chosen.pk)

    orphans = [a for a in archives if a.pk in available_archive_pks]

    return ObjectChangeReconciliationResult(
        window_start=window_start,
        window_end=window_end,
        proximity_seconds=proximity_seconds,
        changelog_delete_count=len(changelog_deletes),
        archive_count=len(archives),
        matched_by_request_id=matched_by_request_id,
        matched_by_time_proximity=matched_by_time,
        missing_archive_for_changelog=missing,
        duplicate_archive_keys=duplicate_keys,
        archives_without_changelog_delete=orphans,
    )


def load_objectchange_deletes(
    *,
    window_start: datetime,
    window_end: datetime,
) -> list[ObjectChangeDeleteSnapshot]:
    from core.choices import ObjectChangeActionChoices
    from core.models import ObjectChange

    rows: list[ObjectChangeDeleteSnapshot] = []
    qs = ObjectChange.objects.filter(
        action=ObjectChangeActionChoices.ACTION_DELETE,
        time__gte=window_start,
        time__lte=window_end,
    ).values(
        "pk",
        "time",
        "request_id",
        "changed_object_type_id",
        "changed_object_id",
        "object_repr",
    )
    for row in qs.iterator(chunk_size=500):
        rows.append(
            ObjectChangeDeleteSnapshot(
                pk=row["pk"],
                time=row["time"],
                request_id=row["request_id"],
                changed_object_type_id=row["changed_object_type_id"],
                changed_object_id=row["changed_object_id"],
                object_repr=str(row["object_repr"] or ""),
            )
        )
    return rows


def load_archived_deletion_snapshots(
    *,
    window_start: datetime,
    window_end: datetime,
) -> list[ArchivedDeletionSnapshot]:
    from .models import ArchivedDeletion

    rows: list[ArchivedDeletionSnapshot] = []
    qs = ArchivedDeletion.objects.filter(
        captured_at__gte=window_start,
        captured_at__lte=window_end,
    ).values("pk", "captured_at", "request_id", "object_type_id", "object_id")
    for row in qs.iterator(chunk_size=500):
        rows.append(
            ArchivedDeletionSnapshot(
                pk=row["pk"],
                captured_at=row["captured_at"],
                request_id=row["request_id"],
                object_type_id=row["object_type_id"],
                object_id=str(row["object_id"]),
            )
        )
    return rows


def run_objectchange_reconciliation(
    *,
    window_start: datetime,
    window_end: datetime,
    proximity_seconds: int = 300,
) -> ObjectChangeReconciliationResult:
    changelog = load_objectchange_deletes(window_start=window_start, window_end=window_end)
    archives = load_archived_deletion_snapshots(window_start=window_start, window_end=window_end)
    return analyze_objectchange_vs_archives(
        changelog_deletes=changelog,
        archives=archives,
        window_start=window_start,
        window_end=window_end,
        proximity_seconds=proximity_seconds,
    )


def persist_reconciliation_run_summary(summary: dict[str, Any]) -> ArchiveReconciliationRun:
    from .models import ArchiveReconciliationRun as ArchiveReconciliationRunModel

    return ArchiveReconciliationRunModel.objects.create(summary=summary)


def get_latest_reconciliation_run_payload() -> dict[str, Any] | None:
    """
    Latest persisted CLI-shaped summary from ``reconcile_archived_deletions``, or ``None`` if none exist.
    """

    from .models import ArchiveReconciliationRun

    latest = ArchiveReconciliationRun.objects.order_by("-run_at", "-pk").first()
    if latest is None:
        return None
    return {
        "run_at": latest.run_at.isoformat(),
        "summary": latest.summary,
    }
