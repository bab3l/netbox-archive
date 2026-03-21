PLUGINS = [
    "netbox_archive",
]

PLUGINS_CONFIG = {
    "netbox_archive": {
        "archive_delete_events": True,
        "archive_journal_entries": True,
        "retention_days": None,
        "retention_cleanup_job_interval_minutes": None,
    }
}
