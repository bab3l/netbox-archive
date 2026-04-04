from __future__ import annotations

from datetime import datetime
from datetime import timezone as dt_timezone
from typing import Any

from django.core.exceptions import ValidationError
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.urls import reverse
from django.utils import timezone
from netbox.models import NetBoxModel
from utilities.querysets import RestrictedQuerySet

from .integrity import (
    ARCHIVE_HASH_ALGORITHM,
    ARCHIVE_SCHEMA_VERSION,
    calculate_archived_deletion_hash,
)

# UTC Unix epoch — stored when no real pipeline timestamp exists (not for audit-time review).
# Keep in sync with migration 0009_archiveddeletion_event_occurred_at_epoch_sentinel (record hash).
EVENT_OCCURRED_AT_NOT_FOR_REVIEW = datetime(1970, 1, 1, 0, 0, tzinfo=dt_timezone.utc)


class ArchivedDeletion(NetBoxModel):
    """
    Immutable archive record for a deleted NetBox object.
    """

    _netbox_private = False

    class IntegrityStatus(models.TextChoices):
        UNVERIFIED = "unverified", "Unverified"
        VERIFIED = "verified", "Verified"
        FAILED = "failed", "Failed"

    class RetentionClass(models.TextChoices):
        OPERATIONAL = "operational", "Operational"
        SERVICE_MANAGEMENT = "service-management", "Service management"
        FINANCIAL_CONTROL = "financial-control", "Financial control"
        INVESTIGATION = "investigation", "Investigation"

    class RetentionDisposition(models.TextChoices):
        ACTIVE = "active", "Active"
        PENDING_DISPOSAL = "pending-disposal", "Pending disposal"

    class ProvenanceAvailability(models.TextChoices):
        PRESENT = "present", "Present"
        UNAVAILABLE = "unavailable", "Unavailable"

    deleted_at = models.DateTimeField(default=timezone.now, db_index=True)
    captured_at = models.DateTimeField(default=timezone.now, db_index=True)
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
    actor_display_name = models.CharField(
        max_length=200, default=ProvenanceAvailability.UNAVAILABLE
    )
    request_path = models.CharField(max_length=500, default=ProvenanceAvailability.UNAVAILABLE)
    request_method = models.CharField(max_length=16, default=ProvenanceAvailability.UNAVAILABLE)
    source_ip = models.CharField(max_length=64, default=ProvenanceAvailability.UNAVAILABLE)
    event_occurred_at = models.DateTimeField(
        default=EVENT_OCCURRED_AT_NOT_FOR_REVIEW,
        db_index=True,
    )
    event_occurred_at_status = models.CharField(
        max_length=16,
        choices=ProvenanceAvailability.choices,
        default=ProvenanceAvailability.UNAVAILABLE,
    )
    change_reference = models.CharField(max_length=200, default=ProvenanceAvailability.UNAVAILABLE)
    changelog_message = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=30, default="event_pipeline")
    data = models.JSONField(default=dict, blank=True)
    snapshots = models.JSONField(default=dict, blank=True)
    journal_entries = models.JSONField(default=list, blank=True)
    archive_schema_version = models.PositiveSmallIntegerField(default=ARCHIVE_SCHEMA_VERSION)
    hash_algorithm = models.CharField(max_length=20, default=ARCHIVE_HASH_ALGORITHM)
    record_hash = models.CharField(max_length=64, db_index=True, editable=False)
    integrity_status = models.CharField(
        max_length=16,
        choices=IntegrityStatus.choices,
        default=IntegrityStatus.UNVERIFIED,
    )
    integrity_verified_at = models.DateTimeField(blank=True, null=True)
    retention_class = models.CharField(
        max_length=32,
        choices=RetentionClass.choices,
        default=RetentionClass.OPERATIONAL,
    )
    retention_until = models.DateTimeField(blank=True, null=True, db_index=True)
    retention_disposition = models.CharField(
        max_length=32,
        choices=RetentionDisposition.choices,
        default=RetentionDisposition.ACTIVE,
        db_index=True,
    )
    disposal_eligible_at = models.DateTimeField(blank=True, null=True, db_index=True)
    disposal_approved_at = models.DateTimeField(blank=True, null=True)
    disposal_approved_by = models.CharField(max_length=150, blank=True)
    disposal_reason = models.TextField(blank=True)
    legal_hold = models.BooleanField(default=False, db_index=True)
    legal_hold_reason = models.TextField(blank=True)

    clone_fields: tuple[str, ...] = ()

    IMMUTABLE_EVIDENCE_FIELDS: tuple[str, ...] = (
        "deleted_at",
        "captured_at",
        "object_type_id",
        "object_id",
        "object_repr",
        "request_id",
        "username",
        "user_id",
        "actor_display_name",
        "request_path",
        "request_method",
        "source_ip",
        "event_occurred_at",
        "event_occurred_at_status",
        "change_reference",
        "changelog_message",
        "source",
        "data",
        "snapshots",
        "journal_entries",
        "archive_schema_version",
        "hash_algorithm",
        "record_hash",
    )

    class Meta:
        ordering = ("-deleted_at", "-pk")
        verbose_name = "archived deletion"
        verbose_name_plural = "archived deletions"
        permissions = (
            ("verify_archiveddeletion", "Can verify archived deletion integrity"),
            ("export_archiveddeletion", "Can export archived deletion evidence"),
            # Codenames must be <action>_archiveddeletion so NetBox resolve_permission / ObjectPermission work.
            ("manage_legal_hold_archiveddeletion", "Can manage archived deletion legal holds"),
            ("approve_disposal_archiveddeletion", "Can approve archived deletion disposal"),
        )
        indexes = (
            models.Index(fields=("object_type", "object_id")),
            models.Index(fields=("deleted_at",)),
            models.Index(fields=("retention_disposition", "legal_hold")),
        )

    def __str__(self) -> str:
        app_label = self.object_type.app_label
        model = self.object_type.model
        return f"{app_label}.{model} {self.object_repr}"

    def get_absolute_url(self) -> str:
        return reverse("plugins:netbox_archive:archiveddeletion", kwargs={"pk": self.pk})

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self._state.adding:
            self.archive_schema_version = ARCHIVE_SCHEMA_VERSION
            self.hash_algorithm = ARCHIVE_HASH_ALGORITHM
            self.record_hash = self.calculate_record_hash()
        else:
            original = type(self).objects.get(pk=self.pk)
            changed_fields = [
                field_name
                for field_name in self.IMMUTABLE_EVIDENCE_FIELDS
                if getattr(self, field_name) != getattr(original, field_name)
            ]
            if changed_fields:
                changed_fields_display = ", ".join(sorted(changed_fields))
                raise ValidationError(
                    f"Archived deletions are immutable once created: {changed_fields_display}"
                )

        super().save(*args, **kwargs)

    def build_integrity_payload(self) -> dict[str, Any]:
        return {
            "archive_schema_version": self.archive_schema_version,
            "hash_algorithm": self.hash_algorithm,
            "deleted_at": self.deleted_at.isoformat(),
            "captured_at": self.captured_at.isoformat(),
            "object_type": {
                "app_label": self.object_type.app_label,
                "model": self.object_type.model,
            },
            "object_id": self.object_id,
            "object_repr": self.object_repr,
            "request_id": str(self.request_id) if self.request_id else None,
            "username": self.username,
            "user_id": self.user_id,
            "actor_display_name": self.actor_display_name,
            "request_path": self.request_path,
            "request_method": self.request_method,
            "source_ip": self.source_ip,
            "event_occurred_at": self.event_occurred_at.isoformat(),
            "event_occurred_at_status": self.event_occurred_at_status,
            "change_reference": self.change_reference,
            "changelog_message": self.changelog_message,
            "source": self.source,
            "data": self.data,
            "snapshots": self.snapshots,
            "journal_entries": self.journal_entries,
        }

    def calculate_record_hash(self) -> str:
        return calculate_archived_deletion_hash(self.build_integrity_payload())

    def verify_record_hash(self) -> bool:
        return self.record_hash == self.calculate_record_hash()


