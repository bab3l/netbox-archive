from __future__ import annotations

import json
from io import StringIO
from uuid import uuid4

from core.events import OBJECT_DELETED
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import override_settings

from dcim.models import Site
from netbox_archive.events import process_events
from netbox_archive.models import ArchiveObservedEvent
from utilities.testing import APITestCase


class ArchiveObservedEventTest(APITestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.site_type = ContentType.objects.get_for_model(Site)

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "debug_capture_delete_events": False,
            }
        }
    )
    def test_process_events_does_not_capture_observations_when_disabled(self) -> None:
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 3001,
                    "object_repr": "No Observation Site",
                }
            ]
        )

        self.assertEqual(ArchiveObservedEvent.objects.count(), 0)

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "debug_capture_delete_events": True,
                "debug_capture_delete_events_max_records": 2,
            }
        }
    )
    def test_process_events_captures_and_bounds_observed_events(self) -> None:
        first_request_id = uuid4()
        second_request_id = uuid4()
        third_request_id = uuid4()

        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 3002,
                    "object_repr": "Observed Site 1",
                    "request_id": first_request_id,
                    "username": "tester-1",
                    "request_method": "DELETE",
                },
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 3003,
                    "object_repr": "Observed Site 2",
                    "request_id": second_request_id,
                    "username": "tester-2",
                    "request_path": "/api/dcim/sites/3003/",
                },
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 3004,
                    "object_repr": "Observed Site 3",
                    "request_id": third_request_id,
                    "username": "tester-3",
                    "source_ip": "198.51.100.30",
                },
            ]
        )

        observed_events = list(ArchiveObservedEvent.objects.order_by("observed_at", "pk"))
        self.assertEqual(len(observed_events), 2)
        self.assertEqual(observed_events[0].object_id, "3003")
        self.assertEqual(observed_events[1].object_id, "3004")
        self.assertIn("request_path", observed_events[0].payload_keys)
        self.assertEqual(observed_events[1].username, "tester-3")

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "debug_capture_delete_events": True,
            }
        }
    )
    def test_report_archive_observed_events_outputs_json(self) -> None:
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 3005,
                    "object_repr": "Observed Site Report",
                    "username": "reporter",
                    "request_method": "DELETE",
                }
            ]
        )
        stdout = StringIO()

        call_command("report_archive_observed_events", "--format", "json", stdout=stdout)

        payload = json.loads(stdout.getvalue())
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["object_id"], "3005")
        self.assertIn("request_method", payload[0]["payload_keys"])

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "debug_capture_delete_events": True,
                "debug_capture_delete_events_max_records": "not-an-int",
            }
        }
    )
    def test_invalid_debug_capture_max_records_logs_warning(self) -> None:
        with self.assertLogs("netbox_archive.events", level="WARNING") as captured:
            process_events(
                [
                    {
                        "event_type": OBJECT_DELETED,
                        "object_type": self.site_type,
                        "object_id": 3010,
                        "object_repr": "Invalid cap site",
                        "username": "cap-tester",
                    }
                ]
            )

        self.assertTrue(
            any("debug_capture_delete_events_max_records" in entry for entry in captured.output),
        )
        self.assertTrue(
            ArchiveObservedEvent.objects.filter(object_id="3010").exists(),
        )
