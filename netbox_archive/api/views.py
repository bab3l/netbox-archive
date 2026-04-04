from typing import Any

from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet
from rest_framework.views import APIView

from netbox.api.viewsets import NetBoxReadOnlyModelViewSet

from netbox_archive.disposal import dispose_archived_deletions
from netbox_archive.filtersets import ArchiveCaptureFailureFilterSet
from netbox_archive.legal_hold import set_archived_deletion_legal_hold
from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchiveObservedEvent
from netbox_archive.reconciliation import get_latest_reconciliation_run_payload
from netbox_archive.verification import build_archive_report
from netbox_archive.verification import verify_archive_health

from .serializers import ArchivedDeletionBulkDisposeInputSerializer
from .serializers import ArchivedDeletionBulkLegalHoldInputSerializer
from .serializers import ArchivedDeletionSerializer
from .serializers import ArchiveCaptureFailureSerializer

__all__ = (
    "ArchivedDeletionBulkDisposeAPIView",
    "ArchivedDeletionBulkLegalHoldAPIView",
    "ArchivedDeletionViewSet",
    "ArchiveCaptureFailureViewSet",
    "ArchiveObservedEventsAPIView",
    "ComplianceSummaryAPIView",
    "ReconciliationRunSummaryAPIView",
)


class ArchiveCaptureFailureLogPermission(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_perm("netbox_archive.view_log_archivecapturefailure")
        )


class ArchivedDeletionViewSet(NetBoxReadOnlyModelViewSet):
    queryset = ArchivedDeletion.objects.all()
    serializer_class = ArchivedDeletionSerializer


class ArchivedDeletionBulkLegalHoldAPIView(APIView):
    """
    POST JSON: ``ids`` (list of archive PKs), ``legal_hold`` (bool), ``reason`` (str).
    Requires ``netbox_archive.manage_legal_hold_archiveddeletion``. Actor is the API user.
    """

    permission_classes = (IsAuthenticated,)

    def post(self, request: Request) -> Response:
        if not request.user.has_perm("netbox_archive.manage_legal_hold_archiveddeletion"):
            raise PermissionDenied("You do not have permission to manage legal holds.")

        ser = ArchivedDeletionBulkLegalHoldInputSerializer(data=request.data)
        if not ser.is_valid():
            return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

        ids = ser.validated_data["ids"]
        legal_hold = ser.validated_data["legal_hold"]
        reason = ser.validated_data["reason"].strip()
        if not reason:
            return Response(
                {"reason": ["This field may not be blank."]}, status=status.HTTP_400_BAD_REQUEST
            )

        actor = request.user.get_username()
        result = set_archived_deletion_legal_hold(
            record_pks=ids,
            legal_hold=legal_hold,
            actor=actor,
            reason=reason,
        )
        action = "applied" if legal_hold else "released"
        return Response(
            {
                "updated_records": result.updated_records,
                "action": action,
                "legal_hold": legal_hold,
            },
            status=status.HTTP_200_OK,
        )


class ArchivedDeletionBulkDisposeAPIView(APIView):
    """
    POST JSON: ``ids``, ``approved_by``, ``disposed_by``, ``reason``, optional ``dry_run``.
    Requires ``approve_disposal_archiveddeletion`` and ``delete_archiveddeletion``.
    Only pending-disposal rows not on hold are disposed (same as CLI).
    """

    permission_classes = (IsAuthenticated,)

    def post(self, request: Request) -> Response:
        if not request.user.has_perms(
            (
                "netbox_archive.approve_disposal_archiveddeletion",
                "netbox_archive.delete_archiveddeletion",
            )
        ):
            raise PermissionDenied("You do not have permission to dispose archived deletions.")

        ser = ArchivedDeletionBulkDisposeInputSerializer(data=request.data)
        if not ser.is_valid():
            return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

        ids = ser.validated_data["ids"]
        approved_by = ser.validated_data["approved_by"].strip()
        disposed_by = ser.validated_data["disposed_by"].strip()
        reason = ser.validated_data["reason"].strip()
        dry_run = ser.validated_data["dry_run"]

        try:
            result = dispose_archived_deletions(
                record_pks=ids,
                all_pending=False,
                approved_by=approved_by,
                disposal_reason=reason,
                disposed_by=disposed_by,
                dry_run=dry_run,
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        return Response(
            {
                "candidate_records": result.candidate_records,
                "disposed_records": result.disposed_records,
                "skipped_held_records": result.skipped_held_records,
                "dry_run": result.dry_run,
            },
            status=status.HTTP_200_OK,
        )


class ArchiveCaptureFailureViewSet(ReadOnlyModelViewSet[ArchiveCaptureFailure]):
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


class ReconciliationRunSummaryAPIView(APIView):
    """
    Latest summary persisted by ``reconcile_archived_deletions`` (same shape as ``--format json`` stdout).
    """

    permission_classes = (IsAuthenticated,)

    def get(self, request: Request) -> Response:
        if not request.user.has_perm("netbox_archive.view_archiveddeletion"):
            raise PermissionDenied("You do not have permission to view reconciliation summaries.")

        payload = get_latest_reconciliation_run_payload()
        if payload is None:
            return Response(
                {"detail": "No reconciliation run has been persisted yet."},
                status=404,
            )
        return Response(payload)
