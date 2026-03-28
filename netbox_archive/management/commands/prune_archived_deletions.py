from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from netbox_archive.retention import prune_archived_deletions


class Command(BaseCommand):
    help = "Prune expired archived deletion records according to plugin retention settings."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--days",
            type=int,
            help="Override retention_days for this run.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report expired archive rows without deleting them.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        result = prune_archived_deletions(
            retention_days=options.get("days"),
            dry_run=options.get("dry_run", False),
        )

        if result.retention_days is None:
            self.stdout.write("Skipping: No retention period specified for archived deletions.")
            return

        self.stdout.write(f"Retention period: {result.retention_days} day(s)")
        self.stdout.write(f"Cut-off time: {result.cutoff}")
        if result.held_records:
            self.stdout.write(f"Legal hold records skipped: {result.held_records}")
        if result.pending_records:
            self.stdout.write(f"Pending disposal records: {result.pending_records}")

        if result.dry_run:
            self.stdout.write(
                "Dry run: "
                f"{result.expired_records} archived deletion record(s) would be marked pending disposal."
            )
            return

        if result.marked_records:
            self.stdout.write(
                f"Marked {result.marked_records} archived deletion record(s) pending disposal."
            )
            return

        self.stdout.write("No expired archived deletion records found.")
