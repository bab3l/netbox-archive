from __future__ import annotations

from core.events import OBJECT_DELETED
from django.contrib.contenttypes.models import ContentType
from django.test import override_settings

from dcim.models import Site
from netbox_archive.events import process_events
from netbox_archive.models import ArchiveCaptureFailure, ArchivedDeletion, ArchiveObservedEvent
from netbox_archive.services import get_serialized_journal_entries
from utilities.testing import APITestCase


class PluginConfigFlagsTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site_type = ContentType.objects.get_for_model(Site)

    @override_settings(
        PLUGINS_CONFIG={"netbox_archive": {"archive_delete_events": False}},
    )
    def test_archive_delete_events_disabled_skips_archive_and_failures(self) -> None:
        before_archives = ArchivedDeletion.objects.count()
        before_failures = ArchiveCaptureFailure.objects.count()

        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_repr": "Incomplete Site",
                },
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 501,
                    "object_repr": "Complete Site",
                    "data": {"name": "S501"},
                    "snapshots": {"prechange": {"name": "S501"}},
                },
            ]
        )

        self.assertEqual(ArchivedDeletion.objects.count(), before_archives)
        self.assertEqual(ArchiveCaptureFailure.objects.count(), before_failures)

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": False,
                "debug_capture_delete_events": True,
            }
        },
    )
    def test_archive_delete_events_disabled_skips_debug_observation(self) -> None:
        before = ArchiveObservedEvent.objects.count()
        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 502,
                    "object_repr": "Observed Site",
                    "data": {},
                    "snapshots": {},
                }
            ]
        )
        self.assertEqual(ArchiveObservedEvent.objects.count(), before)

    @override_settings(PLUGINS_CONFIG={"netbox_archive": {"archive_journal_entries": False}})
    def test_archive_journal_entries_disabled_stores_empty_list(self) -> None:
        class _DeletedWithJournal:
            _netbox_archive_journal_entries = [{"id": 99, "comments": "secret"}]

        process_events(
            [
                {
                    "event_type": OBJECT_DELETED,
                    "object_type": self.site_type,
                    "object_id": 503,
                    "object_repr": "No Journal Site",
                    "object": _DeletedWithJournal(),
                    "data": {"name": "NJ"},
                    "snapshots": {"prechange": {"name": "NJ"}},
                }
            ]
        )

        archived = ArchivedDeletion.objects.get(object_id="503")
        self.assertEqual(archived.journal_entries, [])

    @override_settings(PLUGINS_CONFIG={"netbox_archive": {"archive_journal_entries": False}})
    def test_get_serialized_journal_entries_returns_empty_when_disabled(self) -> None:
        class _Obj:
            _netbox_archive_journal_entries = [{"id": 1}]

        out = get_serialized_journal_entries(
            deleted_object=_Obj(),
            content_type=self.site_type,
            object_id=1,
        )
        self.assertEqual(out, [])

    @override_settings(PLUGINS_CONFIG={"netbox_archive": "not-a-dict"})
    def test_non_dict_netbox_archive_config_uses_empty_mapping(self) -> None:
        from netbox_archive.plugin_config import (
            is_archive_delete_events_enabled,
            is_archive_journal_entries_enabled,
        )

        self.assertTrue(is_archive_delete_events_enabled())
        self.assertTrue(is_archive_journal_entries_enabled())
