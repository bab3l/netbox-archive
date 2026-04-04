from __future__ import annotations

import json
from collections import Counter
from datetime import timedelta
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from netbox_archive.models import ArchiveCaptureFailure, ArchivedDeletion
from netbox_archive.reconciliation import persist_reconciliation_run_summary
from netbox_archive.reconciliation import run_objectchange_reconciliation


class Command(BaseCommand):
    help = (
        "Summarize archived deletions, unresolved capture failures, and optionally correlate "
        "with NetBox core change log (ObjectChange) delete rows."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--days",
            type=int,
            help="Restrict reconciliation to records within the last N days (recommended).",
        )
        parser.add_argument(
            "--fail-on-unresolved",
            action="store_true",
            help="Return a non-zero exit code if unresolved capture failures exist.",
        )
        parser.add_argument(
            "--objectchange",
            action="store_true",
            help=(
                "Correlate changelog delete rows with archived deletions in the same window. "
                "Requires --days (bounds ObjectChange and archive queries)."
            ),
        )
        parser.add_argument(
            "--proximity-seconds",
            type=int,
            default=300,
            help=(
                "When matching without request_id alignment, max seconds between changelog time "
                "and archive captured_at (default: 300)."
            ),
        )
        parser.add_argument(
            "--fail-on-missing-archive",
            action="store_true",
            help=(
                "With --objectchange: non-zero exit if any changelog delete in the window has no "
                "matching archive row."
            ),
        )
        parser.add_argument(
            "--fail-on-orphan-archive",
            action="store_true",
            help=(
                "With --objectchange: non-zero exit if any archive row in the window has no "
                "matching changelog delete (changelog disabled, pre-migration data, or timing)."
            ),
        )
        parser.add_argument(
            "--format",
            dest="output_format",
            choices=("text", "json"),
            default="text",
            help="Output format (default: text).",
        )
        parser.add_argument(
            "--no-persist",
            action="store_true",
            help="Do not store this run summary in the database (default is to persist for UI/API).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        days = options.get("days")
        output_format = options.get("output_format") or "text"
        use_objectchange = bool(options.get("objectchange"))
        proximity = int(options.get("proximity_seconds") or 300)

        if use_objectchange and days is None:
            raise CommandError("--objectchange requires --days to bound database queries.")

        now = timezone.now()
        archived_deletions = ArchivedDeletion.objects.all()
        capture_failures = ArchiveCaptureFailure.objects.all()
        window_start = None
        window_end = now

        if days is not None:
            window_start = now - timedelta(days=days)
            archived_deletions = archived_deletions.filter(captured_at__gte=window_start)
            capture_failures = capture_failures.filter(created_at__gte=window_start)

        in_memory_payload: dict[str, Any] = {
            "generated_at": now.isoformat(),
            "days": days,
            "archived_deletion_count": archived_deletions.count(),
            "capture_failure_count": capture_failures.count(),
        }

        unresolved_failures = capture_failures.filter(resolved_at__isnull=True)
        failure_reason_counts = dict(
            sorted(Counter(unresolved_failures.values_list("failure_reason", flat=True)).items())
        )
        in_memory_payload["unresolved_capture_failure_count"] = unresolved_failures.count()
        in_memory_payload["unresolved_capture_failures_by_reason"] = failure_reason_counts

        objectchange_section: dict[str, Any] | None = None
        if use_objectchange and window_start is not None:
            oc_result = run_objectchange_reconciliation(
                window_start=window_start,
                window_end=window_end,
                proximity_seconds=max(proximity, 0),
            )
            objectchange_section = oc_result.to_dict()
            in_memory_payload["objectchange_reconciliation"] = objectchange_section

        if not options.get("no_persist"):
            persist_reconciliation_run_summary(in_memory_payload)

        if output_format == "json":
            self.stdout.write(json.dumps(in_memory_payload, indent=2, sort_keys=True))
        else:
            if days is not None:
                self.stdout.write(f"Reconciling the last {days} day(s).")
            else:
                self.stdout.write("Reconciling all archived deletions and capture failures.")

            self.stdout.write(f"Archived deletions: {in_memory_payload['archived_deletion_count']}")
            self.stdout.write(f"Capture failures: {in_memory_payload['capture_failure_count']}")
            self.stdout.write(
                f"Unresolved capture failures: {in_memory_payload['unresolved_capture_failure_count']}"
            )
            for failure_reason, count in failure_reason_counts.items():
                self.stdout.write(f" - {failure_reason}: {count}")

            if objectchange_section is not None:
                self.stdout.write("")
                self.stdout.write("ObjectChange reconciliation (core changelog delete rows):")
                self.stdout.write(
                    f"  Changelog delete rows in window: {objectchange_section['changelog_delete_count']}"
                )
                self.stdout.write(
                    f"  Archived deletions in window: {objectchange_section['archive_count']}"
                )
                self.stdout.write(
                    f"  Matched by request_id: {objectchange_section['matched_by_request_id']}"
                )
                self.stdout.write(
                    "  Matched by time proximity only: "
                    f"{objectchange_section['matched_by_time_proximity']}"
                )
                self.stdout.write(
                    "  Missing archive for changelog delete: "
                    f"{objectchange_section['missing_archive_for_changelog_count']}"
                )
                for row in objectchange_section["missing_archive_for_changelog_sample"]:
                    self.stdout.write(
                        f"    - oc_id={row['objectchange_id']} type_id={row['changed_object_type_id']} "
                        f"object_id={row['changed_object_id']} repr={row['object_repr']!r} "
                        f"time={row['time']}"
                    )
                self.stdout.write(
                    f"  Duplicate archive keys (same type+id in window): "
                    f"{objectchange_section['duplicate_archive_key_count']}"
                )
                for row in objectchange_section["duplicate_archive_keys"]:
                    self.stdout.write(
                        f"    - type_id={row['object_type_id']} object_id={row['object_id']} "
                        f"count={row['count']}"
                    )
                self.stdout.write(
                    "  Archive without matching changelog delete: "
                    f"{objectchange_section['archives_without_changelog_delete_count']}"
                )
                for row in objectchange_section["archives_without_changelog_delete_sample"]:
                    self.stdout.write(
                        f"    - archive_id={row['archived_deletion_id']} "
                        f"type_id={row['object_type_id']} object_id={row['object_id']} "
                        f"captured_at={row['captured_at']}"
                    )

        if unresolved_failures.exists() and options.get("fail_on_unresolved"):
            raise CommandError(
                f"{unresolved_failures.count()} unresolved archive capture failure(s) detected."
            )

        if objectchange_section is not None:
            if (
                options.get("fail_on_missing_archive")
                and objectchange_section["missing_archive_for_changelog_count"]
            ):
                raise CommandError(
                    f"{objectchange_section['missing_archive_for_changelog_count']} changelog delete(s) "
                    "without matching archive in window."
                )
            if (
                options.get("fail_on_orphan_archive")
                and objectchange_section["archives_without_changelog_delete_count"]
            ):
                raise CommandError(
                    f"{objectchange_section['archives_without_changelog_delete_count']} archive row(s) "
                    "without matching changelog delete in window."
                )
