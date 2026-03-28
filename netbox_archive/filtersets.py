from __future__ import annotations

import django_filters
from django.db.models import Q

from netbox_archive.models import ArchiveCaptureFailure


class ArchiveCaptureFailureFilterSet(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search", label="Search")
    object_id = django_filters.CharFilter(
        field_name="object_id",
        lookup_expr="icontains",
        label="Object ID",
    )
    failure_reason = django_filters.MultipleChoiceFilter(
        choices=ArchiveCaptureFailure.FailureReason.choices,
        conjoined=False,
    )
    request_id = django_filters.UUIDFilter(label="Request ID")
    resolved = django_filters.BooleanFilter(method="filter_resolved", label="Resolved")
    created_after = django_filters.IsoDateTimeFilter(
        field_name="created_at",
        lookup_expr="gte",
        label="Created after",
    )
    created_before = django_filters.IsoDateTimeFilter(
        field_name="created_at",
        lookup_expr="lte",
        label="Created before",
    )

    class Meta:
        model = ArchiveCaptureFailure
        fields = ("object_type",)

    def search(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            Q(object_id__icontains=value)
            | Q(object_type_label__icontains=value)
            | Q(failure_message__icontains=value)
            | Q(event_type__icontains=value)
        )

    def filter_resolved(self, queryset, name, value):
        if value is True:
            return queryset.filter(resolved_at__isnull=False)
        if value is False:
            return queryset.filter(resolved_at__isnull=True)
        return queryset
