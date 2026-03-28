from typing import Any

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.views.generic import TemplateView
from netbox.views import generic

from .filtersets import ArchiveCaptureFailureFilterSet
from .forms import ArchiveCaptureFailureFilterForm
from .models import ArchivedDeletion
from .models import ArchiveCaptureFailure
from .tables import ArchivedDeletionTable
from .tables import ArchiveCaptureFailureTable
from .verification import build_archive_report
from .verification import verify_archive_health


class ArchivedDeletionListView(generic.ObjectListView):
    queryset = ArchivedDeletion.objects.all()
    table = ArchivedDeletionTable
    template_name = "netbox_archive/archiveddeletion_list.html"


class ArchivedDeletionView(generic.ObjectView):
    queryset = ArchivedDeletion.objects.all()


class ArchiveCaptureFailureListView(generic.ObjectListView):
    queryset = ArchiveCaptureFailure.objects.all()
    table = ArchiveCaptureFailureTable
    filterset = ArchiveCaptureFailureFilterSet
    filterset_form = ArchiveCaptureFailureFilterForm
    template_name = "netbox_archive/archivecapturefailure_list.html"

    def get_required_permission(self):
        return "netbox_archive.view_log_archivecapturefailure"


class ArchiveCaptureFailureView(generic.ObjectView):
    queryset = ArchiveCaptureFailure.objects.all()
    template_name = "netbox_archive/archivecapturefailure.html"

    def get_required_permission(self):
        return "netbox_archive.view_log_archivecapturefailure"


class ComplianceDashboardView(PermissionRequiredMixin, TemplateView):
    permission_required = "netbox_archive.verify_archiveddeletion"
    raise_exception = True
    template_name = "netbox_archive/compliance_dashboard.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        verification_summary = verify_archive_health()
        archive_report = build_archive_report()
        context.update(
            {
                "verification_summary": verification_summary,
                "archive_report": archive_report,
                "pending_disposal_count": archive_report.archived_deletions_by_disposition.get(
                    "pending-disposal", 0
                ),
                "recent_findings": verification_summary.findings[:10],
            }
        )
        return context
