from __future__ import annotations

from uuid import uuid4

from core.events import OBJECT_DELETED
from django.apps import apps
from django.contrib.contenttypes.models import ContentType

from netbox_archive.events import process_events
from netbox_archive.models import ArchivedDeletion
from utilities.testing import APITestCase


class EntityTypeCoverageTest(APITestCase):
    def test_process_events_archives_delete_events_for_all_concrete_entity_types(self):
        request_id = uuid4()
        content_types = self._get_concrete_content_types()
        events = [
            {
                "event_type": OBJECT_DELETED,
                "object_type": content_type,
                "object_id": 100000 + index,
                "object_repr": f"{content_type.app_label}.{content_type.model}",
                "request_id": request_id,
                "username": self.user.username,
                "data": {"entity_type": f"{content_type.app_label}.{content_type.model}"},
                "snapshots": {
                    "prechange": {"entity_type": f"{content_type.app_label}.{content_type.model}"}
                },
            }
            for index, content_type in enumerate(content_types, start=1)
        ]

        process_events(events)

        archived_rows = ArchivedDeletion.objects.filter(request_id=request_id)
        self.assertEqual(archived_rows.count(), len(content_types))

        archived_content_types = {
            (archive.object_type.app_label, archive.object_type.model)
            for archive in archived_rows.select_related("object_type")
        }
        expected_content_types = {
            (content_type.app_label, content_type.model) for content_type in content_types
        }
        self.assertSetEqual(archived_content_types, expected_content_types)

        for content_type in content_types:
            with self.subTest(entity_type=f"{content_type.app_label}.{content_type.model}"):
                archive = archived_rows.get(object_type=content_type)
                self.assertEqual(
                    archive.data["entity_type"],
                    f"{content_type.app_label}.{content_type.model}",
                )
                self.assertEqual(
                    archive.snapshots["prechange"]["entity_type"],
                    f"{content_type.app_label}.{content_type.model}",
                )

    @staticmethod
    def _get_concrete_content_types():
        content_types = []
        for model in apps.get_models():
            opts = model._meta
            if opts.abstract or opts.proxy or not opts.managed:
                continue
            content_types.append(ContentType.objects.get_for_model(model, for_concrete_model=False))

        return sorted(
            content_types, key=lambda content_type: (content_type.app_label, content_type.model)
        )
