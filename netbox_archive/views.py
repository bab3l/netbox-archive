import json
from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpResponse
from django.http import HttpResponseBase
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView
from netbox.views import generic
from utilities.views import GetReturnURLMixin

from .disposal import dispose_archived_deletions
from .export import export_archived_deletions_zip
from .filtersets import ArchivedDeletionFilterSet
from .filtersets import ArchiveCaptureFailureFilterSet
from .forms import ArchivedDeletionBulkDisposeForm
from .forms import ArchivedDeletionBulkLegalHoldForm
from .forms import ArchivedDeletionDisposeForm
from .forms import ArchivedDeletionFilterForm
from .forms import ArchivedDeletionLegalHoldForm
from .forms import ArchiveCaptureFailureFilterForm
from .legal_hold import set_archived_deletion_legal_hold
from .models import ArchivedDeletion
from .models import ArchiveCaptureFailure
from .reconciliation import get_latest_reconciliation_run_payload
from .retention import normalize_nonnegative_int
from .tables import ArchivedDeletionTable
from .tables import ArchiveCaptureFailureTable
from .verification import build_archive_report
from .verification import verify_archive_health


class ArchivedDeletionListView(generic.ObjectListView):
    queryset = ArchivedDeletion.objects.all()
    table = ArchivedDeletionTable
    filterset = ArchivedDeletionFilterSet
    filterset_form = ArchivedDeletionFilterForm
    template_name = "netbox_archive/archiveddeletion_list.html"

    def get_permitted_actions(self, user: Any, model: Any = None) -> list[str]:
        permitted = list(super().get_permitted_actions(user, model))
        if user.has_perm("netbox_archive.manage_legal_hold_archiveddeletion"):
            permitted.append("bulk_legal_hold")
        if user.has_perms(
            (
                "netbox_archive.approve_disposal_archiveddeletion",
                "netbox_archive.delete_archiveddeletion",
            )
        ):
            permitted.append("bulk_dispose")
        return permitted


