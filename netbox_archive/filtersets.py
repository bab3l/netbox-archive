from __future__ import annotations

from typing import Any

import django_filters
from django.db.models import Q
from django.db.models import QuerySet

from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchivedDeletion


class ArchivedDeletionFilterSet(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search", label="Search")
    retention_disposition = django_filters.CharFilter(
        method="filter_retention_disposition",
        label="Retention disposition",
    )
    legal_hold = django_filters.CharFilter(method="filter_legal_hold", label="Legal hold")
    retention_class = django_filters.CharFilter(
        method="filter_retention_class",
        label="Retention class",
    )

    class Meta:
        model = ArchivedDeletion
        fields = ()

    def search(self, queryset: QuerySet[Any], name: str, value: str) -> QuerySet[Any]:
        if not value:
            return queryset
        return queryset.filter(
            Q(object_repr__icontains=value)
            | Q(object_id__icontains=value)
            | Q(username__icontains=value)
        )

    def filter_retention_disposition(
        self, queryset: QuerySet[Any], name: str, value: str
    ) -> QuerySet[Any]:
        if not value:
            return queryset
        return queryset.filter(retention_disposition=value)

    def filter_retention_class(
        self, queryset: QuerySet[Any], name: str, value: str
    ) -> QuerySet[Any]:
        if not value:
            return queryset
        return queryset.filter(retention_class=value)

    def filter_legal_hold(self, queryset: QuerySet[Any], name: str, value: str) -> QuerySet[Any]:
        if value == "true":
            return queryset.filter(legal_hold=True)
        if value == "false":
            return queryset.filter(legal_hold=False)
        return queryset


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

    def search(self, queryset: QuerySet[Any], name: str, value: str) -> QuerySet[Any]:
        if not value:
            return queryset
        return queryset.filter(
            Q(object_id__icontains=value)
            | Q(object_type_label__icontains=value)
            | Q(failure_message__icontains=value)
            | Q(event_type__icontains=value)
        )

    def filter_resolved(
        self, queryset: QuerySet[Any], name: str, value: bool | None
    ) -> QuerySet[Any]:
        if value is True:
            return queryset.filter(resolved_at__isnull=False)
        if value is False:
            return queryset.filter(resolved_at__isnull=True)
        return queryset
