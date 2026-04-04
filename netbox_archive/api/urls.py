from netbox.api.routers import NetBoxRouter
from django.urls import path

from .views import ArchiveCaptureFailureViewSet
from .views import ArchiveObservedEventsAPIView
from .views import ArchivedDeletionBulkDisposeAPIView
from .views import ArchivedDeletionBulkLegalHoldAPIView
from .views import ComplianceSummaryAPIView
from .views import ReconciliationRunSummaryAPIView
from .views import ArchivedDeletionViewSet

app_name = "netbox_archive-api"

router = NetBoxRouter()
router.register("archived-deletions", ArchivedDeletionViewSet)
router.register("archive-capture-failures", ArchiveCaptureFailureViewSet)

urlpatterns = [
    path(
        "archived-deletions/bulk-legal-hold/",
        ArchivedDeletionBulkLegalHoldAPIView.as_view(),
        name="archiveddeletion-bulk-legal-hold",
    ),
    path(
        "archived-deletions/bulk-dispose/",
        ArchivedDeletionBulkDisposeAPIView.as_view(),
        name="archiveddeletion-bulk-dispose",
    ),
    path("compliance-summary/", ComplianceSummaryAPIView.as_view(), name="compliance-summary"),
    path(
        "reconciliation-summary/",
        ReconciliationRunSummaryAPIView.as_view(),
        name="reconciliation-summary",
    ),
    path(
        "observed-events/",
        ArchiveObservedEventsAPIView.as_view(),
        name="archive-observed-events",
    ),
    *router.urls,
]
