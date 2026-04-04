from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from django.apps import apps
from django.utils import timezone

from .models import ArchiveCaptureFailure
from .models import ArchivedDeletion
from .models import ArchivedDeletionDisposal
from .models import ArchivedDeletionLegalHoldAction
from .verification import build_archive_report


EXPORT_SCHEMA_VERSION = 1
HASH_ALGORITHM = "sha256"


@dataclass(frozen=True)
class ExportPackageResult:
    output_dir: Path
    manifest_path: Path
    overall_package_hash: str
    record_count: int


@dataclass(frozen=True)
class ExportZipResult:
    data: bytes
    filename: str
    record_count: int
    overall_package_hash: str


def export_archived_deletions_package(
    *,
    output_dir: str | Path,
    days: int | None = None,
    now: datetime | None = None,
    record_pks: list[int] | None = None,
) -> ExportPackageResult:
    current_time = now or timezone.now()
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    window_start = None if days is None else current_time - timedelta(days=days)
    archived_queryset = ArchivedDeletion.objects.select_related("object_type").order_by("pk")
    disposal_queryset = ArchivedDeletionDisposal.objects.select_related("object_type").order_by(
        "pk"
    )
    capture_failure_queryset = ArchiveCaptureFailure.objects.select_related("object_type").order_by(
        "pk"
    )
    legal_hold_queryset = ArchivedDeletionLegalHoldAction.objects.select_related(
        "object_type"
    ).order_by("pk")
    if window_start is not None:
        archived_queryset = archived_queryset.filter(deleted_at__gte=window_start)
        disposal_queryset = disposal_queryset.filter(disposed_at__gte=window_start)
        capture_failure_queryset = capture_failure_queryset.filter(created_at__gte=window_start)
        legal_hold_queryset = legal_hold_queryset.filter(occurred_at__gte=window_start)

    if record_pks is not None:
        archived_queryset = archived_queryset.filter(pk__in=record_pks)
        disposal_queryset = disposal_queryset.filter(archived_deletion_pk__in=record_pks)
        capture_failure_queryset = capture_failure_queryset.none()
        legal_hold_queryset = legal_hold_queryset.filter(archived_deletion_pk__in=record_pks)

    filter_payload: dict[str, Any] = {"days": days}
    if record_pks is not None:
        filter_payload["record_pks"] = record_pks

    archived_records = [_serialize_archived_deletion(record) for record in archived_queryset]
    disposal_records = [_serialize_disposal(record) for record in disposal_queryset]
    capture_failure_records = [
        _serialize_capture_failure(record) for record in capture_failure_queryset
    ]
    legal_hold_records = [_serialize_legal_hold_action(record) for record in legal_hold_queryset]
    report = build_archive_report(
        days=days,
        now=current_time,
        archived_deletion_pks=record_pks,
    )

    archived_json_path = target_dir / "archived_deletions.json"
    disposals_json_path = target_dir / "archived_deletions_disposals.json"
    capture_failures_json_path = target_dir / "archive_capture_failures.json"
    legal_holds_json_path = target_dir / "archived_deletion_legal_hold_actions.json"
    summary_csv_path = target_dir / "archived_deletions_summary.csv"

    _write_json(archived_json_path, archived_records)
    _write_json(disposals_json_path, disposal_records)
    _write_json(capture_failures_json_path, capture_failure_records)
    _write_json(legal_holds_json_path, legal_hold_records)
    _write_summary_csv(path=summary_csv_path, report=report)

    file_hashes = {
        archived_json_path.name: _hash_file(archived_json_path),
        disposals_json_path.name: _hash_file(disposals_json_path),
        capture_failures_json_path.name: _hash_file(capture_failures_json_path),
        legal_holds_json_path.name: _hash_file(legal_holds_json_path),
        summary_csv_path.name: _hash_file(summary_csv_path),
    }
    overall_package_hash = _calculate_package_hash(
        generated_at=current_time,
        filters=filter_payload,
        file_hashes=file_hashes,
    )

    record_count = (
        len(archived_records)
        + len(disposal_records)
        + len(capture_failure_records)
        + len(legal_hold_records)
    )
    manifest = {
        "export_schema_version": EXPORT_SCHEMA_VERSION,
        "hash_algorithm": HASH_ALGORITHM,
        "tool_version": _get_tool_version(),
        "generated_at": current_time.isoformat(),
        "filters": filter_payload,
        "record_count": record_count,
        "files": {
            archived_json_path.name: {
                "sha256": file_hashes[archived_json_path.name],
                "records": len(archived_records),
            },
            disposals_json_path.name: {
                "sha256": file_hashes[disposals_json_path.name],
                "records": len(disposal_records),
            },
            capture_failures_json_path.name: {
                "sha256": file_hashes[capture_failures_json_path.name],
                "records": len(capture_failure_records),
            },
            legal_holds_json_path.name: {
                "sha256": file_hashes[legal_holds_json_path.name],
                "records": len(legal_hold_records),
            },
            summary_csv_path.name: {
                "sha256": file_hashes[summary_csv_path.name],
                "rows": _summary_row_count(report),
            },
        },
        "individual_record_hashes": {
            "archived_deletions": [
                {
                    "pk": record["pk"],
                    "object_id": record["object_id"],
                    "record_hash": record["record_hash"],
                }
                for record in archived_records
            ],
            "disposals": [
                {
                    "pk": record["pk"],
                    "archived_deletion_pk": record["archived_deletion_pk"],
                    "object_id": record["object_id"],
                    "record_hash": record["record_hash"],
                }
                for record in disposal_records
            ],
        },
        "overall_package_hash": overall_package_hash,
    }

    manifest_path = target_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    return ExportPackageResult(
        output_dir=target_dir,
        manifest_path=manifest_path,
        overall_package_hash=overall_package_hash,
        record_count=record_count,
    )


