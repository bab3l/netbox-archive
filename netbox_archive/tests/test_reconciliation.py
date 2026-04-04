from __future__ import annotations

import json
import uuid
from datetime import timedelta
from io import StringIO

from django.core.management import call_command, CommandError
from django.utils import timezone

from netbox_archive.models import ArchiveReconciliationRun
from netbox_archive.reconciliation import (
    ArchivedDeletionSnapshot,
    ObjectChangeDeleteSnapshot,
    ObjectChangeReconciliationResult,
    analyze_objectchange_vs_archives,
    get_latest_reconciliation_run_payload,
)
from utilities.testing import APITestCase


class ReconciliationAnalysisTest(APITestCase):
    def test_empty_inputs(self) -> None:
        now = timezone.now()
        result = analyze_objectchange_vs_archives(
            changelog_deletes=[],
            archives=[],
            window_start=now,
            window_end=now,
        )
        self.assertEqual(result.changelog_delete_count, 0)
        self.assertEqual(result.archive_count, 0)
        self.assertEqual(result.missing_archive_for_changelog, [])
        self.assertEqual(result.duplicate_archive_keys, [])

    def test_matches_by_request_id(self) -> None:
        base = timezone.now()
        rid = uuid.uuid4()
        oc = ObjectChangeDeleteSnapshot(
            pk=1,
            time=base,
            request_id=rid,
            changed_object_type_id=10,
            changed_object_id=99,
            object_repr="Site A",
        )
        ar = ArchivedDeletionSnapshot(
            pk=100,
            captured_at=base + timedelta(seconds=2),
            request_id=rid,
            object_type_id=10,
            object_id="99",
        )
        result = analyze_objectchange_vs_archives(
            changelog_deletes=[oc],
            archives=[ar],
            window_start=base,
            window_end=base + timedelta(seconds=5),
        )
        self.assertEqual(result.matched_by_request_id, 1)
        self.assertEqual(result.matched_by_time_proximity, 0)
        self.assertEqual(result.missing_archive_for_changelog, [])
        self.assertEqual(result.archives_without_changelog_delete, [])

    def test_matches_by_time_when_request_id_absent(self) -> None:
        base = timezone.now()
        oc = ObjectChangeDeleteSnapshot(
            pk=2,
            time=base,
            request_id=None,
            changed_object_type_id=10,
            changed_object_id=100,
            object_repr="Site B",
        )
        ar = ArchivedDeletionSnapshot(
            pk=101,
            captured_at=base + timedelta(seconds=30),
            request_id=None,
            object_type_id=10,
            object_id="100",
        )
        result = analyze_objectchange_vs_archives(
            changelog_deletes=[oc],
            archives=[ar],
            window_start=base,
            window_end=base + timedelta(minutes=1),
            proximity_seconds=120,
        )
        self.assertEqual(result.matched_by_request_id, 0)
        self.assertEqual(result.matched_by_time_proximity, 1)
        self.assertEqual(result.missing_archive_for_changelog, [])

    def test_missing_when_no_archive_row(self) -> None:
        base = timezone.now()
        oc = ObjectChangeDeleteSnapshot(
            pk=3,
            time=base,
            request_id=None,
            changed_object_type_id=10,
            changed_object_id=101,
            object_repr="Missing",
        )
        result = analyze_objectchange_vs_archives(
            changelog_deletes=[oc],
            archives=[],
            window_start=base,
            window_end=base,
        )
        self.assertEqual(len(result.missing_archive_for_changelog), 1)
        self.assertEqual(result.missing_archive_for_changelog[0].pk, 3)

    def test_duplicate_archive_keys_reported(self) -> None:
        base = timezone.now()
        archives = [
            ArchivedDeletionSnapshot(
                pk=1,
                captured_at=base,
                request_id=None,
                object_type_id=5,
                object_id="1",
            ),
            ArchivedDeletionSnapshot(
                pk=2,
                captured_at=base + timedelta(seconds=1),
                request_id=None,
                object_type_id=5,
                object_id="1",
            ),
        ]
        result = analyze_objectchange_vs_archives(
            changelog_deletes=[],
            archives=archives,
            window_start=base,
            window_end=base + timedelta(seconds=2),
        )
        self.assertEqual(result.duplicate_archive_keys, [(5, "1", 2)])

    def test_orphan_archive_without_changelog(self) -> None:
        base = timezone.now()
        ar = ArchivedDeletionSnapshot(
            pk=50,
            captured_at=base,
            request_id=None,
            object_type_id=10,
            object_id="777",
        )
        result = analyze_objectchange_vs_archives(
            changelog_deletes=[],
            archives=[ar],
            window_start=base,
            window_end=base,
        )
        self.assertEqual(len(result.archives_without_changelog_delete), 1)
        self.assertEqual(result.archives_without_changelog_delete[0].pk, 50)


