from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable

from django.utils import timezone

from .models import ArchiveCaptureFailure
from .models import ArchivedDeletion
from .models import ArchivedDeletionDisposal
from .plugin_config import is_strict_provenance_verification_enabled
from .retention import get_retention_days_for_class


REQUIRED_METADATA_FIELDS: tuple[str, ...] = (
    "captured_at",
    "deleted_at",
    "archive_schema_version",
    "hash_algorithm",
    "record_hash",
    "retention_class",
    "retention_disposition",
    "object_type_id",
    "object_id",
    "object_repr",
    "actor_display_name",
    "request_path",
    "request_method",
    "source_ip",
    "event_occurred_at",
    "event_occurred_at_status",
    "change_reference",
)

# Provenance dimensions that may hold the literal ``unavailable`` sentinel; strict mode
# flags rows where any of these still equal :class:`ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE`.
PROVENANCE_STRICT_FIELD_NAMES: tuple[str, ...] = (
    "actor_display_name",
    "request_path",
    "request_method",
    "source_ip",
    "event_occurred_at_status",
    "change_reference",
)


@dataclass(frozen=True)
class VerificationFinding:
    scope: str
    code: str
    message: str
    record_pk: int | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "scope": self.scope,
            "code": self.code,
            "message": self.message,
            "record_pk": self.record_pk,
        }


@dataclass(frozen=True)
class ArchiveRecordVerificationResult:
    archived_deletion_pk: int
    hash_valid: bool
    missing_metadata_fields: tuple[str, ...]
    governance_failure_codes: tuple[str, ...]

    @property
    def passes_integrity(self) -> bool:
        return self.hash_valid and not self.missing_metadata_fields

    @property
    def has_failures(self) -> bool:
        return (
            not self.hash_valid
            or bool(self.missing_metadata_fields)
            or bool(self.governance_failure_codes)
        )


@dataclass(frozen=True)
class VerificationSummary:
    archived_records_checked: int
    archived_record_failures: int
    disposal_records_checked: int
    disposal_record_failures: int
    unresolved_capture_failures: int
    findings: tuple[VerificationFinding, ...]
    archive_results: tuple[ArchiveRecordVerificationResult, ...]

    @property
    def failure_count(self) -> int:
        return len(self.findings)

    def to_dict(self) -> dict[str, object]:
        return {
            "archived_records_checked": self.archived_records_checked,
            "archived_record_failures": self.archived_record_failures,
            "disposal_records_checked": self.disposal_records_checked,
            "disposal_record_failures": self.disposal_record_failures,
            "unresolved_capture_failures": self.unresolved_capture_failures,
            "failure_count": self.failure_count,
            "findings": [finding.to_dict() for finding in self.findings],
        }


@dataclass(frozen=True)
class ArchiveReport:
    generated_at: datetime
    days: int | None
    archived_deletions_total: int
    archived_deletions_by_object_type: dict[str, int]
    archived_deletions_by_retention_class: dict[str, int]
    archived_deletions_by_actor: dict[str, int]
    archived_deletions_by_integrity_status: dict[str, int]
    archived_deletions_by_hold_status: dict[str, int]
    archived_deletions_by_disposition: dict[str, int]
    disposals_total: int
    disposals_by_object_type: dict[str, int]
    disposals_by_actor: dict[str, int]
    capture_failures_total: int
    unresolved_capture_failures: int
    capture_failures_by_reason: dict[str, int]

    def to_dict(self) -> dict[str, object]:
        return {
            "generated_at": self.generated_at.isoformat(),
            "days": self.days,
            "archived_deletions": {
                "total": self.archived_deletions_total,
                "by_object_type": self.archived_deletions_by_object_type,
                "by_retention_class": self.archived_deletions_by_retention_class,
                "by_actor": self.archived_deletions_by_actor,
                "by_integrity_status": self.archived_deletions_by_integrity_status,
                "by_hold_status": self.archived_deletions_by_hold_status,
                "by_disposition": self.archived_deletions_by_disposition,
            },
            "disposals": {
                "total": self.disposals_total,
                "by_object_type": self.disposals_by_object_type,
                "by_actor": self.disposals_by_actor,
            },
            "capture_failures": {
                "total": self.capture_failures_total,
                "unresolved": self.unresolved_capture_failures,
                "by_reason": self.capture_failures_by_reason,
            },
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)


