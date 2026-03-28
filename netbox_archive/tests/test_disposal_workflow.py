from __future__ import annotations

from datetime import timedelta
from io import StringIO

from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command, CommandError
from django.utils import timezone

from dcim.models import Site
from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchivedDeletionDisposal
from utilities.testing import APITestCase


class ArchivedDeletionDisposalWorkflowTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    def test_dispose_archived_deletions_command_requires_scope(self):
        with self.assertRaises(CommandError):
            call_command(
                "dispose_archived_deletions",
                "--approved-by",
                "compliance-reviewer",
                "--reason",
                "retention expired",
            )

    def test_dispose_archived_deletions_command_writes_ledger_and_deletes_record(self):
        archived_deletion = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=90),
            object_type=self.site_type,
            object_id="disposal-site",
            object_repr="Disposal Site",
            username="tester",
            data={"name": "Disposal Site"},
            snapshots={"prechange": {"name": "Disposal Site"}},
            journal_entries=[],
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            disposal_eligible_at=timezone.now() - timedelta(days=1),
        )
        stdout = StringIO()

        call_command(
            "dispose_archived_deletions",
            "--pk",
            str(archived_deletion.pk),
            "--approved-by",
            "compliance-reviewer",
            "--disposed-by",
            "archive-operator",
            "--reason",
            "retention expired",
            stdout=stdout,
        )

        self.assertFalse(ArchivedDeletion.objects.filter(pk=archived_deletion.pk).exists())
        disposal_entry = ArchivedDeletionDisposal.objects.get(
            archived_deletion_pk=archived_deletion.pk
        )
        self.assertEqual(disposal_entry.object_id, "disposal-site")
        self.assertEqual(disposal_entry.disposal_approved_by, "compliance-reviewer")
        self.assertEqual(disposal_entry.disposed_by, "archive-operator")
        self.assertEqual(disposal_entry.disposal_reason, "retention expired")
        self.assertEqual(disposal_entry.record_hash, archived_deletion.record_hash)
        self.assertIn("Disposed 1 archived deletion record(s).", stdout.getvalue())

    def test_dispose_archived_deletions_command_dry_run_preserves_pending_records(self):
        archived_deletion = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=90),
            object_type=self.site_type,
            object_id="dry-run-site",
            object_repr="Dry Run Site",
            username="tester",
            data={"name": "Dry Run Site"},
            snapshots={"prechange": {"name": "Dry Run Site"}},
            journal_entries=[],
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            disposal_eligible_at=timezone.now() - timedelta(days=1),
        )
        stdout = StringIO()

        call_command(
            "dispose_archived_deletions",
            "--pk",
            str(archived_deletion.pk),
            "--approved-by",
            "compliance-reviewer",
            "--disposed-by",
            "archive-operator",
            "--reason",
            "retention expired",
            "--dry-run",
            stdout=stdout,
        )

        self.assertTrue(ArchivedDeletion.objects.filter(pk=archived_deletion.pk).exists())
        self.assertFalse(
            ArchivedDeletionDisposal.objects.filter(
                archived_deletion_pk=archived_deletion.pk
            ).exists()
        )
        self.assertIn(
            "Dry run: 1 archived deletion record(s) would be disposed.", stdout.getvalue()
        )

    def test_dispose_archived_deletions_skips_held_records(self):
        pending_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=90),
            object_type=self.site_type,
            object_id="pending-site",
            object_repr="Pending Site",
            username="tester",
            data={"name": "Pending Site"},
            snapshots={"prechange": {"name": "Pending Site"}},
            journal_entries=[],
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            disposal_eligible_at=timezone.now() - timedelta(days=1),
        )
        held_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=90),
            object_type=self.site_type,
            object_id="held-pending-site",
            object_repr="Held Pending Site",
            username="tester",
            data={"name": "Held Pending Site"},
            snapshots={"prechange": {"name": "Held Pending Site"}},
            journal_entries=[],
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            disposal_eligible_at=timezone.now() - timedelta(days=1),
            legal_hold=True,
            legal_hold_reason="open review",
        )
        stdout = StringIO()

        call_command(
            "dispose_archived_deletions",
            "--all-pending",
            "--approved-by",
            "compliance-reviewer",
            "--disposed-by",
            "archive-operator",
            "--reason",
            "retention expired",
            stdout=stdout,
        )

        self.assertFalse(ArchivedDeletion.objects.filter(pk=pending_archive.pk).exists())
        self.assertTrue(ArchivedDeletion.objects.filter(pk=held_archive.pk).exists())
        self.assertIn("Legal hold records skipped during disposal: 1", stdout.getvalue())

    def test_dispose_archived_deletions_requires_distinct_approver_and_operator(self):
        archived_deletion = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=90),
            object_type=self.site_type,
            object_id="same-actor-site",
            object_repr="Same Actor Site",
            username="tester",
            data={"name": "Same Actor Site"},
            snapshots={"prechange": {"name": "Same Actor Site"}},
            journal_entries=[],
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            disposal_eligible_at=timezone.now() - timedelta(days=1),
        )

        with self.assertRaisesMessage(
            CommandError, "approved_by and disposed_by must be different users"
        ):
            call_command(
                "dispose_archived_deletions",
                "--pk",
                str(archived_deletion.pk),
                "--approved-by",
                "compliance-reviewer",
                "--disposed-by",
                "compliance-reviewer",
                "--reason",
                "retention expired",
            )

        self.assertTrue(ArchivedDeletion.objects.filter(pk=archived_deletion.pk).exists())
        self.assertFalse(
            ArchivedDeletionDisposal.objects.filter(
                archived_deletion_pk=archived_deletion.pk
            ).exists()
        )
