from core.models import ObjectType
from netbox.api.fields import ContentTypeField
from netbox.api.serializers import NetBoxModelSerializer

from netbox_archive.models import ArchivedDeletion

__all__ = (
    "ArchivedDeletionSerializer",
)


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
            "object_type",
            "object_id",
            "object_repr",
            "deleted_at",
            "request_id",
            "username",
            "user_id",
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
            "object_type",
            "object_id",
            "object_repr",
            "deleted_at",
        )
