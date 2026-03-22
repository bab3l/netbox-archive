# NetBox Archive

`netbox_archive` is a NetBox plugin intended to preserve a read-only history of deleted objects, including the object snapshot and any journal entries present at deletion time. This allows automation of Netbox entries whilst ensuring that important history is retained for possible compliance purposes.

The current release is build against NetBox `4.1.11`.

# Retention Settings

A retention window can be set through `retention_days`: archive retention window in days; `None` disables expiration/

Cleanup occurs through:
- the delete event pipeline
- the `prune_archived_deletions` management command
- an optional Netbox job enabled by `retention_cleanup_job_interval_minutes`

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

- When `retention_cleanup_job_interval_minutes` is enabled, you can inspect the scheduled cleanup runs in NetBox under `Operations > Jobs`.
- The recurring job appears as `Archive retention cleanup` in the core jobs list.

## Development tooling

Local development tooling is managed through the repository virtual environment
and `requirements-dev.txt`.

Install the development tools:

```text
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

Install the Git hooks:

```text
.venv\Scripts\python -m pre_commit install
```

Run the full hook suite on demand:

```text
.venv\Scripts\python -m pre_commit run --all-files
```

Convenience helpers are available from either `make` or PowerShell:

```text
make dev-install
make hooks-run
make lint
make types
make format
make templates
make secrets
make semgrep
make security
make audit
```

```powershell
.\dev\scripts\dev.ps1 dev-install
.\dev\scripts\dev.ps1 hooks-run
.\dev\scripts\dev.ps1 lint
.\dev\scripts\dev.ps1 types
.\dev\scripts\dev.ps1 format
.\dev\scripts\dev.ps1 templates
.\dev\scripts\dev.ps1 secrets
.\dev\scripts\dev.ps1 semgrep
.\dev\scripts\dev.ps1 security
.\dev\scripts\dev.ps1 audit
```
