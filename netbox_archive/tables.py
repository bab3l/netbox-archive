import django_tables2 as tables
from django.utils.translation import gettext_lazy as _

from netbox.tables import NetBoxTable, columns

from .models import ArchivedDeletion


class ArchivedDeletionTable(NetBoxTable):
    actions = columns.ActionsColumn(actions=())
    deleted_at = tables.DateTimeColumn(verbose_name=_("Deleted"))
    object_type = tables.Column(verbose_name=_("Type"))
    object_repr = tables.Column(linkify=True, verbose_name=_("Object"))
    username = tables.Column(verbose_name=_("Username"))

    class Meta(NetBoxTable.Meta):
        model = ArchivedDeletion
        fields = ("id", "deleted_at", "object_type", "object_repr", "username")
        default_columns = ("id", "deleted_at", "object_type", "object_repr", "username")