class ArchivedDeletionBulkLegalHoldView(GetReturnURLMixin, PermissionRequiredMixin, View):
    """Select rows on the list, then apply or release legal hold in one step."""

    permission_required = "netbox_archive.manage_legal_hold_archiveddeletion"
    raise_exception = True
    queryset = ArchivedDeletion.objects.all()
    filterset = ArchivedDeletionFilterSet
    table_class = ArchivedDeletionTable
    template_name = "netbox_archive/archiveddeletion_bulk_legal_hold.html"
    default_return_url = "plugins:netbox_archive:archiveddeletion_list"

    def get(self, request: Any, *args: Any, **kwargs: Any) -> HttpResponseBase:
        return redirect(self.get_return_url(request))

    def post(self, request: Any, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if request.POST.get("_all") and self.filterset is not None:
            filtered = self.filterset(
                request.GET,
                self.queryset,
                request=request,
            ).qs
            pk_list = list(filtered.values_list("pk", flat=True))
        else:
            pk_list = [int(x) for x in request.POST.getlist("pk") if str(x).isdigit()]

        if not pk_list:
            messages.warning(request, _("No archived deletions were selected."))
            return redirect(self.get_return_url(request))

        selected = self.queryset.filter(pk__in=pk_list)
        if "_apply" in request.POST:
            form = ArchivedDeletionBulkLegalHoldForm(request.POST)
            if form.is_valid():
                action = form.cleaned_data["action"]
                reason = form.cleaned_data["reason"].strip()
                legal_hold = action == "hold"
                actor = request.user.get_username()
                pks = [o.pk for o in form.cleaned_data["pk"]]
                result = set_archived_deletion_legal_hold(
                    record_pks=pks,
                    legal_hold=legal_hold,
                    actor=actor,
                    reason=reason,
                )
                if result.updated_records == 0:
                    messages.warning(request, _("No archive rows were updated."))
                elif legal_hold:
                    messages.success(
                        request,
                        _("Legal hold applied to %(n)s record(s).") % {"n": result.updated_records},
                    )
                else:
                    messages.success(
                        request,
                        _("Legal hold released on %(n)s record(s).")
                        % {"n": result.updated_records},
                    )
                return redirect(self.get_return_url(request))
            retry_pks = [int(x) for x in request.POST.getlist("pk") if str(x).isdigit()]
            selected = self.queryset.filter(pk__in=retry_pks) if retry_pks else selected
        else:
            form = ArchivedDeletionBulkLegalHoldForm(initial={"pk": selected})

        table = self.table_class(selected, user=request.user)
        table.configure(request)
        return render(
            request,
            self.template_name,
            {
                "model": ArchivedDeletion,
                "form": form,
                "table": table,
                "return_url": self.get_return_url(request),
            },
        )


class ArchivedDeletionBulkDisposeView(GetReturnURLMixin, PermissionRequiredMixin, View):
    """Select pending-disposal rows on the list, then dispose with SoD fields."""

    permission_required = (
        "netbox_archive.approve_disposal_archiveddeletion",
        "netbox_archive.delete_archiveddeletion",
    )
    raise_exception = True
    queryset = ArchivedDeletion.objects.all()
    filterset = ArchivedDeletionFilterSet
    table_class = ArchivedDeletionTable
    template_name = "netbox_archive/archiveddeletion_bulk_dispose.html"
    default_return_url = "plugins:netbox_archive:archiveddeletion_list"

    def get(self, request: Any, *args: Any, **kwargs: Any) -> HttpResponseBase:
        return redirect(self.get_return_url(request))

    def post(self, request: Any, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if request.POST.get("_all") and self.filterset is not None:
            filtered = self.filterset(
                request.GET,
                self.queryset,
                request=request,
            ).qs
            pk_list = list(filtered.values_list("pk", flat=True))
        else:
            pk_list = [int(x) for x in request.POST.getlist("pk") if str(x).isdigit()]

        if not pk_list:
            messages.warning(request, _("No archived deletions were selected."))
            return redirect(self.get_return_url(request))

        selected = self.queryset.filter(pk__in=pk_list)
        if "_apply" in request.POST:
            form = ArchivedDeletionBulkDisposeForm(request.POST)
            if form.is_valid():
                pks = [o.pk for o in form.cleaned_data["pk"]]
                approved_by = form.cleaned_data["approved_by"].strip()
                disposed_by = form.cleaned_data["disposed_by"].strip()
                reason = form.cleaned_data["reason"].strip()
                dry_run = form.cleaned_data["dry_run"]
                try:
                    result = dispose_archived_deletions(
                        record_pks=pks,
                        all_pending=False,
                        approved_by=approved_by,
                        disposal_reason=reason,
                        disposed_by=disposed_by,
                        dry_run=dry_run,
                    )
                except ValueError as exc:
                    messages.error(request, str(exc))
                    retry_pks = [int(x) for x in request.POST.getlist("pk") if str(x).isdigit()]
                    selected = self.queryset.filter(pk__in=retry_pks) if retry_pks else selected
                else:
                    if dry_run:
                        messages.info(
                            request,
                            _("Dry run: %(n)s record(s) would be disposed (held skipped: %(h)s).")
                            % {"n": result.candidate_records, "h": result.skipped_held_records},
                        )
                        return redirect(self.get_return_url(request))

                    if result.disposed_records:
                        messages.success(
                            request,
                            _("Disposed %(n)s archived deletion record(s).")
                            % {"n": result.disposed_records},
                        )
                    elif result.skipped_held_records and not result.candidate_records:
                        messages.warning(
                            request,
                            _(
                                "No eligible rows: selected records are not pending disposal "
                                "or are on legal hold."
                            ),
                        )
                    else:
                        messages.warning(
                            request,
                            _("No pending archived deletion records matched the request."),
                        )
                    return redirect(self.get_return_url(request))
            else:
                retry_pks = [int(x) for x in request.POST.getlist("pk") if str(x).isdigit()]
                selected = self.queryset.filter(pk__in=retry_pks) if retry_pks else selected
        else:
            form = ArchivedDeletionBulkDisposeForm(initial={"pk": selected})

        table = self.table_class(selected, user=request.user)
        table.configure(request)
        return render(
            request,
            self.template_name,
            {
                "model": ArchivedDeletion,
                "form": form,
                "table": table,
                "return_url": self.get_return_url(request),
            },
        )


class ArchivedDeletionView(generic.ObjectView):
    queryset = ArchivedDeletion.objects.all()
    template_name = "netbox_archive/archiveddeletion.html"


class ArchiveCaptureFailureListView(generic.ObjectListView):
    queryset = ArchiveCaptureFailure.objects.all()
    table = ArchiveCaptureFailureTable
    filterset = ArchiveCaptureFailureFilterSet
    filterset_form = ArchiveCaptureFailureFilterForm
    template_name = "netbox_archive/archivecapturefailure_list.html"

    def get_required_permission(self) -> str:
        return "netbox_archive.view_log_archivecapturefailure"


class ArchiveCaptureFailureView(generic.ObjectView):
    queryset = ArchiveCaptureFailure.objects.all()
    template_name = "netbox_archive/archivecapturefailure.html"

    def get_required_permission(self) -> str:
        return "netbox_archive.view_log_archivecapturefailure"


class ReconciliationSummaryView(PermissionRequiredMixin, TemplateView):
    permission_required = "netbox_archive.view_archiveddeletion"
    raise_exception = True
    template_name = "netbox_archive/reconciliation_summary.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        payload = get_latest_reconciliation_run_payload()
        context["reconciliation_payload"] = payload
        summary = payload["summary"] if payload else None
        context["summary"] = summary
        context["summary_json"] = (
            json.dumps(summary, indent=2, sort_keys=True) if summary is not None else ""
        )
        oc = (summary or {}).get("objectchange_reconciliation")
        context["objectchange_reconciliation"] = oc
        return context


class ComplianceDashboardView(PermissionRequiredMixin, TemplateView):
    permission_required = "netbox_archive.verify_archiveddeletion"
    raise_exception = True
    template_name = "netbox_archive/compliance_dashboard.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        verification_summary = verify_archive_health()
        archive_report = build_archive_report()
        request = self.request
        context.update(
            {
                "verification_summary": verification_summary,
                "archive_report": archive_report,
                "pending_disposal_count": archive_report.archived_deletions_by_disposition.get(
                    "pending-disposal", 0
                ),
                "recent_findings": verification_summary.findings[:10],
                "can_export_evidence": request.user.has_perm(
                    "netbox_archive.export_archiveddeletion"
                ),
            }
        )
        return context


class ArchivedDeletionLegalHoldView(PermissionRequiredMixin, View):
    permission_required = "netbox_archive.manage_legal_hold_archiveddeletion"
    raise_exception = True

    def post(self, request: Any, pk: int, *args: Any, **kwargs: Any) -> HttpResponseBase:
        archived = get_object_or_404(ArchivedDeletion.objects.all(), pk=pk)
        form = ArchivedDeletionLegalHoldForm(request.POST)
        if not form.is_valid():
            for _field, errs in form.errors.items():
                for err in errs:
                    messages.error(request, str(err))
            return redirect(archived)

        action = form.cleaned_data["action"]
        reason = form.cleaned_data["reason"].strip()
        legal_hold = action == ArchivedDeletionLegalHoldForm.ACTION_HOLD
        actor = request.user.get_username()
        result = set_archived_deletion_legal_hold(
            record_pks=[archived.pk],
            legal_hold=legal_hold,
            actor=actor,
            reason=reason,
        )
        if result.updated_records == 0:
            messages.warning(request, _("No archive row was updated."))
        elif legal_hold:
            messages.success(request, _("Legal hold applied."))
        else:
            messages.success(request, _("Legal hold released."))
        return redirect(archived)


class ArchivedDeletionDisposeView(PermissionRequiredMixin, View):
    permission_required = (
        "netbox_archive.approve_disposal_archiveddeletion",
        "netbox_archive.delete_archiveddeletion",
    )
    raise_exception = True

    def post(self, request: Any, pk: int, *args: Any, **kwargs: Any) -> HttpResponseBase:
        archived = get_object_or_404(ArchivedDeletion.objects.all(), pk=pk)
        if archived.retention_disposition != ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL:
            messages.error(
                request,
                _("Disposal from the UI is only available for pending-disposal records."),
            )
            return redirect(archived)
        if archived.legal_hold:
            messages.error(
                request,
                _("Cannot dispose a record that is on legal hold."),
            )
            return redirect(archived)

        form = ArchivedDeletionDisposeForm(request.POST)
        if not form.is_valid():
            for _field, errs in form.errors.items():
                for err in errs:
                    messages.error(request, str(err))
            return redirect(archived)

        approved_by = form.cleaned_data["approved_by"].strip()
        disposed_by = form.cleaned_data["disposed_by"].strip()
        reason = form.cleaned_data["reason"].strip()
        dry_run = form.cleaned_data["dry_run"]

        try:
            result = dispose_archived_deletions(
                record_pks=[archived.pk],
                all_pending=False,
                approved_by=approved_by,
                disposal_reason=reason,
                disposed_by=disposed_by,
                dry_run=dry_run,
            )
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect(archived)

        if dry_run:
            messages.info(
                request,
                _("Dry run: %(n)s record(s) would be disposed (held skipped: %(h)s).")
                % {"n": result.candidate_records, "h": result.skipped_held_records},
            )
            return redirect(archived)

        if result.disposed_records:
            messages.success(
                request,
                _("Disposed %(n)s archived deletion record(s).") % {"n": result.disposed_records},
            )
            return redirect("plugins:netbox_archive:archiveddeletion_list")

        messages.warning(
            request,
            _("No pending archived deletion records matched the request."),
        )
        return redirect(archived)


class ExportEvidencePackageZipView(PermissionRequiredMixin, View):
    permission_required = "netbox_archive.export_archiveddeletion"
    raise_exception = True

    def get(self, request: Any, *args: Any, **kwargs: Any) -> HttpResponse:
        days = normalize_nonnegative_int(
            request.GET.get("days"),
            setting_name="export_days",
            log_invalid=False,
        )
        z = export_archived_deletions_zip(days=days)
        response = HttpResponse(z.data, content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{z.filename}"'
        return response


class ArchivedDeletionExportZipView(PermissionRequiredMixin, View):
    permission_required = "netbox_archive.export_archiveddeletion"
    raise_exception = True

    def get(self, request: Any, pk: int, *args: Any, **kwargs: Any) -> HttpResponse:
        archived = get_object_or_404(ArchivedDeletion.objects.all(), pk=pk)
        days = normalize_nonnegative_int(
            request.GET.get("days"),
            setting_name="export_days",
            log_invalid=False,
        )
        z = export_archived_deletions_zip(days=days, record_pks=[archived.pk])
        response = HttpResponse(z.data, content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{z.filename}"'
        return response
