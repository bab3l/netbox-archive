from __future__ import annotations

from django import forms
from django.contrib.contenttypes.models import ContentType
from django.forms import ModelMultipleChoiceField
from django.forms import MultipleHiddenInput
from django.utils.translation import gettext_lazy as _

from utilities.forms import FilterForm

from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchivedDeletion


class ArchivedDeletionFilterForm(FilterForm):
    field_order = ("q", "retention_disposition", "legal_hold", "retention_class")

    q = forms.CharField(required=False, label=_("Search"))
    retention_disposition = forms.ChoiceField(
        label=_("Retention disposition"),
        choices=[("", _("All"))] + list(ArchivedDeletion.RetentionDisposition.choices),
        required=False,
    )
    legal_hold = forms.ChoiceField(
        label=_("Legal hold"),
        choices=[
            ("", _("All")),
            ("true", _("Yes")),
            ("false", _("No")),
        ],
        required=False,
    )
    retention_class = forms.ChoiceField(
        label=_("Retention class"),
        choices=[("", _("All"))] + list(ArchivedDeletion.RetentionClass.choices),
        required=False,
    )


class ArchivedDeletionLegalHoldForm(forms.Form):
    ACTION_HOLD = "hold"
    ACTION_RELEASE = "release"

    action = forms.ChoiceField(
        label=_("Action"),
        choices=[
            (ACTION_HOLD, _("Apply legal hold")),
            (ACTION_RELEASE, _("Release legal hold")),
        ],
        widget=forms.RadioSelect,
    )
    reason = forms.CharField(
        label=_("Reason"),
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class ArchivedDeletionBulkLegalHoldForm(forms.Form):
    """Bulk legal hold / release (list UI and bulk POST)."""

    pk = ModelMultipleChoiceField(
        queryset=ArchivedDeletion.objects.all(),
        widget=MultipleHiddenInput(),
    )
    action = forms.ChoiceField(
        label=_("Action"),
        choices=[
            ("hold", _("Apply legal hold")),
            ("release", _("Release legal hold")),
        ],
        widget=forms.RadioSelect,
    )
    reason = forms.CharField(
        label=_("Reason"),
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class ArchivedDeletionBulkDisposeForm(forms.Form):
    """Bulk disposal for pending-disposal rows (list UI and bulk POST)."""

    pk = ModelMultipleChoiceField(
        queryset=ArchivedDeletion.objects.all(),
        widget=MultipleHiddenInput(),
    )
    approved_by = forms.CharField(
        label=_("Approver identity"),
        max_length=150,
        help_text=_("Recorded on the disposal ledger; must differ from the operator."),
    )
    disposed_by = forms.CharField(
        label=_("Operator identity"),
        max_length=150,
        help_text=_("Recorded as the party executing disposal; must differ from the approver."),
    )
    reason = forms.CharField(
        label=_("Disposal reason"),
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    dry_run = forms.BooleanField(
        label=_("Dry run (report only, do not dispose)"),
        required=False,
        initial=False,
    )


class ArchivedDeletionDisposeForm(forms.Form):
    approved_by = forms.CharField(
        label=_("Approver identity"),
        max_length=150,
        help_text=_("Recorded on the disposal ledger; must differ from the operator."),
    )
    disposed_by = forms.CharField(
        label=_("Operator identity"),
        max_length=150,
        help_text=_("Recorded as the party executing disposal; must differ from the approver."),
    )
    reason = forms.CharField(
        label=_("Disposal reason"),
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    dry_run = forms.BooleanField(
        label=_("Dry run (report only, do not dispose)"),
        required=False,
        initial=False,
    )


class ArchiveCaptureFailureFilterForm(FilterForm):
    object_type = forms.ModelChoiceField(
        label=_("Object type"),
        queryset=ContentType.objects.order_by("app_label", "model"),
        required=False,
    )
    object_id = forms.CharField(label=_("Object ID contains"), required=False)
    failure_reason = forms.MultipleChoiceField(
        choices=ArchiveCaptureFailure.FailureReason.choices,
        required=False,
    )
    request_id = forms.UUIDField(required=False)
    resolved = forms.NullBooleanField(
        label=_("Resolved"),
        required=False,
    )
    created_after = forms.DateTimeField(
        label=_("Created after"),
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "YYYY-MM-DD HH:MM:SS"}),
    )
    created_before = forms.DateTimeField(
        label=_("Created before"),
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "YYYY-MM-DD HH:MM:SS"}),
    )
