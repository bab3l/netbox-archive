from __future__ import annotations

from io import StringIO
from unittest.mock import patch

from core.events import OBJECT_DELETED
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command, CommandError

from dcim.models import Site
from netbox_archive.events import process_events
from netbox_archive.models import ArchiveCaptureFailure, ArchivedDeletion
from utilities.testing import APITestCase


class ArchiveCaptureFailureTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    def test_process_events_persists_incomplete_identity_failures(self):
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_repr": "Incomplete Site",
                }
            ]
        )

        failure = ArchiveCaptureFailure.objects.get(
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY
        )
        self.assertEqual(failure.event_type, OBJECT_DELETED)
        self.assertEqual(failure.object_type, None)
        self.assertEqual(failure.object_type_label, "dcim.site")
        self.assertEqual(failure.object_id, "")
        self.assertFalse(failure.is_resolved)

    def test_process_events_persists_unsupported_object_type_failures(self):
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": {"app_label": "dcim", "model": "site"},
                    "object_id": 42,
                    "object_repr": "Unsupported Site",
                }
            ]
        )

        failure = ArchiveCaptureFailure.objects.get(
            failure_reason=ArchiveCaptureFailure.FailureReason.UNSUPPORTED_OBJECT_TYPE
        )
        self.assertEqual(failure.object_type, None)
        self.assertEqual(failure.object_id, "42")
        self.assertEqual(failure.object_type_label, "{'app_label': 'dcim', 'model': 'site'}")

    def test_process_events_persists_archive_save_failures(self):
        with patch("netbox_archive.events.build_archive_record", side_effect=RuntimeError("boom")):
            process_events(
                [
                    {
                        "event_type": OBJECT_DELETED,
                        "object_type": self.site_type,
                        "object_id": 43,
                        "object_repr": "Exploding Site",
                    }
                ]
            )

        failure = ArchiveCaptureFailure.objects.get(
            failure_reason=ArchiveCaptureFailure.FailureReason.ARCHIVE_PERSIST_FAILED
        )
        self.assertEqual(failure.object_type, self.site_type)
        self.assertEqual(failure.object_id, "43")
        self.assertIn("boom", failure.failure_message)
        self.assertFalse(ArchivedDeletion.objects.filter(object_id="43").exists())

    def test_process_events_resolves_failures_when_archive_succeeds(self):
        ArchiveCaptureFailure.objects.create(
            event_type=OBJECT_DELETED,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="44",
            failure_reason=ArchiveCaptureFailure.FailureReason.ARCHIVE_PERSIST_FAILED,
            failure_message="temporary issue",
        )

        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 44,
                    "object_repr": "Recovered Site",
                    "data": {"name": "Recovered Site"},
                    "snapshots": {"prechange": {"name": "Recovered Site"}},
                }
            ]
        )

        failure = ArchiveCaptureFailure.objects.get(object_id="44")
        self.assertTrue(failure.is_resolved)
        self.assertTrue(ArchivedDeletion.objects.filter(object_id="44").exists())

    def test_reconcile_archived_deletions_reports_and_fails_on_unresolved(self):
        ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="100",
            object_repr="Archived Site 100",
            username="tester",
            data={"name": "Archived Site 100"},
            snapshots={"prechange": {"name": "Archived Site 100"}},
            journal_entries=[],
        )
        ArchiveCaptureFailure.objects.create(
            event_type=OBJECT_DELETED,
            object_type_label="dcim.site",
            object_id="101",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="missing identity",
        )

        stdout = StringIO()
        with self.assertRaises(CommandError):
            call_command("reconcile_archived_deletions", "--fail-on-unresolved", stdout=stdout)

        output = stdout.getvalue()
        self.assertIn("Archived deletions: 1", output)
        self.assertIn("Capture failures: 1", output)
        self.assertIn("Unresolved capture failures: 1", output)
        self.assertIn(" - incomplete_identity: 1", output)
