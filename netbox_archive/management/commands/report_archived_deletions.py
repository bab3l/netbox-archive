from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from netbox_archive.retention import normalize_nonnegative_int
from netbox_archive.verification import build_archive_report


class Command(BaseCommand):
    help = "Report archived deletion, disposal, and capture-failure summaries for review."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--days",
            type=int,
            help="Restrict the report to objects created within the last N days.",
        )
        parser.add_argument(
            "--format",
            choices=("text", "json"),
            default="text",
            help="Select human-readable text or machine-readable JSON output.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        days = normalize_nonnegative_int(
            options.get("days"), setting_name="days", log_invalid=False
        )
        report = build_archive_report(days=days)
        if options["format"] == "json":
            self.stdout.write(report.to_json())
            return

        if days is None:
            self.stdout.write("Report window: all archived records")
        else:
            self.stdout.write(f"Report window: last {days} day(s)")

        self.stdout.write(f"Archived deletions: {report.archived_deletions_total}")
        self.stdout.write("Archived deletions by object type:")
        self._write_mapping(report.archived_deletions_by_object_type)
        self.stdout.write("Archived deletions by retention class:")
        self._write_mapping(report.archived_deletions_by_retention_class)
        self.stdout.write("Archived deletions by actor:")
        self._write_mapping(report.archived_deletions_by_actor)
        self.stdout.write("Archived deletions by integrity status:")
        self._write_mapping(report.archived_deletions_by_integrity_status)
        self.stdout.write("Archived deletions by hold status:")
        self._write_mapping(report.archived_deletions_by_hold_status)
        self.stdout.write("Archived deletions by disposition:")
        self._write_mapping(report.archived_deletions_by_disposition)
        self.stdout.write(f"Disposed archived deletions: {report.disposals_total}")
        self.stdout.write("Disposals by object type:")
        self._write_mapping(report.disposals_by_object_type)
        self.stdout.write("Disposals by actor:")
        self._write_mapping(report.disposals_by_actor)
        self.stdout.write(
            f"Archive capture failures: {report.capture_failures_total} "
            f"({report.unresolved_capture_failures} unresolved)"
        )
        self.stdout.write("Capture failures by reason:")
        self._write_mapping(report.capture_failures_by_reason)

    def _write_mapping(self, values: dict[str, int]) -> None:
        if not values:
            self.stdout.write(" - none")
            return
        for label, count in values.items():
            self.stdout.write(f" - {label}: {count}")
