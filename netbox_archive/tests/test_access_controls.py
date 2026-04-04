from __future__ import annotations

from io import StringIO

from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from dcim.models import Site
from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchivedDeletionDisposal
from netbox_archive.models import ArchivedDeletionLegalHoldAction
from netbox_archive.models import ArchiveReconciliationRun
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

    @override_settings(
        PLUGINS_CONFIG={"netbox_archive": {"strict_provenance_verification": True}},
    )
    def test_compliance_summary_strict_provenance_surfaces_findings(self):
        ArchivedDeletion.objects.create(
            object_type=self.archive.object_type,
            object_id="compliance-strict-site",
            object_repr="Compliance Strict Site",
            username="tester",
            data={"name": "Compliance Strict Site"},
            snapshots={"prechange": {"name": "Compliance Strict Site"}},
            journal_entries=[],
        )
        self.add_permissions("netbox_archive.verify_archiveddeletion")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:compliance-summary"),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        codes = {finding["code"] for finding in response.data["verification"]["findings"]}
        self.assertIn("provenance_unavailable", codes)

    def test_reconciliation_summary_api_requires_view_archived_deletion(self) -> None:
        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:reconciliation-summary"),
            format="json",
            **self.header,
        )
        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_reconciliation_summary_api_returns_payload_with_permission(self) -> None:
        ArchiveReconciliationRun.objects.create(summary={"archived_deletion_count": 0, "days": 1})
        self.add_permissions("netbox_archive.view_archiveddeletion")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:reconciliation-summary"),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data["summary"]["archived_deletion_count"], 0)
        self.assertEqual(response.data["summary"]["days"], 1)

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

    def test_reconciliation_summary_ui_requires_view_archived_deletion(self) -> None:
        self.client.force_login(self.user)

        response = self.client.get(reverse("plugins:netbox_archive:reconciliation_summary"))

        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_reconciliation_summary_ui_renders_with_permission(self) -> None:
        ArchiveReconciliationRun.objects.create(
            summary={"archived_deletion_count": 2, "days": 7, "capture_failure_count": 0}
        )
        self.add_permissions("netbox_archive.view_archiveddeletion")
        self.client.force_login(self.user)

        response = self.client.get(reverse("plugins:netbox_archive:reconciliation_summary"))

        self.assertHttpStatus(response, status.HTTP_200_OK)
        content = response.content.decode()
        self.assertIn("Last persisted run", content)
        self.assertIn("archived_deletion_count", content)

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

    def test_archived_deletion_legal_hold_ui_forbidden_without_permission(self):
        obj = ArchivedDeletion.objects.create(
            object_type=self.archive.object_type,
            object_id="lh-ui-deny",
            object_repr="LH Deny",
            username="t",
            data={},
            snapshots={"prechange": {}},
            journal_entries=[],
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("plugins:netbox_archive:archiveddeletion_legal_hold", kwargs={"pk": obj.pk}),
            {"action": "hold", "reason": "no permission"},
        )
        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_archived_deletion_legal_hold_ui_applies_hold(self):
        obj = ArchivedDeletion.objects.create(
            object_type=self.archive.object_type,
            object_id="lh-ui-ok",
            object_repr="LH OK",
            username="t",
            data={},
            snapshots={"prechange": {}},
            journal_entries=[],
        )
        self.add_permissions("netbox_archive.manage_legal_hold_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("plugins:netbox_archive:archiveddeletion_legal_hold", kwargs={"pk": obj.pk}),
            {"action": "hold", "reason": "from UI test"},
        )
        self.assertRedirects(response, obj.get_absolute_url(), fetch_redirect_response=False)
        obj.refresh_from_db()
        self.assertTrue(obj.legal_hold)
        audit = ArchivedDeletionLegalHoldAction.objects.get(archived_deletion_pk=obj.pk)
        self.assertEqual(audit.actor, self.user.username)

    def test_archived_deletion_dispose_ui_requires_both_permissions(self):
        obj = ArchivedDeletion.objects.create(
            object_type=self.archive.object_type,
            object_id="dispose-deny",
            object_repr="Dispose Deny",
            username="t",
            data={},
            snapshots={"prechange": {}},
            journal_entries=[],
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            disposal_eligible_at=timezone.now(),
        )
        self.add_permissions("netbox_archive.approve_disposal_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("plugins:netbox_archive:archiveddeletion_dispose", kwargs={"pk": obj.pk}),
            {
                "approved_by": "a",
                "disposed_by": "b",
                "reason": "r",
            },
        )
        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_archived_deletion_dispose_ui_disposes_record(self):
        obj = ArchivedDeletion.objects.create(
            object_type=self.archive.object_type,
            object_id="dispose-ok",
            object_repr="Dispose OK",
            username="t",
            data={},
            snapshots={"prechange": {}},
            journal_entries=[],
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            disposal_eligible_at=timezone.now(),
        )
        self.add_permissions(
            "netbox_archive.approve_disposal_archiveddeletion",
            "netbox_archive.delete_archiveddeletion",
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("plugins:netbox_archive:archiveddeletion_dispose", kwargs={"pk": obj.pk}),
            {
                "approved_by": "approver-ui",
                "disposed_by": "operator-ui",
                "reason": "retention from UI",
            },
        )
        self.assertRedirects(
            response,
            reverse("plugins:netbox_archive:archiveddeletion_list"),
            fetch_redirect_response=False,
        )
        self.assertFalse(ArchivedDeletion.objects.filter(pk=obj.pk).exists())
        disposal = ArchivedDeletionDisposal.objects.get(archived_deletion_pk=obj.pk)
        self.assertEqual(disposal.disposal_approved_by, "approver-ui")
        self.assertEqual(disposal.disposed_by, "operator-ui")

    def test_archived_deletion_export_zip_for_pk_requires_permission(self):
        self.client.force_login(self.user)
        response = self.client.get(
            reverse(
                "plugins:netbox_archive:archiveddeletion_export_zip",
                kwargs={"pk": self.archive.pk},
            ),
        )
        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_archived_deletion_export_zip_for_pk_with_permission(self):
        self.add_permissions("netbox_archive.export_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.get(
            reverse(
                "plugins:netbox_archive:archiveddeletion_export_zip",
                kwargs={"pk": self.archive.pk},
            ),
        )
        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "application/zip")

    def test_archived_deletion_list_filters_by_pending_disposition(self):
        ArchivedDeletion.objects.create(
            object_type=self.archive.object_type,
            object_id="pending-filter-ui",
            object_repr="Pending Filter",
            username="t",
            data={},
            snapshots={"prechange": {}},
            journal_entries=[],
            retention_disposition=ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL,
            disposal_eligible_at=timezone.now(),
        )
        self.add_permissions("netbox_archive.view_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("plugins:netbox_archive:archiveddeletion_list"),
            {"retention_disposition": ArchivedDeletion.RetentionDisposition.PENDING_DISPOSAL},
        )
        self.assertHttpStatus(response, status.HTTP_200_OK)
        text = response.content.decode()
        self.assertIn("Pending Filter", text)
        self.assertNotIn("Access Site", text)

    def test_archived_deletion_list_shows_bulk_buttons_when_permitted(self):
        self.add_permissions("netbox_archive.view_archiveddeletion")
        self.add_permissions(
            "netbox_archive.manage_legal_hold_archiveddeletion",
            "netbox_archive.approve_disposal_archiveddeletion",
            "netbox_archive.delete_archiveddeletion",
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("plugins:netbox_archive:archiveddeletion_list"))
        self.assertHttpStatus(response, status.HTTP_200_OK)
        text = response.content.decode()
        self.assertIn("Bulk legal hold", text)
        self.assertIn("Bulk disposal", text)

    def test_archived_deletion_bulk_legal_hold_get_redirects(self):
        self.add_permissions("netbox_archive.manage_legal_hold_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("plugins:netbox_archive:archiveddeletion_bulk_legal_hold")
        )
        self.assertEqual(response.status_code, 302)

    def test_archived_deletion_bulk_legal_hold_apply(self):
        self.add_permissions("netbox_archive.manage_legal_hold_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("plugins:netbox_archive:archiveddeletion_bulk_legal_hold"),
            {
                "pk": [str(self.archive.pk)],
                "action": "hold",
                "reason": "bulk ui test",
                "_apply": "1",
            },
        )
        self.assertRedirects(
            response,
            reverse("plugins:netbox_archive:archiveddeletion_list"),
            fetch_redirect_response=False,
        )
        self.archive.refresh_from_db()
        self.assertTrue(self.archive.legal_hold)

    def test_export_evidence_zip_requires_permission(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("plugins:netbox_archive:export_evidence_package"))
        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_export_evidence_zip_with_permission(self):
        self.add_permissions("netbox_archive.export_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.get(reverse("plugins:netbox_archive:export_evidence_package"))
        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "application/zip")

    def test_compliance_dashboard_shows_export_card_with_export_permission(self):
        self.add_permissions(
            "netbox_archive.verify_archiveddeletion",
            "netbox_archive.export_archiveddeletion",
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("plugins:netbox_archive:compliance_dashboard"))
        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertIn("Evidence export", response.content.decode())

    def test_compliance_dashboard_hides_export_card_without_export_permission(self):
        self.add_permissions("netbox_archive.verify_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.get(reverse("plugins:netbox_archive:compliance_dashboard"))
        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertNotIn("Evidence export", response.content.decode())

    def test_reconciliation_summary_ui_shows_objectchange_sample_tables(self) -> None:
        summary = {
            "archived_deletion_count": 1,
            "days": 7,
            "objectchange_reconciliation": {
                "changelog_delete_count": 2,
                "archive_count": 1,
                "matched_by_request_id": 0,
                "matched_by_time_proximity": 0,
                "missing_archive_for_changelog_count": 1,
                "missing_archive_for_changelog_sample": [
                    {
                        "objectchange_id": 991,
                        "time": "2026-01-01T00:00:00+00:00",
                        "changed_object_type_id": 3,
                        "changed_object_id": 42,
                        "object_repr": "Sample OC",
                    }
                ],
                "duplicate_archive_key_count": 0,
                "duplicate_archive_keys": [],
                "archives_without_changelog_delete_count": 0,
                "archives_without_changelog_delete_sample": [],
            },
        }
        ArchiveReconciliationRun.objects.create(summary=summary)
        self.add_permissions("netbox_archive.view_archiveddeletion")
        self.client.force_login(self.user)
        response = self.client.get(reverse("plugins:netbox_archive:reconciliation_summary"))
        self.assertHttpStatus(response, status.HTTP_200_OK)
        text = response.content.decode()
        self.assertIn("991", text)
        self.assertIn("Sample OC", text)
