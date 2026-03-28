from __future__ import annotations

import json
from typing import Any

from django.core.management.base import BaseCommand

from netbox_archive.models import ArchiveObservedEvent


class Command(BaseCommand):
    help = "Report locally observed delete-event payload samples captured by debug instrumentation."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--limit",
            type=int,
            default=20,
            help="Maximum number of observed events to report.",
        )
        parser.add_argument(
            "--format",
            choices=("text", "json"),
            default="text",
            help="Select human-readable text or machine-readable JSON output.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        limit = max(int(options.get("limit", 20)), 0)
        observed_events = list(ArchiveObservedEvent.objects.order_by("-observed_at", "-pk")[:limit])

        if options["format"] == "json":
            self.stdout.write(
                json.dumps(
                    [
                        {
                            "pk": observed_event.pk,
                            "observed_at": observed_event.observed_at.isoformat(),
                            "event_type": observed_event.event_type,
                            "object_type_label": observed_event.object_type_label,
                            "object_id": observed_event.object_id,
                            "request_id": (
                                str(observed_event.request_id)
                                if observed_event.request_id is not None
                                else None
                            ),
                            "username": observed_event.username,
                            "payload_keys": observed_event.payload_keys,
                            "event_payload": observed_event.event_payload,
                        }
                        for observed_event in observed_events
                    ],
                    indent=2,
                    sort_keys=True,
                )
            )
            return

        self.stdout.write(f"Observed delete events: {len(observed_events)}")
        for observed_event in observed_events:
            self.stdout.write(
                f"- pk={observed_event.pk} type={observed_event.event_type} "
                f"object={observed_event.object_type_label} {observed_event.object_id}"
            )
            self.stdout.write(f"  observed_at: {observed_event.observed_at.isoformat()}")
            self.stdout.write(f"  username: {observed_event.username or 'unavailable'}")
            self.stdout.write(f"  payload_keys: {', '.join(observed_event.payload_keys)}")
