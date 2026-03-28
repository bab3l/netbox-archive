from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from netbox_archive.legal_hold import set_archived_deletion_legal_hold


class Command(BaseCommand):
    help = "Apply or release legal hold for archived deletion records and record an audit entry."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--pk",
            action="append",
            type=int,
            required=True,
            help="One or more archived deletion primary keys to update.",
        )
        action_group = parser.add_mutually_exclusive_group(required=True)
        action_group.add_argument(
            "--hold",
            action="store_true",
            help="Apply legal hold to the selected archived deletions.",
        )
        action_group.add_argument(
            "--release",
            action="store_true",
            help="Release legal hold from the selected archived deletions.",
        )
        parser.add_argument(
            "--actor",
            required=True,
            help="Record the actor responsible for the legal-hold change.",
        )
        parser.add_argument(
            "--reason",
            required=True,
            help="Record the reason for applying or releasing legal hold.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        record_pks = options.get("pk") or []
        if not record_pks:
            raise CommandError("Specify at least one --pk value.")

        result = set_archived_deletion_legal_hold(
            record_pks=record_pks,
            legal_hold=options.get("hold", False),
            actor=options["actor"],
            reason=options["reason"],
        )
        if not result.updated_records:
            self.stdout.write("No archived deletion records matched the requested scope.")
            return

        action_label = "Applied" if options.get("hold", False) else "Released"
        self.stdout.write(
            f"{action_label} legal hold for {result.updated_records} archived deletion record(s)."
        )
