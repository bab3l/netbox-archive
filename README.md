# NetBox Archive

`netbox_archive` is a NetBox plugin intended to preserve a read-only history of deleted objects, including the object snapshot and any journal entries present at deletion time.

The initial target is NetBox `4.1.11`, developed locally with Docker.

## NetBox 4.1.11 compatibility

NetBox `4.1.11` loads the plugin successfully, but it does not automatically merge `PluginConfig.events_pipeline` handlers into the live `EVENTS_PIPELINE` setting. This plugin compensates for that version-specific gap during startup by appending `netbox_archive.events.process_events` in `ready()` when it is not already present.

For local development in this repository, no extra manual `EVENTS_PIPELINE` configuration is required beyond enabling the plugin in `dev/netbox/config/extra.py`.

## Retention cleanup

Archive retention is enforced in three places through the same cleanup helper:

- the delete event pipeline, which prunes expired archive rows before persisting new delete events
- the `prune_archived_deletions` management command, which supports manual or externally scheduled cleanup runs
- the optional recurring NetBox job, which can be enabled by setting `retention_cleanup_job_interval_minutes`

Relevant plugin settings:

- `retention_days`: archive retention window in days; `None` disables expiration
- `retention_cleanup_job_interval_minutes`: recurring job interval in minutes; `None` disables automatic scheduling

Example:

```python
PLUGINS_CONFIG = {
	"netbox_archive": {
		"archive_delete_events": True,
		"archive_journal_entries": True,
		"retention_days": 90,
		"retention_cleanup_job_interval_minutes": 1440,
	}
}
```

Manual cleanup examples:

```text
python manage.py prune_archived_deletions
python manage.py prune_archived_deletions --days 30 --dry-run
```

UI note:

- When `retention_cleanup_job_interval_minutes` is enabled, you can inspect the scheduled cleanup runs in NetBox under `Operations > Jobs`.
- The recurring job appears as `Archive retention cleanup` in the core jobs list.

## Repository layout

- `docs/implementation-plan.md` contains the working implementation plan.
- `netbox_archive/` contains the plugin package.
- `dev/` contains the local Docker development scaffold.

## Current status

This repository currently contains a working first pass of the delete archive flow:

- plugin packaging and config
- archive persistence model
- delete-event pipeline handler
- pre-delete journal snapshotting for cascaded journal retention
- read-only plugin UI and API endpoints
- automated API and delete-persistence tests
- local Docker development scripts

The next step is to broaden object coverage, refine retention policy behavior, and harden the test suite around additional delete paths.