def export_archived_deletions_zip(
    *,
    days: int | None = None,
    now: datetime | None = None,
    record_pks: list[int] | None = None,
) -> ExportZipResult:
    current_time = now or timezone.now()
    stamp = current_time.strftime("%Y%m%dT%H%M%SZ")
    if record_pks is not None and len(record_pks) == 1:
        base_name = f"netbox-archive-evidence-pk{record_pks[0]}"
    else:
        base_name = "netbox-archive-evidence"
    filename = f"{base_name}-{stamp}.zip"
    with TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        pkg = export_archived_deletions_package(
            output_dir=tmp_path,
            days=days,
            now=current_time,
            record_pks=record_pks,
        )
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for path in sorted(tmp_path.iterdir(), key=lambda p: p.name):
                if path.is_file():
                    zf.write(path, path.name)
        return ExportZipResult(
            data=buffer.getvalue(),
            filename=filename,
            record_count=pkg.record_count,
            overall_package_hash=pkg.overall_package_hash,
        )


def _serialize_archived_deletion(record: ArchivedDeletion) -> dict[str, Any]:
    return {
        "pk": record.pk,
        "deleted_at": _isoformat(record.deleted_at),
        "captured_at": _isoformat(record.captured_at),
        "object_type": f"{record.object_type.app_label}.{record.object_type.model}",
        "object_id": record.object_id,
        "object_repr": record.object_repr,
        "request_id": str(record.request_id) if record.request_id else None,
        "username": record.username,
        "user_id": record.user_id,
        "actor_display_name": record.actor_display_name,
        "request_path": record.request_path,
        "request_method": record.request_method,
        "source_ip": record.source_ip,
        "event_occurred_at": _isoformat(record.event_occurred_at),
        "event_occurred_at_status": record.event_occurred_at_status,
        "change_reference": record.change_reference,
        "changelog_message": record.changelog_message,
        "source": record.source,
        "archive_schema_version": record.archive_schema_version,
        "hash_algorithm": record.hash_algorithm,
        "record_hash": record.record_hash,
        "integrity_status": record.integrity_status,
        "integrity_verified_at": _isoformat(record.integrity_verified_at),
        "retention_class": record.retention_class,
        "retention_until": _isoformat(record.retention_until),
        "retention_disposition": record.retention_disposition,
        "disposal_eligible_at": _isoformat(record.disposal_eligible_at),
        "disposal_approved_at": _isoformat(record.disposal_approved_at),
        "disposal_approved_by": record.disposal_approved_by,
        "disposal_reason": record.disposal_reason,
        "legal_hold": record.legal_hold,
        "legal_hold_reason": record.legal_hold_reason,
        "data": record.data,
        "snapshots": record.snapshots,
        "journal_entries": record.journal_entries,
    }


