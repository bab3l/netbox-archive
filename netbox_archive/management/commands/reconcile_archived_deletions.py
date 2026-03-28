from __future__ import annotations

from collections import Counter
from datetime import timedelta
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from netbox_archive.models import ArchiveCaptureFailure, ArchivedDeletion


class Command(BaseCommand):
    help = "Summarize archived deletions and unresolved capture failures for reconciliation."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--days",
            type=int,
            help="Restrict reconciliation to records created within the last N days.",
        )
        parser.add_argument(
            "--fail-on-unresolved",
            action="store_true",
            help="Return a non-zero exit code if unresolved capture failures exist.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        archived_deletions = ArchivedDeletion.objects.all()
        capture_failures = ArchiveCaptureFailure.objects.all()

        days = options.get("days")
        if days is not None:
            cutoff = timezone.now() - timedelta(days=days)
            archived_deletions = archived_deletions.filter(captured_at__gte=cutoff)
            capture_failures = capture_failures.filter(created_at__gte=cutoff)
            self.stdout.write(f"Reconciling the last {days} day(s).")
        else:
            self.stdout.write("Reconciling all archived deletions and capture failures.")

        unresolved_failures = capture_failures.filter(resolved_at__isnull=True)
        failure_reason_counts = Counter(
            unresolved_failures.values_list("failure_reason", flat=True)
        )

        self.stdout.write(f"Archived deletions: {archived_deletions.count()}")
        self.stdout.write(f"Capture failures: {capture_failures.count()}")
        self.stdout.write(f"Unresolved capture failures: {unresolved_failures.count()}")
        for failure_reason, count in sorted(failure_reason_counts.items()):
            self.stdout.write(f" - {failure_reason}: {count}")

        if unresolved_failures.exists() and options.get("fail_on_unresolved"):
            raise CommandError(
                f"{unresolved_failures.count()} unresolved archive capture failure(s) detected."
            )
