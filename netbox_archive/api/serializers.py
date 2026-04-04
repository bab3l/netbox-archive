from typing import Any

from core.models import ObjectType
from netbox.api.fields import ContentTypeField
from netbox.api.serializers import NetBoxModelSerializer
from rest_framework import serializers

from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchiveCaptureFailure

__all__ = (
    "ArchivedDeletionBulkDisposeInputSerializer",
    "ArchivedDeletionBulkLegalHoldInputSerializer",
    "ArchivedDeletionSerializer",
    "ArchiveCaptureFailureSerializer",
)


class ArchivedDeletionBulkLegalHoldInputSerializer(serializers.Serializer[Any]):
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        min_length=1,
        max_length=500,
    )
    legal_hold = serializers.BooleanField()
    reason = serializers.CharField(max_length=2000)


class ArchivedDeletionBulkDisposeInputSerializer(serializers.Serializer[Any]):
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        min_length=1,
        max_length=500,
    )
    approved_by = serializers.CharField(max_length=150)
    disposed_by = serializers.CharField(max_length=150)
    reason = serializers.CharField(max_length=2000)
    dry_run = serializers.BooleanField(default=False)


class ArchivedDeletionSerializer(NetBoxModelSerializer):
    object_type = ContentTypeField(
        queryset=ObjectType.objects.all(),
    )

    class Meta:
        model = ArchivedDeletion
        fields = [
            "id",
            "url",
            "display_url",
            "display",
            "captured_at",
            "archive_schema_version",
            "hash_algorithm",
            "record_hash",
            "integrity_status",
            "integrity_verified_at",
            "retention_class",
            "retention_until",
            "retention_disposition",
            "disposal_eligible_at",
            "disposal_approved_at",
            "disposal_approved_by",
            "disposal_reason",
            "legal_hold",
            "legal_hold_reason",
            "object_type",
            "object_id",
            "object_repr",
            "deleted_at",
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
            "custom_fields",
            "tags",
            "created",
            "last_updated",
        ]
        brief_fields = (
            "id",
            "url",
            "display",
            "captured_at",
            "record_hash",
            "integrity_status",
            "retention_class",
            "retention_until",
            "retention_disposition",
            "disposal_eligible_at",
            "legal_hold",
            "object_type",
            "object_id",
            "object_repr",
            "deleted_at",
            "actor_display_name",
            "request_method",
        )


class ArchiveCaptureFailureSerializer(serializers.ModelSerializer[ArchiveCaptureFailure]):
    url = serializers.HyperlinkedIdentityField(
        view_name="plugins-api:netbox_archive-api:archivecapturefailure-detail",
    )
    display = serializers.SerializerMethodField()
    object_type = ContentTypeField(
        queryset=ObjectType.objects.all(),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = ArchiveCaptureFailure
        fields = [
            "id",
            "url",
            "display",
            "created_at",
            "last_seen_at",
            "resolved_at",
            "event_type",
            "object_type",
            "object_type_label",
            "object_id",
            "request_id",
            "failure_reason",
            "failure_message",
            "event_payload",
            "occurrences",
        ]
        brief_fields = (
            "id",
            "url",
            "display",
            "last_seen_at",
            "failure_reason",
            "object_type_label",
            "object_id",
            "resolved_at",
        )

    def get_display(self, obj: ArchiveCaptureFailure) -> str:
        return str(obj)
