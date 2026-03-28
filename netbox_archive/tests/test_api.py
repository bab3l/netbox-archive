from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from core.events import OBJECT_DELETED
from dcim.models import Site
from netbox_archive.events import process_events
from django.utils.dateparse import parse_datetime

from netbox_archive.models import EVENT_OCCURRED_AT_NOT_FOR_REVIEW
from netbox_archive.models import ArchivedDeletion
from netbox_archive.models import ArchiveCaptureFailure
from netbox_archive.models import ArchiveObservedEvent
from utilities.testing import APITestCase


class ArchivedDeletionAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        site_type = ContentType.objects.get_for_model(Site)
        cls.first_archive = ArchivedDeletion.objects.create(
            object_type=site_type,
            object_id="101",
            object_repr="Archived Site 101",
            username="tester",
            data={"name": "Archived Site 101"},
            snapshots={"prechange": {"name": "Archived Site 101"}},
            journal_entries=[],
        )
        cls.second_archive = ArchivedDeletion.objects.create(
            object_type=site_type,
            object_id="102",
            object_repr="Archived Site 102",
            username="tester",
            data={"name": "Archived Site 102"},
            snapshots={"prechange": {"name": "Archived Site 102"}},
            journal_entries=[],
        )

    def test_list_archived_deletions(self):
        self.add_permissions("netbox_archive.view_archiveddeletion")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:archiveddeletion-list"),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        object_ids = {result["object_id"] for result in response.data["results"]}
        self.assertSetEqual(object_ids, {"101", "102"})

    def test_list_archived_deletions_requires_view_permission(self):
        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:archiveddeletion-list"),
            format="json",
            **self.header,
        )
        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_get_archived_deletion_requires_view_permission(self):
        response = self.client.get(
            reverse(
                "plugins-api:netbox_archive-api:archiveddeletion-detail",
                kwargs={"pk": self.first_archive.pk},
            ),
            format="json",
            **self.header,
        )
        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_events_pipeline_registered(self):
        self.assertIn("netbox_archive.events.process_events", settings.EVENTS_PIPELINE)

    def test_get_archived_deletion(self):
        self.add_permissions("netbox_archive.view_archiveddeletion")

        response = self.client.get(
            reverse(
                "plugins-api:netbox_archive-api:archiveddeletion-detail",
                kwargs={"pk": self.first_archive.pk},
            ),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.first_archive.pk)
        self.assertEqual(response.data["object_id"], "101")
        self.assertEqual(response.data["object_repr"], "Archived Site 101")
        self.assertEqual(response.data["data"]["name"], "Archived Site 101")
        self.assertEqual(response.data["actor_display_name"], "unavailable")
        self.assertEqual(response.data["request_path"], "unavailable")
        self.assertEqual(response.data["request_method"], "unavailable")
        self.assertEqual(response.data["source_ip"], "unavailable")
        self.assertEqual(response.data["event_occurred_at_status"], "unavailable")
        self.assertEqual(
            parse_datetime(response.data["event_occurred_at"]),
            EVENT_OCCURRED_AT_NOT_FOR_REVIEW,
        )
        self.assertEqual(response.data["change_reference"], "unavailable")

    def test_get_archived_deletion_includes_retention_journal_and_integrity_fields(self):
        journal = [{"id": 1, "comments": "audit note", "kind": "info"}]
        archived = ArchivedDeletion.objects.create(
            object_type=self.first_archive.object_type,
            object_id="api-evidence-501",
            object_repr="Evidence Site",
            username="auditor",
            retention_class=ArchivedDeletion.RetentionClass.INVESTIGATION.value,
            legal_hold=True,
            legal_hold_reason="matter 42",
            journal_entries=journal,
            data={"name": "Evidence Site"},
            snapshots={"prechange": {"name": "Evidence Site"}},
            changelog_message="removed via API",
        )
        self.add_permissions("netbox_archive.view_archiveddeletion")

        response = self.client.get(
            reverse(
                "plugins-api:netbox_archive-api:archiveddeletion-detail",
                kwargs={"pk": archived.pk},
            ),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(
            response.data["retention_class"],
            ArchivedDeletion.RetentionClass.INVESTIGATION.value,
        )
        self.assertTrue(response.data["legal_hold"])
        self.assertEqual(response.data["legal_hold_reason"], "matter 42")
        self.assertEqual(response.data["journal_entries"], journal)
        self.assertEqual(response.data["changelog_message"], "removed via API")
        self.assertEqual(
            response.data["integrity_status"],
            ArchivedDeletion.IntegrityStatus.UNVERIFIED,
        )
        self.assertEqual(len(response.data["record_hash"]), 64)
        self.assertIsInstance(response.data["object_type"], dict)
        self.assertIn("id", response.data["object_type"])
        self.assertIn("url", response.data)
        self.assertIn("snapshots", response.data)

    def test_archived_deletion_list_ui_shows_retention_jobs_note(self):
        self.add_permissions("netbox_archive.view_archiveddeletion")
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("plugins:netbox_archive:archiveddeletion_list"),
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        content = response.content.decode()
        self.assertIn("Operations > Jobs", content)
        self.assertIn("Archive retention cleanup", content)

    def test_archived_deletion_detail_ui_renders(self):
        self.add_permissions("netbox_archive.view_archiveddeletion")
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "plugins:netbox_archive:archiveddeletion",
                kwargs={"pk": self.first_archive.pk},
            ),
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertIn("Archived Site 101", response.content.decode())

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "debug_capture_delete_events": True,
            }
        }
    )
    def test_list_archive_observed_events_api_matches_management_command_shape(self) -> None:
        site_type = ContentType.objects.get_for_model(Site)
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": site_type,
                    "object_id": 9001,
                    "object_repr": "API Observed Site",
                    "username": "api-tester",
                    "request_method": "DELETE",
                }
            ]
        )

        self.add_permissions("netbox_archive.view_archiveddeletion")
        url = reverse("plugins-api:netbox_archive-api:archive-observed-events")
        response = self.client.get(url, {"limit": 10}, format="json", **self.header)

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)
        self.assertGreaterEqual(len(response.data), 1)
        row = next(r for r in response.data if r["object_id"] == "9001")
        self.assertEqual(row["event_type"], OBJECT_DELETED)
        self.assertEqual(row["object_type_label"], "dcim.site")
        self.assertIn("request_method", row["payload_keys"])
        self.assertIn("event_payload", row)

    def test_list_archive_observed_events_requires_permission(self) -> None:
        url = reverse("plugins-api:netbox_archive-api:archive-observed-events")
        response = self.client.get(url, format="json", **self.header)
        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)


class ArchiveObservedEventsLimitAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        ArchiveObservedEvent.objects.bulk_create(
            [
                ArchiveObservedEvent(object_type_label="limit.test", object_id=str(i))
                for i in range(520)
            ]
        )

    def test_list_archive_observed_events_limit_zero_returns_empty(self) -> None:
        self.add_permissions("netbox_archive.view_archiveddeletion")
        url = reverse("plugins-api:netbox_archive-api:archive-observed-events")
        response = self.client.get(url, {"limit": 0}, format="json", **self.header)
        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_list_archive_observed_events_invalid_limit_falls_back_to_default(self) -> None:
        self.add_permissions("netbox_archive.view_archiveddeletion")
        url = reverse("plugins-api:netbox_archive-api:archive-observed-events")
        response = self.client.get(url, {"limit": "not-an-int"}, format="json", **self.header)
        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 200)

    def test_list_archive_observed_events_negative_limit_clamped_to_zero(self) -> None:
        self.add_permissions("netbox_archive.view_archiveddeletion")
        url = reverse("plugins-api:netbox_archive-api:archive-observed-events")
        response = self.client.get(url, {"limit": -50}, format="json", **self.header)
        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_list_archive_observed_events_caps_limit_at_500(self) -> None:
        self.add_permissions("netbox_archive.view_archiveddeletion")
        url = reverse("plugins-api:netbox_archive-api:archive-observed-events")
        response = self.client.get(url, {"limit": 600}, format="json", **self.header)
        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 500)


class ArchiveCaptureFailureAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alpha = ArchiveCaptureFailure.objects.create(
            object_type_label="dcim.site",
            object_id="capture-alpha",
            failure_reason=ArchiveCaptureFailure.FailureReason.INCOMPLETE_IDENTITY,
            failure_message="alpha message",
            event_type="object_deleted",
        )
        cls.beta = ArchiveCaptureFailure.objects.create(
            object_type_label="ipam.prefix",
            object_id="capture-beta",
            failure_reason=ArchiveCaptureFailure.FailureReason.ARCHIVE_PERSIST_FAILED,
            failure_message="beta persist",
            event_type="object_deleted",
        )

    def test_list_requires_capture_failure_log_permission(self):
        self.add_permissions("netbox_archive.view_archiveddeletion")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:archivecapturefailure-list"),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_403_FORBIDDEN)

    def test_list_returns_rows_with_log_permission(self):
        self.add_permissions("netbox_archive.view_log_archivecapturefailure")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:archivecapturefailure-list"),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        object_ids = {row["object_id"] for row in response.data["results"]}
        self.assertSetEqual(object_ids, {"capture-alpha", "capture-beta"})

    def test_list_filters_by_failure_reason_query_param(self):
        self.add_permissions("netbox_archive.view_log_archivecapturefailure")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:archivecapturefailure-list"),
            {"failure_reason": ArchiveCaptureFailure.FailureReason.ARCHIVE_PERSIST_FAILED},
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["object_id"], "capture-beta")

    def test_list_search_q_filters_results(self):
        self.add_permissions("netbox_archive.view_log_archivecapturefailure")

        response = self.client.get(
            reverse("plugins-api:netbox_archive-api:archivecapturefailure-list"),
            {"q": "alpha"},
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["object_id"], "capture-alpha")

    def test_retrieve_detail_with_log_permission(self):
        self.add_permissions("netbox_archive.view_log_archivecapturefailure")

        response = self.client.get(
            reverse(
                "plugins-api:netbox_archive-api:archivecapturefailure-detail",
                kwargs={"pk": self.alpha.pk},
            ),
            format="json",
            **self.header,
        )

        self.assertHttpStatus(response, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.alpha.pk)
        self.assertEqual(response.data["failure_message"], "alpha message")
