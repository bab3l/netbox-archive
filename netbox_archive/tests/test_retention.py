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

        self.assertFalse(ArchivedDeletion.objects.filter(pk=expired_archive.pk).exists())
        self.assertTrue(ArchivedDeletion.objects.filter(pk=retained_archive.pk).exists())
        self.assertTrue(
            ArchivedDeletion.objects.filter(
                object_type=self.site_type,
                object_id="9999",
            ).exists()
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

        self.assertFalse(ArchivedDeletion.objects.filter(pk=expired_archive.pk).exists())
        self.assertTrue(ArchivedDeletion.objects.filter(pk=retained_archive.pk).exists())
        self.assertIn("Deleted 1 archived deletion record(s).", stdout.getvalue())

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
        self.assertFalse(ArchivedDeletion.objects.filter(pk=expired_archive.pk).exists())
        self.assertTrue(ArchivedDeletion.objects.filter(pk=retained_archive.pk).exists())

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
