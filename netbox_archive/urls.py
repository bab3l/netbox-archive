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
        "reconciliation/",
        views.ReconciliationSummaryView.as_view(),
        name="reconciliation_summary",
    ),
    path(
        "archived-deletions/",
        views.ArchivedDeletionListView.as_view(),
        name="archiveddeletion_list",
    ),
    path(
        "archived-deletions/bulk-legal-hold/",
        views.ArchivedDeletionBulkLegalHoldView.as_view(),
        name="archiveddeletion_bulk_legal_hold",
    ),
    path(
        "archived-deletions/bulk-dispose/",
        views.ArchivedDeletionBulkDisposeView.as_view(),
        name="archiveddeletion_bulk_dispose",
    ),
    path(
        "archived-deletions/<int:pk>/",
        views.ArchivedDeletionView.as_view(),
        name="archiveddeletion",
    ),
    path(
        "archived-deletions/<int:pk>/legal-hold/",
        views.ArchivedDeletionLegalHoldView.as_view(),
        name="archiveddeletion_legal_hold",
    ),
    path(
        "archived-deletions/<int:pk>/dispose/",
        views.ArchivedDeletionDisposeView.as_view(),
        name="archiveddeletion_dispose",
    ),
    path(
        "archived-deletions/<int:pk>/export.zip",
        views.ArchivedDeletionExportZipView.as_view(),
        name="archiveddeletion_export_zip",
    ),
    path(
        "export/evidence-package.zip",
        views.ExportEvidencePackageZipView.as_view(),
        name="export_evidence_package",
    ),
    path(
        "capture-failures/",
        views.ArchiveCaptureFailureListView.as_view(),
        name="archivecapturefailure_list",
    ),
    path(
        "capture-failures/<int:pk>/",
        views.ArchiveCaptureFailureView.as_view(),
        name="archivecapturefailure",
    ),
]