class ArchivedDeletionDisposal(models.Model):
    disposed_at = models.DateTimeField(default=timezone.now, db_index=True)
    archived_deletion_pk = models.PositiveBigIntegerField(db_index=True)
    object_type = models.ForeignKey(
        ContentType,
        blank=True,
        null=True,
        on_delete=models.PROTECT,
        related_name="netbox_archive_disposals",
    )
    object_type_label = models.CharField(max_length=100)
    object_id = models.CharField(max_length=64, db_index=True)
    object_repr = models.CharField(max_length=200)
    request_id = models.UUIDField(blank=True, null=True, db_index=True)
    username = models.CharField(max_length=150, blank=True)
    user_id = models.PositiveBigIntegerField(blank=True, null=True)
    source = models.CharField(max_length=30, blank=True)
    retention_class = models.CharField(max_length=32)
    retention_until = models.DateTimeField(blank=True, null=True)
    disposal_eligible_at = models.DateTimeField(blank=True, null=True)
    disposal_approved_at = models.DateTimeField()
    disposal_approved_by = models.CharField(max_length=150)
    disposed_by = models.CharField(max_length=150)
    disposal_reason = models.TextField()
    record_hash = models.CharField(max_length=64, db_index=True)

    class Meta:
        ordering = ("-disposed_at", "-pk")
        verbose_name = "archived deletion disposal"
        verbose_name_plural = "archived deletion disposals"
        indexes = (
            models.Index(fields=("disposed_at",)),
            models.Index(fields=("object_type", "object_id")),
        )

    def __str__(self) -> str:
        return f"disposed {self.object_type_label} {self.object_repr}".strip()


