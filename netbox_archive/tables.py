import django_tables2 as tables
from django.utils.translation import gettext_lazy as _

from netbox.tables import NetBoxTable, columns

from .models import ArchivedDeletion
from .models import ArchiveCaptureFailure


class ArchivedDeletionTable(NetBoxTable):
    actions = columns.ActionsColumn(actions=())
    deleted_at = tables.DateTimeColumn(verbose_name=_("Deleted"))
    object_type = tables.Column(verbose_name=_("Type"))
    object_repr = tables.Column(linkify=True, verbose_name=_("Object"))
    username = tables.Column(verbose_name=_("Username"))
    retention_disposition = tables.Column(verbose_name=_("Disposition"))
    legal_hold = columns.BooleanColumn(verbose_name=_("Legal hold"))

    class Meta(NetBoxTable.Meta):
        model = ArchivedDeletion
        fields = (
            "id",
            "deleted_at",
            "object_type",
            "object_repr",
            "username",
            "retention_disposition",
            "legal_hold",
        )
        default_columns = (
            "id",
            "deleted_at",
            "object_type",
            "object_repr",
            "username",
            "retention_disposition",
            "legal_hold",
        )


class ArchiveCaptureFailureTable(NetBoxTable):
    actions = columns.ActionsColumn(actions=())
    id = tables.Column(linkify=True, verbose_name=_("ID"))
    last_seen_at = tables.DateTimeColumn(verbose_name=_("Last seen"))
    failure_reason = tables.Column(verbose_name=_("Reason"))
    object_type_label = tables.Column(verbose_name=_("Type label"))
    object_id = tables.Column(verbose_name=_("Object ID"))
    resolved = columns.BooleanColumn(verbose_name=_("Resolved"), accessor="is_resolved")
    occurrences = tables.Column(verbose_name=_("Count"))

    class Meta(NetBoxTable.Meta):
        model = ArchiveCaptureFailure
        fields = (
            "id",
            "last_seen_at",
            "failure_reason",
            "object_type_label",
            "object_id",
            "resolved",
            "occurrences",
        )
        default_columns = fields