class ObjectChangeReconciliationResultDictTest(APITestCase):
    def test_to_dict_serializes_window_counts_and_nested_samples(self) -> None:
        start = timezone.now()
        end = start + timedelta(seconds=10)
        oc = ObjectChangeDeleteSnapshot(
            pk=9,
            time=start,
            request_id=None,
            changed_object_type_id=3,
            changed_object_id=8,
            object_repr="Obj eight",
        )
        ar = ArchivedDeletionSnapshot(
            pk=20,
            captured_at=start + timedelta(seconds=2),
            request_id=None,
            object_type_id=3,
            object_id="8",
        )
        result = analyze_objectchange_vs_archives(
            changelog_deletes=[oc],
            archives=[ar],
            window_start=start,
            window_end=end,
            proximity_seconds=300,
        )
        self.assertIsInstance(result, ObjectChangeReconciliationResult)
        payload = result.to_dict()
        self.assertEqual(payload["changelog_delete_count"], 1)
        self.assertEqual(payload["archive_count"], 1)
        self.assertEqual(payload["matched_by_request_id"], 0)
        self.assertEqual(payload["matched_by_time_proximity"], 1)
        self.assertEqual(payload["missing_archive_for_changelog_count"], 0)
        self.assertEqual(payload["duplicate_archive_key_count"], 0)
        self.assertEqual(payload["archives_without_changelog_delete_count"], 0)
        self.assertEqual(payload["proximity_seconds"], 300)
        self.assertEqual(payload["window_start"], start.isoformat())
        self.assertEqual(payload["window_end"], end.isoformat())


class ReconcileCommandTest(APITestCase):
    def test_objectchange_requires_days(self) -> None:
        with self.assertRaisesMessage(CommandError, "--objectchange requires --days"):
            call_command("reconcile_archived_deletions", "--objectchange", "--no-persist")

    def test_json_output_includes_objectchange_section(self) -> None:
        stdout = StringIO()
        call_command(
            "reconcile_archived_deletions",
            "--days",
            "1",
            "--objectchange",
            "--format",
            "json",
            "--no-persist",
            stdout=stdout,
        )
        payload = json.loads(stdout.getvalue())
        self.assertIn("objectchange_reconciliation", payload)
        oc = payload["objectchange_reconciliation"]
        self.assertIn("changelog_delete_count", oc)
        self.assertIn("missing_archive_for_changelog_count", oc)

    def test_text_output_includes_reconciliation_headings(self) -> None:
        stdout = StringIO()
        call_command("reconcile_archived_deletions", "--days", "1", "--no-persist", stdout=stdout)
        output = stdout.getvalue()
        self.assertIn("Reconciling the last 1 day(s).", output)
        self.assertIn("Archived deletions:", output)
        self.assertIn("Capture failures:", output)
        self.assertIn("Unresolved capture failures:", output)

    def test_command_persists_summary_for_api_and_ui(self) -> None:
        before = ArchiveReconciliationRun.objects.count()
        stdout = StringIO()
        call_command(
            "reconcile_archived_deletions",
            "--days",
            "1",
            "--objectchange",
            "--format",
            "json",
            stdout=stdout,
        )
        self.assertEqual(ArchiveReconciliationRun.objects.count(), before + 1)
        cli_payload = json.loads(stdout.getvalue())
        api_payload = get_latest_reconciliation_run_payload()
        self.assertIsNotNone(api_payload)
        assert api_payload is not None
        self.assertEqual(api_payload["summary"], cli_payload)
        self.assertIn("archived_deletion_count", api_payload["summary"])
        self.assertIn("objectchange_reconciliation", api_payload["summary"])

    def test_no_persist_skips_database_row(self) -> None:
        before = ArchiveReconciliationRun.objects.count()
        call_command("reconcile_archived_deletions", "--days", "1", "--no-persist")
        self.assertEqual(ArchiveReconciliationRun.objects.count(), before)
