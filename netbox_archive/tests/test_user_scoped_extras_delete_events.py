from __future__ import annotations

from django.test import override_settings

from dcim.models import Site
from extras.models import Bookmark
from netbox_archive.models import ArchiveObservedEvent
from utilities.testing import APITestCase


class UserScopedExtrasDeleteObservationTest(APITestCase):
    """Bookmark/notification/subscription are excluded from NetBox's event_rules queue; the plugin re-enqueues them."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.site = Site.objects.create(
            name="Archive bookmark observation site",
            slug="archive-bookmark-obs-site",
        )

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "debug_capture_delete_events": True,
            }
        }
    )
    def test_bookmark_api_delete_records_observed_event(self) -> None:
        self.add_permissions(
            "extras.add_bookmark",
            "extras.delete_bookmark",
            "extras.view_bookmark",
        )
        bookmark = Bookmark.objects.create(object=self.site, user=self.user)
        response = self.client.delete(
            f"/api/extras/bookmarks/{bookmark.pk}/",
            format="json",
            **self.header,
        )
        self.assertHttpStatus(response, 204)
        self.assertTrue(
            ArchiveObservedEvent.objects.filter(
                object_type_label="extras.bookmark",
                object_id=str(bookmark.pk),
            ).exists()
        )
