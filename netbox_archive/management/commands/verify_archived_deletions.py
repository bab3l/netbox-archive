from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from netbox_archive.models import ArchivedDeletion
from netbox_archive.verification import verify_archive_health


class Command(BaseCommand):
    help = "Verify archived deletion record hashes and optionally persist verification status."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--pk",
            action="append",
            type=int,
            help="Restrict verification to one or more archived deletion primary keys.",
        )
        parser.add_argument(
            "--update-status",
            action="store_true",
            help="Update integrity_status and integrity_verified_at on verified rows.",
        )
        provenance_group = parser.add_mutually_exclusive_group()
        provenance_group.add_argument(
            "--strict-provenance",
            action="store_true",
            help=(
                "Treat literal unavailable provenance sentinels as governance failures "
                "(overrides PLUGINS_CONFIG for this run)."
            ),
        )
        provenance_group.add_argument(
            "--no-strict-provenance",
            action="store_true",
            help="Disable strict provenance for this run even if enabled in PLUGINS_CONFIG.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if options.get("strict_provenance"):
            strict_provenance = True
        elif options.get("no_strict_provenance"):
            strict_provenance = False
        else:
            strict_provenance = None

        summary = verify_archive_health(
            record_pks=options.get("pk"),
            strict_provenance=strict_provenance,
        )

        if options.get("update_status"):
            verification_time = timezone.now()
            for archive_result in summary.archive_results:
                integrity_status = (
                    ArchivedDeletion.IntegrityStatus.VERIFIED
                    if archive_result.passes_integrity
                    else ArchivedDeletion.IntegrityStatus.FAILED
                )
                ArchivedDeletion.objects.filter(pk=archive_result.archived_deletion_pk).update(
                    integrity_status=integrity_status,
                    integrity_verified_at=verification_time,
                )

        for finding in summary.findings:
            self.stdout.write(self.style.ERROR(finding.message))

        self.stdout.write(
            f"Verified {summary.archived_records_checked} archived deletion record(s); "
            f"{summary.archived_record_failures} archive failure(s), "
            f"{summary.disposal_record_failures} disposal failure(s), and "
            f"{summary.unresolved_capture_failures} unresolved capture failure(s)."
        )

        if summary.failure_count:
            raise CommandError("Archive verification detected integrity or governance violations.")
