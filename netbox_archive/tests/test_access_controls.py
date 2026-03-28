from __future__ import annotations

from io import StringIO

from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from dcim.models import Site
from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchivedDeletionLegalHoldAction
from utilities.testing import APITestCase


class ArchiveAccessControlTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        site_type = ContentType.objects.get_for_model(Site)
        cls.archive = ArchivedDeletion.objects.create(
            object_type=site_type,
            object_id="access-site",
            object_repr="Access Site",
            username="tester",
            data={"name": "Access Site"},
            snapshots={"prechange": {"name": "Access Site"}},
            journal_entries=[],
        )

    def test_compliance_summary_api_requires_verify_permission(self):
        self.add_permissions("netbox_archive.view_archiveddeletion")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:compliance-summary"),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_compliance_summary_api_returns_summary_with_verify_permission(self):
        self.add_permissions("netbox_archive.verify_archiveddeletion")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:compliance-summary"),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data["verification"]["archived_records_checked"], 1)
        self.assertEqual(response.data["report"]["archived_deletions"]["total"], 1)

    def test_compliance_summary_api_surfaces_governance_findings(self):
        self.archive.legal_hold = True
        self.archive.legal_hold_reason = "active review"
        self.archive.retention_disposition = ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL
        self.archive.retention_until = timezone.now()
        self.archive.save(
            update_fields=(
                "legal_hold",
                "legal_hold_reason",
                "retention_disposition",
                "retention_until",
            )
        )
        ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id=self.archive.object_id,
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="missing object identity",
        )
        self.add_permissions("netbox_archive.verify_archiveddeletion")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:compliance-summary"),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertGreater(response.data["verification"]["failure_count"], 0)
        finding_codes = {finding["code"] for finding in response.data["verification"]["findings"]}
        self.assertIn("legal_hold_pending_disposal", finding_codes)
        self.assertIn("unresolved_capture_failure", finding_codes)
        self.assertEqual(
            response.data["report"]["archived_deletions"]["by_disposition"]["pending-disposal"], 1
        )

    def test_compliance_dashboard_requires_verify_permission(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("plugins:netbox_archive:compliance_dashboard"))

        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_compliance_dashboard_renders_with_verify_permission(self):
        self.add_permissions("netbox_archive.verify_archiveddeletion")
        self.client.force_login(self.user)

        response = self.client.get(reverse("plugins:netbox_archive:compliance_dashboard"))

        self.assertHttpStatus(response, status.HTTP_200_OK)
        content = response.content.decode()
        self.assertIn("Verification Summary", content)
        self.assertIn("Archive Totals", content)

    def test_compliance_dashboard_renders_recent_findings(self):
        self.archive.legal_hold = True
        self.archive.legal_hold_reason = "dashboard review"
        self.archive.retention_disposition = ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL
        self.archive.save(
            update_fields=("legal_hold", "legal_hold_reason", "retention_disposition")
        )
        self.add_permissions("netbox_archive.verify_archiveddeletion")
        self.client.force_login(self.user)

        response = self.client.get(reverse("plugins:netbox_archive:compliance_dashboard"))

        self.assertHttpStatus(response, status.HTTP_200_OK)
        content = response.content.decode()
        self.assertIn("legal_hold_pending_disposal", content)
        self.assertIn("Pending Disposal", content)

    def test_set_archived_deletion_legal_hold_command_audits_hold_changes(self):
        stdout = StringIO()

        call_command(
            "set_archived_deletion_legal_hold",
            "--pk",
            str(self.archive.pk),
            "--hold",
            "--actor",
            "compliance-reviewer",
            "--reason",
            "active investigation",
            stdout=stdout,
        )

        self.archive.refresh_from_db()
        self.assertTrue(self.archive.legal_hold)
        self.assertEqual(self.archive.legal_hold_reason, "active investigation")
        audit_entry = ArchivedDeletionLegalHoldAction.objects.get(
            archived_deletion_pk=self.archive.pk,
            action=ArchivedDeletionLegalHoldAction.Action.APPLIED,
        )
        self.assertEqual(audit_entry.actor, "compliance-reviewer")
        self.assertEqual(audit_entry.reason, "active investigation")
        self.assertIn("Applied legal hold for 1 archived deletion record(s).", stdout.getvalue())

    def test_set_archived_deletion_legal_hold_command_releases_hold(self):
        self.archive.legal_hold = True
        self.archive.legal_hold_reason = "existing hold"
        self.archive.save(update_fields=("legal_hold", "legal_hold_reason"))
        stdout = StringIO()

        call_command(
            "set_archived_deletion_legal_hold",
            "--pk",
            str(self.archive.pk),
            "--release",
            "--actor",
            "compliance-reviewer",
            "--reason",
            "investigation closed",
            stdout=stdout,
        )

        self.archive.refresh_from_db()
        self.assertFalse(self.archive.legal_hold)
        self.assertEqual(self.archive.legal_hold_reason, "")
        audit_entry = ArchivedDeletionLegalHoldAction.objects.get(
            archived_deletion_pk=self.archive.pk,
            action=ArchivedDeletionLegalHoldAction.Action.RELEASED,
        )
        self.assertEqual(audit_entry.reason, "investigation closed")
        self.assertIn("Released legal hold for 1 archived deletion record(s).", stdout.getvalue())

    def test_capture_failure_log_ui_requires_log_permission(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("plugins:netbox_archive:archivecapturefailure_list"),
        )

        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_capture_failure_log_ui_renders_with_log_permission(self):
        ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="ui-failure-row",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="ui visibility",
        )
        self.add_permissions("netbox_archive.view_log_archivecapturefailure")
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("plugins:netbox_archive:archivecapturefailure_list"),
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        content = response.content.decode()
        self.assertIn("ui-failure-row", content)
        self.assertIn("Sensitive diagnostic data", content)

    def test_capture_failure_list_ui_respects_failure_reason_filter(self):
        ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="ui-cf-filter-include-xyz",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="in row",
            event_type="object_deleted",
        )
        ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="ui-cf-filter-exclude-xyz",
            failure_reason=ArchiveCaptureFailure.FailureReason.ARCHIVE_PERSIST_FAILED,
            failure_message="out row",
            event_type="object_deleted",
        )
        self.add_permissions("netbox_archive.view_log_archivecapturefailure")
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("plugins:netbox_archive:archivecapturefailure_list"),
            {"failure_reason": ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY},
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        text = response.content.decode()
        self.assertIn("ui-cf-filter-include-xyz", text)
        self.assertNotIn("ui-cf-filter-exclude-xyz", text)

    def test_capture_failure_detail_ui_requires_log_permission(self):
        failure = ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="ui-cf-detail-secret",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="detail row",
            event_type="object_deleted",
        )
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "plugins:netbox_archive:archivecapturefailure",
                kwargs={"pk": failure.pk},
            ),
        )

        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)
