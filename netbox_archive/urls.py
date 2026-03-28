from django.urls import path

from . import views

app_name = "netbox_archive"

urlpatterns = [
    path(
        "compliance/",
        views.ComplianceDashboardView.as_view(),
        name="compliance_dashboard",
    ),
    path(
        "archived-deletions/",
        views.ArchivedDeletionListView.as_view(),
        name="archiveddeletion_list",
    ),
    path(
        "archived-deletions/<int:pk>/",
        views.ArchivedDeletionView.as_view(),
        name="archiveddeletion",
    ),
]