def verify_archive_health(
    *,
    record_pks: list[int] | None = None,
    now: datetime | None = None,
    strict_provenance: bool | None = None,
) -> VerificationSummary:
    if strict_provenance is None:
        strict_provenance = is_strict_provenance_verification_enabled()

    current_time = now or timezone.now()
    archived_queryset = ArchivedDeletion.objects.select_related("object_type").order_by("pk")
    if record_pks:
        archived_queryset = archived_queryset.filter(pk__in=record_pks)

    findings: list[VerificationFinding] = []
    archive_results: list[ArchiveRecordVerificationResult] = []

    for archived_deletion in archived_queryset:
        missing_metadata_fields = tuple(_get_missing_metadata_fields(archived_deletion))
        governance_failure_codes: list[str] = []
        hash_valid = archived_deletion.verify_record_hash()

        if not hash_valid:
            findings.append(
                VerificationFinding(
                    scope="archived_deletion",
                    code="hash_mismatch",
                    record_pk=archived_deletion.pk,
                    message=(
                        "Hash mismatch for archived deletion "
                        f"pk={archived_deletion.pk} object={archived_deletion.object_repr}"
                    ),
                )
            )

        if missing_metadata_fields:
            findings.append(
                VerificationFinding(
                    scope="archived_deletion",
                    code="missing_required_metadata",
                    record_pk=archived_deletion.pk,
                    message=(
                        "Missing required metadata for archived deletion "
                        f"pk={archived_deletion.pk}: {', '.join(missing_metadata_fields)}"
                    ),
                )
            )

        if (
            archived_deletion.legal_hold
            and archived_deletion.retention_disposition
            == ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL
        ):
            governance_failure_codes.append("legal_hold_pending_disposal")
            findings.append(
                VerificationFinding(
                    scope="archived_deletion",
                    code="legal_hold_pending_disposal",
                    record_pk=archived_deletion.pk,
                    message=(
                        "Archived deletion on legal hold is marked pending disposal "
                        f"pk={archived_deletion.pk}"
                    ),
                )
            )

        if _is_expired(archived_deletion, now=current_time) and (
            archived_deletion.retention_disposition
            != ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL
        ):
            governance_failure_codes.append("expired_not_pending_disposal")
            findings.append(
                VerificationFinding(
                    scope="archived_deletion",
                    code="expired_not_pending_disposal",
                    record_pk=archived_deletion.pk,
                    message=(
                        "Expired archived deletion is still active instead of pending disposal "
                        f"pk={archived_deletion.pk}"
                    ),
                )
            )

        if strict_provenance:
            unavailable_provenance = _provenance_fields_using_unavailable_sentinel(
                archived_deletion
            )
            if unavailable_provenance:
                governance_failure_codes.append("provenance_unavailable")
                findings.append(
                    VerificationFinding(
                        scope="archived_deletion",
                        code="provenance_unavailable",
                        record_pk=archived_deletion.pk,
                        message=(
                            "Strict provenance check: archived deletion "
                            f"pk={archived_deletion.pk} object={archived_deletion.object_repr!r} "
                            "still uses unavailable sentinel for: "
                            f"{', '.join(unavailable_provenance)}"
                        ),
                    )
                )

        archive_results.append(
            ArchiveRecordVerificationResult(
                archived_deletion_pk=archived_deletion.pk,
                hash_valid=hash_valid,
                missing_metadata_fields=missing_metadata_fields,
                governance_failure_codes=tuple(governance_failure_codes),
            )
        )

    disposal_queryset = ArchivedDeletionDisposal.objects.order_by("pk")
    if record_pks:
        disposal_queryset = disposal_queryset.filter(archived_deletion_pk__in=record_pks)
    disposal_failures = 0

    for disposal in disposal_queryset:
        missing_approval_fields = [
            field_name
            for field_name in ("disposal_approved_by", "disposed_by", "disposal_reason")
            if not str(getattr(disposal, field_name) or "").strip()
        ]
        if not missing_approval_fields:
            if disposal.disposal_approved_by == disposal.disposed_by:
                disposal_failures += 1
                findings.append(
                    VerificationFinding(
                        scope="archived_deletion_disposal",
                        code="same_actor_approved_and_disposed",
                        record_pk=disposal.pk,
                        message=(
                            "Disposed archive entry violates separation of duties "
                            f"pk={disposal.pk}: approver and operator are both "
                            f"{disposal.disposed_by}"
                        ),
                    )
                )
            continue
        disposal_failures += 1
        findings.append(
            VerificationFinding(
                scope="archived_deletion_disposal",
                code="disposed_without_approval_metadata",
                record_pk=disposal.pk,
                message=(
                    "Disposed archive entry is missing approval metadata "
                    f"pk={disposal.pk}: {', '.join(missing_approval_fields)}"
                ),
            )
        )

    unresolved_failures_queryset = ArchiveCaptureFailure.objects.filter(
        resolved_at__isnull=True
    ).order_by("pk")
    unresolved_failure_count = unresolved_failures_queryset.count()
    for capture_failure in unresolved_failures_queryset:
        findings.append(
            VerificationFinding(
                scope="archive_capture_failure",
                code="unresolved_capture_failure",
                record_pk=capture_failure.pk,
                message=(
                    "Unresolved archive capture failure "
                    f"pk={capture_failure.pk} reason={capture_failure.failure_reason}"
                ),
            )
        )

    archived_record_failures = sum(1 for result in archive_results if result.has_failures)
    return VerificationSummary(
        archived_records_checked=len(archive_results),
        archived_record_failures=archived_record_failures,
        disposal_records_checked=disposal_queryset.count(),
        disposal_record_failures=disposal_failures,
        unresolved_capture_failures=unresolved_failure_count,
        findings=tuple(findings),
        archive_results=tuple(archive_results),
    )


