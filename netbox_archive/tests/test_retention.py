from __future__ import annotations

from datetime import timedelta
from io import StringIO

from core.events import OBJECT_DELETED
from core.models import Job
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from django_rq import get_queue

from dcim.models import Site
from netbox_archive.events import process_events
from netbox_archive.jobs import ArchiveRetentionCleanupJob, schedule_retention_cleanup_job
from netbox_archive.models import ArchivedDeletion
from netbox_archive.retention import prune_archived_deletions
from utilities.testing import APITestCase


class RetentionPolicyTest(APITestCase):
    def tearDown(self):
        super().tearDown()
        get_queue("default").connection.flushall()

    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
            }
        }
    )
    def test_process_events_prunes_expired_archives_when_retention_enabled(self):
        expired_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=31),
            object_type=self.site_type,
            object_id="expired-site",
            object_repr="Expired Site",
            username="tester",
            data={"name": "Expired Site"},
            snapshots={"prechange": {"name": "Expired Site"}},
            journal_entries=[],
        )
        retained_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=5),
            object_type=self.site_type,
            object_id="recent-site",
            object_repr="Recent Site",
            username="tester",
            data={"name": "Recent Site"},
            snapshots={"prechange": {"name": "Recent Site"}},
            journal_entries=[],
        )

        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 9999,
                    "object_repr": "New Site",
                    "username": self.user.username,
                    "data": {"name": "New Site"},
                    "snapshots": {"prechange": {"name": "New Site"}},
                }
            ]
        )

        expired_archive.refresh_from_db()
        retained_archive.refresh_from_db()
        self.assertEqual(
            expired_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
        )
        self.assertIsNotNone(expired_archive.disposal_eligible_at)
        self.assertEqual(
            retained_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.ACTIVE,
        )
        new_archive = ArchivedDeletion.objects.get(
            object_type=self.site_type,
            object_id="9999",
        )
        self.assertEqual(
            new_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.ACTIVE,
        )

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": None,
            }
        }
    )
    def test_process_events_keeps_old_archives_when_retention_disabled(self):
        expired_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=365),
            object_type=self.site_type,
            object_id="old-site",
            object_repr="Old Site",
            username="tester",
            data={"name": "Old Site"},
            snapshots={"prechange": {"name": "Old Site"}},
            journal_entries=[],
        )

        process_events([])

        self.assertTrue(ArchivedDeletion.objects.filter(pk=expired_archive.pk).exists())

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": "not-a-number",
            }
        }
    )
    def test_process_events_ignores_invalid_retention_days_and_logs_warning(self):
        expired_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=365),
            object_type=self.site_type,
            object_id="invalid-retention-site",
            object_repr="Invalid Retention Site",
            username="tester",
            data={"name": "Invalid Retention Site"},
            snapshots={"prechange": {"name": "Invalid Retention Site"}},
            journal_entries=[],
        )

        with self.assertLogs("netbox_archive.events", level="WARNING") as captured_logs:
            process_events([])

        self.assertTrue(ArchivedDeletion.objects.filter(pk=expired_archive.pk).exists())
        self.assertIn("Ignoring invalid retention_days setting", captured_logs.output[0])

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
            }
        }
    )
    def test_management_command_prunes_expired_archives(self):
        expired_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=45),
            object_type=self.site_type,
            object_id="command-expired-site",
            object_repr="Command Expired Site",
            username="tester",
            data={"name": "Command Expired Site"},
            snapshots={"prechange": {"name": "Command Expired Site"}},
            journal_entries=[],
        )
        retained_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=5),
            object_type=self.site_type,
            object_id="command-recent-site",
            object_repr="Command Recent Site",
            username="tester",
            data={"name": "Command Recent Site"},
            snapshots={"prechange": {"name": "Command Recent Site"}},
            journal_entries=[],
        )
        stdout = StringIO()

        call_command("prune_archived_deletions", stdout=stdout)

        expired_archive.refresh_from_db()
        retained_archive.refresh_from_db()
        self.assertEqual(
            expired_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
        )
        self.assertEqual(
            retained_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.ACTIVE,
        )
        self.assertIn("Marked 1 archived deletion record(s) pending disposal.", stdout.getvalue())

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
            }
        }
    )
    def test_prune_archived_deletions_dry_run_leaves_active_disposition(self):
        expired_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=45),
            object_type=self.site_type,
            object_id="dry-prune-site",
            object_repr="Dry Prune Site",
            username="tester",
            data={"name": "Dry Prune Site"},
            snapshots={"prechange": {"name": "Dry Prune Site"}},
            journal_entries=[],
        )
        result = prune_archived_deletions(dry_run=True)
        self.assertTrue(result.dry_run)
        self.assertGreaterEqual(result.expired_records, 1)
        self.assertEqual(result.marked_records, 0)
        expired_archive.refresh_from_db()
        self.assertEqual(
            expired_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.ACTIVE,
        )

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
            }
        }
    )
    def test_prune_command_dry_run_stdout_reports_would_mark(self):
        ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=45),
            object_type=self.site_type,
            object_id="dry-cmd-site",
            object_repr="Dry Cmd Site",
            username="tester",
            data={"name": "Dry Cmd Site"},
            snapshots={"prechange": {"name": "Dry Cmd Site"}},
            journal_entries=[],
        )
        stdout = StringIO()
        call_command("prune_archived_deletions", "--dry-run", stdout=stdout)
        output = stdout.getvalue()
        self.assertIn("Dry run:", output)
        self.assertIn("would be marked pending disposal", output)
        row = ArchivedDeletion.objects.get(object_id="dry-cmd-site")
        self.assertEqual(row.retention_disposition, ArchivedDeletion.RetentionDisposition.ACTIVE)

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
            }
        }
    )
    def test_prune_command_skips_when_retention_days_unconfigured(self):
        stdout = StringIO()
        call_command("prune_archived_deletions", stdout=stdout)
        self.assertIn("Skipping: No retention period specified", stdout.getvalue())

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
            }
        }
    )
    def test_retention_cleanup_job_prunes_expired_archives(self):
        expired_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=31),
            object_type=self.site_type,
            object_id="job-expired-site",
            object_repr="Job Expired Site",
            username="tester",
            data={"name": "Job Expired Site"},
            snapshots={"prechange": {"name": "Job Expired Site"}},
            journal_entries=[],
        )
        retained_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=1),
            object_type=self.site_type,
            object_id="job-recent-site",
            object_repr="Job Recent Site",
            username="tester",
            data={"name": "Job Recent Site"},
            snapshots={"prechange": {"name": "Job Recent Site"}},
            journal_entries=[],
        )

        job = ArchiveRetentionCleanupJob.enqueue(immediate=True)

        self.assertEqual(job.name, ArchiveRetentionCleanupJob.name)
        expired_archive.refresh_from_db()
        retained_archive.refresh_from_db()
        self.assertEqual(
            expired_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
        )
        self.assertEqual(
            retained_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.ACTIVE,
        )

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
                "retention_cleanup_job_interval_minutes": 60,
            }
        }
    )
    def test_schedule_retention_cleanup_job_is_idempotent_for_same_interval(self):
        first_job = schedule_retention_cleanup_job()
        second_job = schedule_retention_cleanup_job()

        self.assertIsNotNone(first_job)
        self.assertEqual(first_job.pk, second_job.pk)
        self.assertEqual(first_job.interval, 60)
        self.assertEqual(Job.objects.filter(name=ArchiveRetentionCleanupJob.name).count(), 1)

    def test_schedule_retention_cleanup_job_replaces_job_when_interval_changes(self):
        with override_settings(
            PLUGINS_CONFIG={
                "netbox_archive": {
                    "archive_delete_events": True,
                    "archive_journal_entries": True,
                    "retention_days": 30,
                    "retention_cleanup_job_interval_minutes": 60,
                }
            }
        ):
            first_job = schedule_retention_cleanup_job()
        self.assertIsNotNone(first_job)
        self.assertEqual(first_job.interval, 60)
        first_pk = first_job.pk

        with override_settings(
            PLUGINS_CONFIG={
                "netbox_archive": {
                    "archive_delete_events": True,
                    "archive_journal_entries": True,
                    "retention_days": 30,
                    "retention_cleanup_job_interval_minutes": 120,
                }
            }
        ):
            second_job = schedule_retention_cleanup_job()

        self.assertIsNotNone(second_job)
        self.assertEqual(second_job.interval, 120)
        self.assertNotEqual(second_job.pk, first_pk)
        self.assertEqual(Job.objects.filter(name=ArchiveRetentionCleanupJob.name).count(), 1)

    def test_schedule_retention_cleanup_job_returns_none_without_retention_days(self):
        with override_settings(
            PLUGINS_CONFIG={
                "netbox_archive": {
                    "archive_delete_events": True,
                    "archive_journal_entries": True,
                    "retention_cleanup_job_interval_minutes": 45,
                }
            }
        ):
            scheduled = schedule_retention_cleanup_job()

        self.assertIsNone(scheduled)
        self.assertEqual(Job.objects.filter(name=ArchiveRetentionCleanupJob.name).count(), 0)

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
                "retention_cleanup_job_interval_minutes": "not-a-number",
            }
        }
    )
    def test_schedule_retention_cleanup_job_ignores_invalid_interval_and_logs_warning(self):
        with self.assertLogs("netbox_archive.events", level="WARNING") as captured_logs:
            scheduled_job = schedule_retention_cleanup_job()

        self.assertIsNone(scheduled_job)
        self.assertEqual(Job.objects.filter(name=ArchiveRetentionCleanupJob.name).count(), 0)
        self.assertIn(
            "Ignoring invalid retention_cleanup_job_interval_minutes setting",
            captured_logs.output[0],
        )

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
            }
        }
    )
    def test_process_events_does_not_prune_legal_hold_records(self):
        held_archive = ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=90),
            object_type=self.site_type,
            object_id="held-site",
            object_repr="Held Site",
            username="tester",
            data={"name": "Held Site"},
            snapshots={"prechange": {"name": "Held Site"}},
            journal_entries=[],
            legal_hold=True,
            legal_hold_reason="audit in progress",
        )

        process_events([])

        held_archive.refresh_from_db()
        self.assertEqual(
            held_archive.retention_disposition,
            ArchivedDeletion.RetentionDisposition.ACTIVE,
        )

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
                "retention_class_days": {
                    "financial-control": 365,
                    "operational": 7,
                },
            }
        }
    )
    def test_process_events_applies_retention_class_specific_retention_until(self):
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 2001,
                    "object_repr": "Financial Control Site",
                    "username": self.user.username,
                    "data": {"name": "Financial Control Site"},
                    "snapshots": {"prechange": {"name": "Financial Control Site"}},
                    "retention_class": ArchivedDeletion.RetentionClass.FINANCIAL_CONTROL,
                }
            ]
        )

        archived_deletion = ArchivedDeletion.objects.get(object_id="2001")
        self.assertEqual(
            archived_deletion.retention_class,
            ArchivedDeletion.RetentionClass.FINANCIAL_CONTROL,
        )
        self.assertIsNotNone(archived_deletion.retention_until)
        self.assertEqual(
            (archived_deletion.retention_until - archived_deletion.deleted_at).days,
            365,
        )

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "retention_days": 30,
            }
        }
    )
    def test_management_command_reports_held_records(self):
        ArchivedDeletion.objects.create(
            deleted_at=timezone.now() - timedelta(days=45),
            object_type=self.site_type,
            object_id="held-command-site",
            object_repr="Held Command Site",
            username="tester",
            data={"name": "Held Command Site"},
            snapshots={"prechange": {"name": "Held Command Site"}},
            journal_entries=[],
            legal_hold=True,
            legal_hold_reason="open investigation",
        )
        stdout = StringIO()

        call_command("prune_archived_deletions", stdout=stdout)

        self.assertIn("Legal hold records skipped: 1", stdout.getvalue())
