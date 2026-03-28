from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from netbox_archive.export import export_archived_deletions_package
from netbox_archive.retention import normalize_nonnegative_int


class Command(BaseCommand):
    help = "Export archived deletion evidence packages with JSON payloads, CSV summaries, and a manifest."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--output-dir",
            required=True,
            help="Directory where the export package files will be written.",
        )
        parser.add_argument(
            "--days",
            type=int,
            help="Restrict the export package to records created within the last N days.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        result = export_archived_deletions_package(
            output_dir=options["output_dir"],
            days=normalize_nonnegative_int(
                options.get("days"), setting_name="days", log_invalid=False
            ),
        )
        self.stdout.write(f"Exported evidence package to: {result.output_dir}")
        self.stdout.write(f"Manifest: {result.manifest_path}")
        self.stdout.write(f"Record count: {result.record_count}")
        self.stdout.write(f"Overall package hash: {result.overall_package_hash}")
