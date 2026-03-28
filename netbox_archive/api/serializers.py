from core.models import ObjectType
from netbox.api.fields import ContentTypeField
from netbox.api.serializers import NetBoxModelSerializer

from netbox_archive.models import ArchivedDeletion

__all__ = ("ArchivedDeletionSerializer",)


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
