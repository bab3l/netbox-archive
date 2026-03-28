from netbox.api.routers import NetBoxRouter
from django.urls import path

from .views import ArchiveCaptureFailureViewSet
from .views import ArchiveObservedEventsAPIView
from .views import ComplianceSummaryAPIView
from .views import ArchivedDeletionViewSet

app_name = "netbox_archive-api"

router = NetBoxRouter()
router.register("archived-deletions", ArchivedDeletionViewSet)
router.register("archive-capture-failures", ArchiveCaptureFailureViewSet)

urlpatterns = [
    path("compliance-summary/", ComplianceSummaryAPIView.as_view(), name="compliance-summary"),
    path(
        "observed-events/",
        ArchiveObservedEventsAPIView.as_view(),
        name="archive-observed-events",
    ),
    *router.urls,
]
