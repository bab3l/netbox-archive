import logging

from django.conf import settings
from django.db import OperationalError, ProgrammingError
from netbox.plugins import PluginConfig

logger = logging.getLogger("netbox_archive")


class NetBoxArchiveConfig(PluginConfig):
    name = "netbox_archive"
    verbose_name = "NetBox Archive"
    description = "Archive deleted NetBox objects and their journal history"
    version = "0.1.0"
    author = "Local Development"
    base_url = "netbox-archive"
    min_version = "4.1.11"
    max_version = "4.1.99"
    default_settings = {
        "archive_delete_events": True,
        "archive_journal_entries": True,
        "retention_days": None,
        "retention_class_days": {},
        "retention_cleanup_job_interval_minutes": None,
        "debug_capture_delete_events": False,
        "debug_capture_delete_events_max_records": 100,
    }
    events_pipeline = [
        "netbox_archive.events.process_events",
    ]

    def ready(self) -> None:
        super().ready()

        events_pipeline = getattr(settings, "EVENTS_PIPELINE", ())
        handler = "netbox_archive.events.process_events"
        if handler not in events_pipeline:
            pipeline = list(events_pipeline)
            pipeline.append(handler)
            settings.EVENTS_PIPELINE = (
                tuple(pipeline) if isinstance(events_pipeline, tuple) else pipeline
            )

        import netbox_archive.signals  # noqa: F401

        try:
            from netbox_archive.jobs import schedule_retention_cleanup_job

            schedule_retention_cleanup_job()
        except (OperationalError, ProgrammingError):
            logger.debug("Skipping retention cleanup job scheduling before the database is ready")


config = NetBoxArchiveConfig
