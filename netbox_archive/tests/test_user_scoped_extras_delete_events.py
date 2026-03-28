from __future__ import annotations

from django.contrib.contenttypes.models import ContentType
from django.test import override_settings

from dcim.models import Site
from extras.models import Bookmark
from extras.models.notifications import Notification, Subscription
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

    @override_settings(
        PLUGINS_CONFIG={
            "netbox_archive": {
                "archive_delete_events": True,
                "archive_journal_entries": True,
                "debug_capture_delete_events": True,
            }
        }
    )
    def test_subscription_api_delete_records_observed_event(self) -> None:
        self.add_permissions(
            "extras.add_subscription",
            "extras.delete_subscription",
            "extras.view_subscription",
        )
        subscription = Subscription.objects.create(
            user=self.user,
            object_type=ContentType.objects.get_for_model(Site),
            object_id=self.site.pk,
        )
        response = self.client.delete(
            f"/api/extras/subscriptions/{subscription.pk}/",
            format="json",
            **self.header,
        )
        self.assertHttpStatus(response, 204)
        self.assertTrue(
            ArchiveObservedEvent.objects.filter(
                object_type_label="extras.subscription",
                object_id=str(subscription.pk),
            ).exists()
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
    def test_notification_api_delete_records_observed_event(self) -> None:
        event_type_field = Notification._meta.get_field("event_type")
        choices = list(event_type_field.choices)
        self.assertTrue(choices, "Notification.event_type choices must be non-empty")
        event_type = choices[0][0]

        self.add_permissions(
            "extras.add_notification",
            "extras.delete_notification",
            "extras.view_notification",
        )
        notification = Notification.objects.create(
            user=self.user,
            object=self.site,
            event_type=event_type,
        )
        response = self.client.delete(
            f"/api/extras/notifications/{notification.pk}/",
            format="json",
            **self.header,
        )
        self.assertHttpStatus(response, 204)
        self.assertTrue(
            ArchiveObservedEvent.objects.filter(
                object_type_label="extras.notification",
                object_id=str(notification.pk),
            ).exists()
        )
