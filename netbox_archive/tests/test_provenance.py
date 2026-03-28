from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

from core.events import OBJECT_DELETED
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from dcim.models import Site
from netbox_archive.events import process_events
from netbox_archive.models import EVENT_OCCURRED_AT_NOT_FOR_REVIEW
from netbox_archive.models import ArchivedDeletion
from utilities.testing import APITestCase


class ArchivedDeletionProvenanceTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    def test_process_events_captures_request_and_actor_provenance(self):
        occurred_at = timezone.now()
        user = SimpleNamespace(
            username="tester",
            pk=123,
            get_full_name=lambda: "Tester Example",
        )
        request = SimpleNamespace(
            id=uuid4(),
            path="/api/dcim/sites/2001/",
            method="delete",
            META={
                "HTTP_X_FORWARDED_FOR": "203.0.113.10, 10.0.0.5",
                "REMOTE_ADDR": "198.51.100.20",
            },
        )

        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 2001,
                    "object_repr": "Provenance Site",
                    "request": request,
                    "user": user,
                    "data": {"name": "Provenance Site"},
                    "snapshots": {
                        "prechange": {
                            "name": "Provenance Site",
                            "_change_reference": "CHG-1234",
                        }
                    },
                    "event_occurred_at": occurred_at,
                }
            ]
        )

        archived_deletion = ArchivedDeletion.objects.get(object_id="2001")
        self.assertEqual(archived_deletion.actor_display_name, "Tester Example")
        self.assertEqual(archived_deletion.request_path, "/api/dcim/sites/2001/")
        self.assertEqual(archived_deletion.request_method, "DELETE")
        self.assertEqual(archived_deletion.source_ip, "203.0.113.10")
        self.assertEqual(
            archived_deletion.event_occurred_at_status,
            ArchivedDeletion.ProvenanceAvailability.PRESENT,
        )
        self.assertEqual(archived_deletion.event_occurred_at, occurred_at)
        self.assertEqual(archived_deletion.change_reference, "CHG-1234")

    def test_process_events_marks_missing_provenance_as_unavailable(self):
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 2002,
                    "object_repr": "Unavailable Provenance Site",
                    "data": {"name": "Unavailable Provenance Site"},
                    "snapshots": {"prechange": {"name": "Unavailable Provenance Site"}},
                }
            ]
        )

        archived_deletion = ArchivedDeletion.objects.get(object_id="2002")
        self.assertEqual(
            archived_deletion.actor_display_name,
            ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE,
        )
        self.assertEqual(
            archived_deletion.request_path,
            ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE,
        )
        self.assertEqual(
            archived_deletion.request_method,
            ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE,
        )
        self.assertEqual(
            archived_deletion.source_ip,
            ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE,
        )
        self.assertEqual(
            archived_deletion.event_occurred_at_status,
            ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE,
        )
        self.assertEqual(
            archived_deletion.event_occurred_at,
            EVENT_OCCURRED_AT_NOT_FOR_REVIEW,
        )
        self.assertEqual(
            archived_deletion.change_reference,
            ArchivedDeletion.ProvenanceAvailability.UNAVAILABLE,
        )
