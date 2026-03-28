from __future__ import annotations

from uuid import uuid4

from core.events import OBJECT_DELETED
from django.contrib.contenttypes.models import ContentType

from dcim.models import Site
from netbox_archive.events import process_events
from netbox_archive.models import ArchivedDeletion
from utilities.testing import APITestCase


class ProcessEventsEdgeCaseTest(APITestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.site_type = ContentType.objects.get_for_model(Site)

    def test_non_delete_event_type_does_not_create_archive(self):
        before = ArchivedDeletion.objects.count()
        process_events(
            [
                {
                    "event_type": "object_updated",
                    "object_type": self.site_type,
                    "object_id": 88001,
                    "object_repr": "Ghost site",
                    "data": {"name": "Ghost"},
                    "snapshots": {"prechange": {"name": "Ghost"}},
                }
            ]
        )
        self.assertEqual(ArchivedDeletion.objects.count(), before)
        self.assertFalse(ArchivedDeletion.objects.filter(object_id="88001").exists())

    def test_duplicate_delete_event_same_request_does_not_create_second_archive(self):
        request_id = uuid4()
        event = {
            "event_type": OBJECT_DELETED,
            "object_type": self.site_type,
            "object_id": 88002,
            "object_repr": "Dedup site",
            "request_id": request_id,
            "data": {"name": "Dedup"},
            "snapshots": {"prechange": {"name": "Dedup"}},
        }
        process_events([event, event])
        self.assertEqual(
            ArchivedDeletion.objects.filter(object_id="88002", request_id=request_id).count(),
            1,
        )

    def test_retention_class_from_event_is_persisted(self):
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 88003,
                    "object_repr": "Class site",
                    "retention_class": ArchivedDeletion.RetentionClass.FINANCIAL_CONTROL.value,
                    "data": {"name": "Class"},
                    "snapshots": {"prechange": {"name": "Class"}},
                }
            ]
        )
        archived = ArchivedDeletion.objects.get(object_id="88003")
        self.assertEqual(
            archived.retention_class,
            ArchivedDeletion.RetentionClass.FINANCIAL_CONTROL.value,
        )
