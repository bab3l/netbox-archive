from io import StringIO

from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command, CommandError

from dcim.models import Site
from netbox_archive.integrity import ARCHIVE_HASH_ALGORITHM, ARCHIVE_SCHEMA_VERSION
from netbox_archive.models import ArchivedDeletion
from netbox_archive.verification import verify_archive_health
from utilities.testing import APITestCase


class ArchivedDeletionIntegrityTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    def test_archived_deletion_create_populates_integrity_fields(self):
        archived_deletion = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="integrity-site",
            object_repr="Integrity Site",
            username="tester",
            data={"name": "Integrity Site"},
            snapshots={"prechange": {"name": "Integrity Site"}},
            journal_entries=[],
        )

        self.assertIsNotNone(archived_deletion.captured_at)
        self.assertEqual(archived_deletion.archive_schema_version, ARCHIVE_SCHEMA_VERSION)
        self.assertEqual(archived_deletion.hash_algorithm, ARCHIVE_HASH_ALGORITHM)
        self.assertEqual(len(archived_deletion.record_hash), 64)
        self.assertEqual(
            archived_deletion.integrity_status,
            ArchivedDeletion.IntegrityStatus.UNVERIFIED,
        )
        self.assertTrue(archived_deletion.verify_record_hash())

    def test_archived_deletion_is_immutable_after_creation(self):
        archived_deletion = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="immutable-site",
            object_repr="Immutable Site",
            username="tester",
            data={"name": "Immutable Site"},
            snapshots={"prechange": {"name": "Immutable Site"}},
            journal_entries=[],
        )

        archived_deletion.object_repr = "Updated Immutable Site"
        with self.assertRaisesMessage(Exception, "Archived deletions are immutable once created"):
            archived_deletion.save()

    def test_verify_archived_deletions_command_updates_verified_status(self):
        archived_deletion = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="verified-site",
            object_repr="Verified Site",
            username="tester",
            data={"name": "Verified Site"},
            snapshots={"prechange": {"name": "Verified Site"}},
            journal_entries=[],
        )
        stdout = StringIO()

        call_command("verify_archived_deletions", "--update-status", stdout=stdout)

        archived_deletion.refresh_from_db()
        self.assertEqual(
            archived_deletion.integrity_status,
            ArchivedDeletion.IntegrityStatus.VERIFIED,
        )
        self.assertIsNotNone(archived_deletion.integrity_verified_at)
        self.assertIn(
            "Verified 1 archived deletion record(s); 0 archive failure(s), 0 disposal failure(s)",
            stdout.getvalue(),
        )

    def test_verify_archived_deletions_command_detects_tampering(self):
        archived_deletion = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="tampered-site",
            object_repr="Tampered Site",
            username="tester",
            data={"name": "Tampered Site"},
            snapshots={"prechange": {"name": "Tampered Site"}},
            journal_entries=[],
        )
        ArchivedDeletion.objects.filter(pk=archived_deletion.pk).update(
            data={"name": "Tampered Site Updated"}
        )

        with self.assertRaises(CommandError):
            call_command("verify_archived_deletions", "--update-status")

        archived_deletion.refresh_from_db()
        self.assertEqual(
            archived_deletion.integrity_status,
            ArchivedDeletion.IntegrityStatus.FAILED,
        )
        self.assertIsNotNone(archived_deletion.integrity_verified_at)

    def test_verify_archived_deletions_command_scopes_to_pk(self):
        good = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="pk-scope-good",
            object_repr="PK scope good",
            username="tester",
            data={"name": "PK scope good"},
            snapshots={"prechange": {"name": "PK scope good"}},
            journal_entries=[],
        )
        bad = ArchivedDeletion.objects.create(
            object_type=self.site_type,
            object_id="pk-scope-bad",
            object_repr="PK scope bad",
            username="tester",
            data={"name": "PK scope bad"},
            snapshots={"prechange": {"name": "PK scope bad"}},
            journal_entries=[],
        )
        ArchivedDeletion.objects.filter(pk=bad.pk).update(
            data={"name": "PK scope bad tampered"},
        )

        summary = verify_archive_health(record_pks=[good.pk])
        self.assertEqual(summary.archived_records_checked, 1)
        self.assertEqual(summary.archived_record_failures, 0)

        stdout = StringIO()
        call_command(
            "verify_archived_deletions",
            "--pk",
            str(good.pk),
            stdout=stdout,
        )
        self.assertIn("Verified 1 archived deletion record(s);", stdout.getvalue())

        with self.assertRaises(CommandError):
            call_command("verify_archived_deletions", "--pk", str(bad.pk))

        with self.assertRaises(CommandError):
            call_command(
                "verify_archived_deletions",
                "--pk",
                str(good.pk),
                "--pk",
                str(bad.pk),
            )
