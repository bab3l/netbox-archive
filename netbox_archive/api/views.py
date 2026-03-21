from netbox.api.viewsets import NetBoxReadOnlyModelViewSet

from netbox_archive.models import ArchivedDeletion

from .serializers import ArchivedDeletionSerializer

__all__ = (
    "ArchivedDeletionViewSet",
)


class ArchivedDeletionViewSet(NetBoxReadOnlyModelViewSet):
    queryset = ArchivedDeletion.objects.all()
    serializer_class = ArchivedDeletionSerializer
