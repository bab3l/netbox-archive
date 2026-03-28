from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from core.events import OBJECT_DELETED
from dcim.models import Site
from netbox_archive.events import process_events
from netbox_archive.models import ArchivedDeletion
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
        self.assertEqual(response.data["change_reference"], "unavailable")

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
