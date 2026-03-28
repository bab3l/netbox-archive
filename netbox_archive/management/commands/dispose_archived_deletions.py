from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from netbox_archive.disposal import dispose_archived_deletions


class Command(BaseCommand):
    help = "Dispose of archived deletion records that have already been marked pending disposal."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--pk",
            action="append",
            type=int,
            help="Restrict disposal to one or more archived deletion primary keys.",
        )
        parser.add_argument(
            "--all-pending",
            action="store_true",
            help="Dispose all pending archived deletion records that are not on legal hold.",
        )
        parser.add_argument(
            "--approved-by",
            required=True,
            help="Record the approver responsible for authorizing disposal.",
        )
        parser.add_argument(
            "--disposed-by",
            required=True,
            help="Record the operator executing disposal. Must differ from the approver.",
        )
        parser.add_argument(
            "--reason",
            required=True,
            help="Document the reason for disposal.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report pending records that would be disposed without deleting them.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        record_pks = options.get("pk") or []
        if not record_pks and not options.get("all_pending"):
            raise CommandError("Specify at least one --pk or use --all-pending.")

        try:
            result = dispose_archived_deletions(
                record_pks=record_pks,
                all_pending=options.get("all_pending", False),
                approved_by=options["approved_by"],
                disposal_reason=options["reason"],
                disposed_by=options["disposed_by"],
                dry_run=options.get("dry_run", False),
            )
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        if result.skipped_held_records:
            self.stdout.write(
                f"Legal hold records skipped during disposal: {result.skipped_held_records}"
            )

        if result.dry_run:
            self.stdout.write(
                f"Dry run: {result.candidate_records} archived deletion record(s) would be disposed."
            )
            return

        if result.disposed_records:
            self.stdout.write(f"Disposed {result.disposed_records} archived deletion record(s).")
            return

        self.stdout.write("No pending archived deletion records matched the requested scope.")
