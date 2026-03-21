from netbox.views import generic

from .models import ArchivedDeletion
from .tables import ArchivedDeletionTable


class ArchivedDeletionListView(generic.ObjectListView):
    queryset = ArchivedDeletion.objects.all()
    table = ArchivedDeletionTable
    template_name = "netbox_archive/archiveddeletion_list.html"


class ArchivedDeletionView(generic.ObjectView):
    queryset = ArchivedDeletion.objects.all()
