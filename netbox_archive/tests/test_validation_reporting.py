from __future__ import annotations

import json
from datetime import timedelta
from io import StringIO

from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command, CommandError
from django.utils import timezone

from dcim.models import Site
from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchivedDeletionDisposal
from netbox_archive.verification import build_archive_report
from utilities.testing import APITestCase


class ArchiveValidationReportingTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    def test_verify_archived_deletions_command_fails_on_governance_violations(self):
        archived_deletion = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=120),
            object_type=self.site_type,
            object_id="governance-site",
            object_repr="Governance Site",
            username="tester",
            data={"name": "Governance Site"},
            snapshots={"prechange": {"name": "Governance Site"}},
            journal_entries=[],
            legal_hold=True,
            legal_hold_reason="open audit",
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            retention_until=timezone.now() - timedelta(days=10),
        )
        ArchivedDeletionDisposal.objects.create(
            disposed_at=timezone.now(),
            archived_deletion_pk=9999,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="disposed-without-approval",
            object_repr="Disposed Without Approval",
            disposal_approved_at=timezone.now(),
            disposal_approved_by="",
            disposed_by="",
            disposal_reason="",
            record_hash="abc123",
        )
        ArchivedDeletionDisposal.objects.create(
            disposed_at=timezone.now(),
            archived_deletion_pk=10000,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="disposed-same-actor",
            object_repr="Disposed Same Actor",
            disposal_approved_at=timezone.now(),
            disposal_approved_by="same-user",
            disposed_by="same-user",
            disposal_reason="retention expired",
            record_hash="sameactor123",
        )
        ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="missing-site",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="missing identity",
        )
        stdout = StringIO()

        with self.assertRaises(CommandError):
            call_command("verify_archived_deletions", "--update-status", stdout=stdout)

        archived_deletion.refresh_from_db()
        self.assertEqual(
            archived_deletion.integrity_status,
            ArchivedDeletion.IntegrityStatus.VERIFIED,
        )
        output = stdout.getvalue()
        self.assertIn("legal hold is marked pending disposal", output)
        self.assertIn("Disposed archive entry is missing approval metadata", output)
        self.assertIn("violates separation of duties", output)
        self.assertIn("Unresolved archive capture failure", output)

    def test_verify_archived_deletions_command_flags_missing_required_metadata(self):
        archived_deletion = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="metadata-site",
            object_repr="Metadata Site",
            username="tester",
            data={"name": "Metadata Site"},
            snapshots={"prechange": {"name": "Metadata Site"}},
            journal_entries=[],
        )
        ArchivedDeletion.objects.filter(pk=archived_deletion.pk).update(object_repr="")
        stdout = StringIO()

        with self.assertRaises(CommandError):
            call_command("verify_archived_deletions", "--update-status", stdout=stdout)

        archived_deletion.refresh_from_db()
        self.assertEqual(
            archived_deletion.integrity_status,
            ArchivedDeletion.IntegrityStatus.FAILED,
        )
        self.assertIn("Missing required metadata for archived deletion", stdout.getvalue())

    def test_verify_archived_deletions_command_flags_expired_active_records(self):
        archived_deletion = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=120),
            object_type=self.site_type,
            object_id="expired-active-site",
            object_repr="Expired Active Site",
            username="tester",
            data={"name": "Expired Active Site"},
            snapshots={"prechange": {"name": "Expired Active Site"}},
            journal_entries=[],
            retention_until=timezone.now() - timedelta(days=1),
            retention_disposition=ArchivedDeletion.RetentionDisposition.ACTIVE,
        )
        stdout = StringIO()

        with self.assertRaises(CommandError):
            call_command("verify_archived_deletions", "--update-status", stdout=stdout)

        archived_deletion.refresh_from_db()
        self.assertEqual(
            archived_deletion.integrity_status,
            ArchivedDeletion.IntegrityStatus.VERIFIED,
        )
        self.assertIn("Expired archived deletion is still active", stdout.getvalue())

    def test_report_archived_deletions_command_outputs_json_summary(self):
        archived_deletion = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="report-site",
            object_repr="Report Site",
            username="reviewer",
            data={"name": "Report Site"},
            snapshots={"prechange": {"name": "Report Site"}},
            journal_entries=[],
            legal_hold=True,
            legal_hold_reason="open review",
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
        )
        ArchivedDeletionDisposal.objects.create(
            disposed_at=timezone.now(),
            archived_deletion_pk=archived_deletion.pk,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="disposed-site",
            object_repr="Disposed Site",
            disposal_approved_at=timezone.now(),
            disposal_approved_by="compliance",
            disposed_by="ops",
            disposal_reason="retention expired",
            record_hash="def456",
        )
        ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="failed-site",
            failure_reason=ArchiveCaptureFailure.FailureReason.ARCHIVE_PERSIST_FAILED,
            failure_message="boom",
        )
        stdout = StringIO()

        call_command("report_archived_deletions", "--format", "json", stdout=stdout)

        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["archived_deletions"]["total"], 1)
        self.assertEqual(payload["archived_deletions"]["by_actor"]["reviewer"], 1)
        self.assertEqual(payload["archived_deletions"]["by_hold_status"]["held"], 1)
        self.assertEqual(payload["archived_deletions"]["by_disposition"]["pending-disposal"], 1)
        self.assertEqual(payload["disposals"]["total"], 1)
        self.assertEqual(payload["capture_failures"]["unresolved"], 1)

    def test_report_archived_deletions_command_outputs_text_summary(self):
        ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="report-text-site",
            object_repr="Report Text Site",
            username="auditor",
            data={"name": "Report Text Site"},
            snapshots={"prechange": {"name": "Report Text Site"}},
            journal_entries=[],
        )
        stdout = StringIO()

        call_command("report_archived_deletions", stdout=stdout)

        output = stdout.getvalue()
        self.assertIn("Report window: all archived records", output)
        self.assertIn("Archived deletions: 1", output)
        self.assertIn("Archived deletions by object type:", output)
        self.assertIn(" - dcim.site: 1", output)


class BuildArchiveReportTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    def test_build_archive_report_with_days_filters_archives_disposals_and_failures(self):
        now = timezone.now()
        ArchivedDeletion.objects.create(
            deleted_at=now - timedelta(days=20),
            object_type=self.site_type,
            object_id="bar-old-arch",
            object_repr="Old Arch",
            username="u",
            data={"name": "Old Arch"},
            snapshots={"prechange": {"name": "Old Arch"}},
            journal_entries=[],
        )
        ArchivedDeletion.objects.create(
            deleted_at=now - timedelta(hours=1),
            object_type=self.site_type,
            object_id="bar-new-arch",
            object_repr="New Arch",
            username="u",
            data={"name": "New Arch"},
            snapshots={"prechange": {"name": "New Arch"}},
            journal_entries=[],
        )
        ArchivedDeletionDisposal.objects.create(
            disposed_at=now - timedelta(days=15),
            archived_deletion_pk=999001,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="old-disp",
            object_repr="Old Disp",
            retention_class=ArchivedDeletion.RetentionClass.OPERATIONAL.value,
            disposal_approved_at=now,
            disposal_approved_by="approver",
            disposed_by="operator",
            disposal_reason="retention expired",
            record_hash="hash-old-disp",
        )
        ArchivedDeletionDisposal.objects.create(
            disposed_at=now - timedelta(hours=2),
            archived_deletion_pk=999002,
            object_type=self.site_type,
            object_type_label="dcim.site",
            object_id="new-disp",
            object_repr="New Disp",
            retention_class=ArchivedDeletion.RetentionClass.OPERATIONAL.value,
            disposal_approved_at=now,
            disposal_approved_by="approver",
            disposed_by="operator",
            disposal_reason="retention expired",
            record_hash="hash-new-disp",
        )
        ArchiveCaptureFailure.objects.create(
            created_at=now - timedelta(days=14),
            object_type_label="dcim.site",
            object_id="old-cap",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="old",
            event_type="object_deleted",
        )
        ArchiveCaptureFailure.objects.create(
            created_at=now - timedelta(hours=3),
            object_type_label="dcim.site",
            object_id="new-cap",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="new",
            event_type="object_deleted",
        )

        report = build_archive_report(days=5, now=now)
        self.assertEqual(report.days, 5)
        self.assertEqual(report.generated_at, now)
        self.assertEqual(report.archived_deletions_total, 1)
        self.assertEqual(report.disposals_total, 1)
        self.assertEqual(report.capture_failures_total, 1)
        self.assertEqual(report.archived_deletions_by_object_type.get("dcim.site"), 1)
        self.assertEqual(report.unresolved_capture_failures, 1)

    def test_build_archive_report_without_days_counts_entire_table(self):
        now = timezone.now()
        ArchivedDeletion.objects.create(
            deleted_at=now - timedelta(days=500),
            object_type=self.site_type,
            object_id="bar-ancient",
            object_repr="Ancient",
            username="z",
            data={"name": "Ancient"},
            snapshots={"prechange": {"name": "Ancient"}},
            journal_entries=[],
        )
        report = build_archive_report(days=None, now=now)
        self.assertIsNone(report.days)
        self.assertGreaterEqual(report.archived_deletions_total, 1)