class ArchivedDeletionLegalHoldAction(models.Model):
    class Action(models.TextChoices):
        APPLIED = "applied", "Applied"
        RELEASED = "released", "Released"

    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    archived_deletion_pk = models.PositiveBigIntegerField(db_index=True)
    object_type = models.ForeignKey(
        ContentType,
        blank=True,
        null=True,
        on_delete=models.PROTECT,
        related_name="netbox_archive_legal_hold_actions",
    )
    object_type_label = models.CharField(max_length=100)
    object_id = models.CharField(max_length=64, db_index=True)
    object_repr = models.CharField(max_length=200)
    action = models.CharField(max_length=16, choices=Action.choices)
    actor = models.CharField(max_length=150)
    reason = models.TextField()
    legal_hold = models.BooleanField(default=False)

    class Meta:
        ordering = ("-occurred_at", "-pk")
        verbose_name = "archived deletion legal hold action"
        verbose_name_plural = "archived deletion legal hold actions"
        indexes = (
            models.Index(fields=("occurred_at",)),
            models.Index(fields=("object_type", "object_id")),
        )

    def __str__(self) -> str:
        return f"{self.action} legal hold for {self.object_type_label} {self.object_repr}".strip()


class ArchiveCaptureFailure(models.Model):
    objects = RestrictedQuerySet.as_manager()

    class FailureReason(models.TextChoices):
        INCOMPLETE_IDENTITY = "incomplete_identity", "Incomplete identity"
        UNSUPPORTED_OBJECT_TYPE = "unsupported_object_type", "Unsupported object type"
        ARCHIVE_PERSIST_FAILED = "archive_persist_failed", "Archive persist failed"

    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    last_seen_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(blank=True, null=True, db_index=True)
    event_type = models.CharField(max_length=50, blank=True)
    object_type = models.ForeignKey(
        ContentType,
        blank=True,
        null=True,
        on_delete=models.PROTECT,
        related_name="netbox_archive_capture_failures",
    )
    object_type_label = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    request_id = models.UUIDField(blank=True, null=True, db_index=True)
    failure_reason = models.CharField(max_length=32, choices=FailureReason.choices)
    failure_message = models.TextField(blank=True)
    event_payload = models.JSONField(default=dict, blank=True)
    occurrences = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ("-last_seen_at", "-pk")
        verbose_name = "archive capture failure"
        verbose_name_plural = "archive capture failures"
        indexes = (
            models.Index(fields=("failure_reason", "resolved_at")),
            models.Index(fields=("created_at",)),
        )
        permissions = (
            # Codename must end with _<model_name> (here: archivecapturefailure) for NetBox permission parsing.
            (
                "view_log_archivecapturefailure",
                "Can view archive capture failure records",
            ),
        )

    def __str__(self) -> str:
        object_identity = self.object_id or "unknown-object"
        return f"{self.failure_reason} {self.object_type_label} {object_identity}".strip()

    def get_absolute_url(self) -> str:
        return reverse("plugins:netbox_archive:archivecapturefailure", kwargs={"pk": self.pk})

    @property
    def is_resolved(self) -> bool:
        return self.resolved_at is not None


class ArchiveObservedEvent(models.Model):
    observed_at = models.DateTimeField(default=timezone.now, db_index=True)
    event_type = models.CharField(max_length=50, blank=True)
    object_type_label = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    request_id = models.UUIDField(blank=True, null=True, db_index=True)
    username = models.CharField(max_length=150, blank=True)
    payload_keys = models.JSONField(default=list, blank=True)
    event_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-observed_at", "-pk")
        verbose_name = "archive observed event"
        verbose_name_plural = "archive observed events"
        indexes = (
            models.Index(fields=("observed_at",)),
            models.Index(fields=("event_type", "object_type_label")),
        )

    def __str__(self) -> str:
        object_identity = self.object_id or "unknown-object"
        return f"{self.event_type} {self.object_type_label} {object_identity}".strip()


class ArchiveReconciliationRun(models.Model):
    """
    Append-only record of a ``reconcile_archived_deletions`` run (summary JSON as emitted by the command).

    Operators and automation can read the latest row via the REST API or plugin UI instead of relying only
    on captured CLI stdout in CI.
    """

    run_at = models.DateTimeField(default=timezone.now, db_index=True)
    summary = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-run_at", "-pk")
        verbose_name = "archive reconciliation run"
        verbose_name_plural = "archive reconciliation runs"

    def __str__(self) -> str:
        return f"reconciliation run at {self.run_at.isoformat()}"