def _serialize_disposal(record: ArchivedDeletionDisposal) -> dict[str, Any]:
    return {
        "pk": record.pk,
        "disposed_at": _isoformat(record.disposed_at),
        "archived_deletion_pk": record.archived_deletion_pk,
        "object_type": record.object_type_label,
        "object_id": record.object_id,
        "object_repr": record.object_repr,
        "request_id": str(record.request_id) if record.request_id else None,
        "username": record.username,
        "user_id": record.user_id,
        "source": record.source,
        "retention_class": record.retention_class,
        "retention_until": _isoformat(record.retention_until),
        "disposal_eligible_at": _isoformat(record.disposal_eligible_at),
        "disposal_approved_at": _isoformat(record.disposal_approved_at),
        "disposal_approved_by": record.disposal_approved_by,
        "disposed_by": record.disposed_by,
        "disposal_reason": record.disposal_reason,
        "record_hash": record.record_hash,
    }


def _serialize_capture_failure(record: ArchiveCaptureFailure) -> dict[str, Any]:
    return {
        "pk": record.pk,
        "created_at": _isoformat(record.created_at),
        "last_seen_at": _isoformat(record.last_seen_at),
        "resolved_at": _isoformat(record.resolved_at),
        "event_type": record.event_type,
        "object_type": record.object_type_label,
        "object_id": record.object_id,
        "request_id": str(record.request_id) if record.request_id else None,
        "failure_reason": record.failure_reason,
        "failure_message": record.failure_message,
        "event_payload": record.event_payload,
        "occurrences": record.occurrences,
    }


def _serialize_legal_hold_action(record: ArchivedDeletionLegalHoldAction) -> dict[str, Any]:
    return {
        "pk": record.pk,
        "occurred_at": _isoformat(record.occurred_at),
        "archived_deletion_pk": record.archived_deletion_pk,
        "object_type": record.object_type_label,
        "object_id": record.object_id,
        "object_repr": record.object_repr,
        "action": record.action,
        "actor": record.actor,
        "reason": record.reason,
        "legal_hold": record.legal_hold,
    }


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _write_summary_csv(*, path: Path, report: Any) -> None:
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(("scope", "dimension", "label", "count"))
        _write_summary_mapping(
            writer,
            scope="archived_deletions",
            dimension="object_type",
            values=report.archived_deletions_by_object_type,
        )
        _write_summary_mapping(
            writer,
            scope="archived_deletions",
            dimension="retention_class",
            values=report.archived_deletions_by_retention_class,
        )
        _write_summary_mapping(
            writer,
            scope="archived_deletions",
            dimension="actor",
            values=report.archived_deletions_by_actor,
        )
        _write_summary_mapping(
            writer,
            scope="archived_deletions",
            dimension="integrity_status",
            values=report.archived_deletions_by_integrity_status,
        )
        _write_summary_mapping(
            writer,
            scope="archived_deletions",
            dimension="hold_status",
            values=report.archived_deletions_by_hold_status,
        )
        _write_summary_mapping(
            writer,
            scope="archived_deletions",
            dimension="disposition",
            values=report.archived_deletions_by_disposition,
        )
        _write_summary_mapping(
            writer,
            scope="disposals",
            dimension="object_type",
            values=report.disposals_by_object_type,
        )
        _write_summary_mapping(
            writer,
            scope="disposals",
            dimension="actor",
            values=report.disposals_by_actor,
        )
        _write_summary_mapping(
            writer,
            scope="capture_failures",
            dimension="reason",
            values=report.capture_failures_by_reason,
        )


def _write_summary_mapping(
    writer: Any,
    *,
    scope: str,
    dimension: str,
    values: dict[str, int],
) -> None:
    for label, count in values.items():
        writer.writerow((scope, dimension, label, count))


def _summary_row_count(report: Any) -> int:
    return (
        len(report.archived_deletions_by_object_type)
        + len(report.archived_deletions_by_retention_class)
        + len(report.archived_deletions_by_actor)
        + len(report.archived_deletions_by_integrity_status)
        + len(report.archived_deletions_by_hold_status)
        + len(report.archived_deletions_by_disposition)
        + len(report.disposals_by_object_type)
        + len(report.disposals_by_actor)
        + len(report.capture_failures_by_reason)
    )


def _hash_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _calculate_package_hash(
    *,
    generated_at: datetime,
    filters: dict[str, Any],
    file_hashes: dict[str, str],
) -> str:
    payload = json.dumps(
        {
            "generated_at": generated_at.isoformat(),
            "filters": filters,
            "file_hashes": dict(sorted(file_hashes.items())),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _isoformat(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _get_tool_version() -> str:
    return str(getattr(apps.get_app_config("netbox_archive"), "version", "unknown"))