def build_archive_report(
    *,
    days: int | None = None,
    now: datetime | None = None,
    archived_deletion_pks: list[int] | None = None,
) -> ArchiveReport:
    current_time = now or timezone.now()
    window_start = None if days is None else current_time - timedelta(days=days)

    archived_queryset = ArchivedDeletion.objects.select_related("object_type")
    disposal_queryset = ArchivedDeletionDisposal.objects.select_related("object_type")
    capture_failure_queryset = ArchiveCaptureFailure.objects.all()
    if window_start is not None:
        archived_queryset = archived_queryset.filter(deleted_at__gte=window_start)
        disposal_queryset = disposal_queryset.filter(disposed_at__gte=window_start)
        capture_failure_queryset = capture_failure_queryset.filter(created_at__gte=window_start)
    if archived_deletion_pks is not None:
        archived_queryset = archived_queryset.filter(pk__in=archived_deletion_pks)
        disposal_queryset = disposal_queryset.filter(archived_deletion_pk__in=archived_deletion_pks)
        capture_failure_queryset = capture_failure_queryset.none()

    return ArchiveReport(
        generated_at=current_time,
        days=days,
        archived_deletions_total=archived_queryset.count(),
        archived_deletions_by_object_type=_count_labels(
            _iter_archived_object_type_labels(archived_queryset)
        ),
        archived_deletions_by_retention_class=_count_labels(
            archived_queryset.values_list("retention_class", flat=True)
        ),
        archived_deletions_by_actor=_count_labels(
            archived_queryset.values_list("username", flat=True), fallback="unknown"
        ),
        archived_deletions_by_integrity_status=_count_labels(
            archived_queryset.values_list("integrity_status", flat=True)
        ),
        archived_deletions_by_hold_status={
            "held": archived_queryset.filter(legal_hold=True).count(),
            "not-held": archived_queryset.filter(legal_hold=False).count(),
        },
        archived_deletions_by_disposition=_count_labels(
            archived_queryset.values_list("retention_disposition", flat=True)
        ),
        disposals_total=disposal_queryset.count(),
        disposals_by_object_type=_count_labels(
            _iter_disposal_object_type_labels(disposal_queryset)
        ),
        disposals_by_actor=_count_labels(
            disposal_queryset.values_list("disposed_by", flat=True), fallback="unknown"
        ),
        capture_failures_total=capture_failure_queryset.count(),
        unresolved_capture_failures=capture_failure_queryset.filter(
            resolved_at__isnull=True
        ).count(),
        capture_failures_by_reason=_count_labels(
            capture_failure_queryset.values_list("failure_reason", flat=True)
        ),
    )


def _provenance_fields_using_unavailable_sentinel(
    archived_deletion: ArchivedDeletion,
) -> tuple[str, ...]:
    sentinel = ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE
    return tuple(
        name
        for name in PROVENANCE_STRICT_FIELD_NAMES
        if getattr(archived_deletion, name) == sentinel
    )


def _get_missing_metadata_fields(archived_deletion: ArchivedDeletion) -> list[str]:
    missing_fields: list[str] = []
    for field_name in REQUIRED_METADATA_FIELDS:
        value = getattr(archived_deletion, field_name)
        if value is None:
            missing_fields.append(field_name)
            continue
        if isinstance(value, str) and not value.strip():
            missing_fields.append(field_name)
    return missing_fields


def _is_expired(archived_deletion: ArchivedDeletion, *, now: datetime) -> bool:
    if archived_deletion.legal_hold:
        return False
    if archived_deletion.retention_until is not None:
        return archived_deletion.retention_until < now

    retention_days = get_retention_days_for_class(archived_deletion.retention_class)
    if retention_days is None:
        return False

    cutoff = now - timedelta(days=retention_days)
    return archived_deletion.deleted_at < cutoff


def _count_labels(values: Iterable[object], *, fallback: str = "unspecified") -> dict[str, int]:
    counter = Counter(str(value or fallback) for value in values)
    return dict(sorted(counter.items()))


def _iter_archived_object_type_labels(queryset: Iterable[ArchivedDeletion]) -> list[str]:
    return [
        f"{archived.object_type.app_label}.{archived.object_type.model}" for archived in queryset
    ]


def _iter_disposal_object_type_labels(queryset: Iterable[ArchivedDeletionDisposal]) -> list[str]:
    return [disposal.object_type_label or "unknown" for disposal in queryset]
