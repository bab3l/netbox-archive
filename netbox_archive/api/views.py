from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet
from rest_framework.views import APIView

from netbox.api.viewsets import NetBoxReadOnlyModelViewSet

from netbox_archive.filtersets import ArchiveCaptureFailureFilterSet
from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchiveObservedEvent
from netbox_archive.verification import build_archive_report
from netbox_archive.verification import verify_archive_health

from .serializers import ArchivedDeletionSerializer
from .serializers import ArchiveCaptureFailureSerializer

__all__ = (
    "ArchivedDeletionViewSet",
    "ArchiveCaptureFailureViewSet",
    "ArchiveObservedEventsAPIView",
    "ComplianceSummaryAPIView",
)


class ArchiveCaptureFailureLogPermission(BasePermission):
    def has_permission(self, request: Request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_perm("netbox_archive.view_log_archivecapturefailure")
        )


class ArchivedDeletionViewSet(NetBoxReadOnlyModelViewSet):
    queryset = ArchivedDeletion.objects.all()
    serializer_class = ArchivedDeletionSerializer


class ArchiveCaptureFailureViewSet(ReadOnlyModelViewSet):
    """
    Read-only log of archive capture failures.

    Uses DRF ``ReadOnlyModelViewSet`` instead of ``NetBoxReadOnlyModelViewSet`` so queryset restriction does not
    require the default ``view_archivecapturefailure`` permission; access is gated on
    ``view_log_archivecapturefailure`` only.
    """

    queryset = ArchiveCaptureFailure.objects.all()
    serializer_class = ArchiveCaptureFailureSerializer
    filterset_class = ArchiveCaptureFailureFilterSet
    permission_classes = (IsAuthenticated, ArchiveCaptureFailureLogPermission)


class ArchiveObservedEventsAPIView(APIView):
    """
    Read-only JSON list of debug-captured delete-event observations.

    Matches the shape produced by ``report_archive_observed_events --format json`` for harness runners.
    """

    permission_classes = (IsAuthenticated,)

    def get(self, request: Request) -> Response:
        if not request.user.has_perm("netbox_archive.view_archiveddeletion"):
            raise PermissionDenied("You do not have permission to view archive observed events.")

        try:
            raw_limit = int(request.query_params.get("limit", 200))
        except (TypeError, ValueError):
            raw_limit = 200
        limit = max(0, min(raw_limit, 500))

        observed_events = list(ArchiveObservedEvent.objects.order_by("-observed_at", "-pk")[:limit])
        return Response(
            [
                {
                    "pk": observed_event.pk,
                    "observed_at": observed_event.observed_at.isoformat(),
                    "event_type": observed_event.event_type,
                    "object_type_label": observed_event.object_type_label,
                    "object_id": observed_event.object_id,
                    "request_id": (
                        str(observed_event.request_id)
                        if observed_event.request_id is not None
                        else None
                    ),
                    "username": observed_event.username,
                    "payload_keys": observed_event.payload_keys,
                    "event_payload": observed_event.event_payload,
                }
                for observed_event in observed_events
            ]
        )


class ComplianceSummaryAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request: Request) -> Response:
        if not request.user.has_perm("netbox_archive.verify_archiveddeletion"):
            raise PermissionDenied("You do not have permission to view compliance summaries.")

        return Response(
            {
                "verification": verify_archive_health().to_dict(),
                "report": build_archive_report().to_dict(),
            }
        )
