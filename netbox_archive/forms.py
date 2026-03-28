from __future__ import annotations

from django import forms
from django.contrib.contenttypes.models import ContentType
from django.utils.translation import gettext_lazy as _

from utilities.forms import FilterForm

from netbox_archive.models import ArchiveCaptureFailure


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
