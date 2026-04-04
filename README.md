 # NetBox Archive

`netbox_archive` is a NetBox plugin intended to preserve a read-only history of deleted objects, including the object snapshot and any journal entries present at deletion time. This allows automation of Netbox entries whilst ensuring that important history is retained for possible compliance purposes.

The current release is built against NetBox `4.1.11`.

# Retention Settings

**Delete archiving toggles** (under `PLUGINS_CONFIG["netbox_archive"]`):

- `archive_delete_events` (default `true`): when `false`, object-delete events are not archived, are not recorded as `ArchiveCaptureFailure`, are not written to debug observation (`ArchiveObservedEvent`), and synthetic enqueue for models excluded from NetBox `event_rules` is skipped. Retention pruning inside `process_events` still runs for existing rows.
- `archive_journal_entries` (default `true`): when `false`, each archived row stores an empty `journal_entries` list and pre-delete journal snapshot work is skipped.
- `strict_provenance_verification` (default `false`): when `true`, `verify_archived_deletions`, the compliance summary API, and the compliance dashboard treat literal `unavailable` provenance sentinels as governance findings. Override per run with `verify_archived_deletions --strict-provenance` / `--no-strict-provenance` (see [OPERATIONS.md](docs/OPERATIONS.md#1-verification-verify_archived_deletions)).

A global retention window can be set through `retention_days` (days, or `None`). When `None`, `prune_archived_deletions` still **evaluates each row’s `retention_until`** (from `retention_class_days` and/or prior policy) and marks **active** rows whose `retention_until` is in the past as **pending disposal**. Rows with **no** `retention_until` are **not** age-pruned until you set a global window, use **`--days N`** on the command, or backfill `retention_until`. Disposal commands can still process rows already in `pending-disposal`.

Retention governance can also be applied through:

- `retention_class_days`: per-class retention windows
- `retention_class`: per-record classification captured at archive time
- `legal_hold`: per-record hold flag preventing cleanup
- `retention_disposition`: active vs pending-disposal workflow state

Cleanup occurs through:
- the delete event pipeline
- the `prune_archived_deletions` management command
- an optional Netbox job enabled by `retention_cleanup_job_interval_minutes`

Disposal now occurs as a separate approved step:
- `prune_archived_deletions` marks expired records as pending disposal
- `dispose_archived_deletions` deletes pending records only when approval metadata is supplied
- `ArchivedDeletionDisposal` preserves the disposal ledger after the archived row is removed

Example:

```python
PLUGINS_CONFIG = {
	"netbox_archive": {
		"archive_delete_events": True,
		"archive_journal_entries": True,
		"retention_days": 90,
		"retention_class_days": {
			"financial-control": 365,
			"service-management": 180,
			"operational": 90,
			"investigation": 730,
		},
		"debug_capture_delete_events": False,
		"debug_capture_delete_events_max_records": 100,
		"retention_cleanup_job_interval_minutes": 1440,
	}
}
```

Manual cleanup examples:

```text
python manage.py prune_archived_deletions
python manage.py prune_archived_deletions --days 30 --dry-run
python manage.py dispose_archived_deletions --pk 100 --approved-by compliance --disposed-by archive-ops --reason "retention expired"
python manage.py dispose_archived_deletions --all-pending --approved-by compliance --disposed-by ops-batch --reason "monthly approved disposal"
python manage.py set_archived_deletion_legal_hold --pk 100 --hold --actor compliance --reason "investigation open"
python manage.py set_archived_deletion_legal_hold --pk 100 --release --actor compliance --reason "investigation closed"
python manage.py verify_archived_deletions
python manage.py verify_archived_deletions --update-status
python manage.py verify_archived_deletions --strict-provenance
python manage.py verify_archived_deletions --no-strict-provenance --update-status
python manage.py report_archived_deletions
python manage.py report_archived_deletions --days 30 --format json
python manage.py export_archived_deletions --output-dir exports/archive-package
python manage.py export_archived_deletions --output-dir exports/archive-package-7d --days 7
python manage.py report_archive_observed_events
python manage.py report_archive_observed_events --format json --limit 10
python manage.py reconcile_archived_deletions
python manage.py reconcile_archived_deletions --days 7 --fail-on-unresolved
python manage.py reconcile_archived_deletions --days 7 --objectchange
python manage.py reconcile_archived_deletions --days 7 --objectchange --format json
python manage.py reconcile_archived_deletions --days 7 --objectchange --fail-on-missing-archive
python manage.py reconcile_archived_deletions --days 7 --objectchange --proximity-seconds 600
python manage.py reconcile_archived_deletions --days 7 --no-persist   # do not store summary row for this run
```

- When `retention_cleanup_job_interval_minutes` is enabled, you can inspect the scheduled cleanup runs in NetBox under `Operations > Jobs`.
- The recurring job appears as `Archive retention cleanup` in the core jobs list.
- Archived deletion records now include tamper-evident hash fields and can be re-verified with `verify_archived_deletions`.
- Archive capture failures are now persisted for skipped or failed delete events and summarized with `reconcile_archived_deletions`.
- `reconcile_archived_deletions --objectchange --days N` correlates `core.ObjectChange` delete rows with archive rows (request_id match, then time proximity), reports missing archives, duplicate `(type,id)` archives, and archives without a matching changelog row; `--format json` emits machine-readable output. **Operator guide:** [docs/RECONCILIATION.md](docs/RECONCILIATION.md). By default each run **persists** that JSON-shaped summary to **`ArchiveReconciliationRun`** (migration `0011`); **`--no-persist`** skips storage.
- **Reconciliation summary (last run):** read-only UI `/plugins/netbox-archive/reconciliation/` and REST `GET /api/plugins/netbox_archive/reconciliation-summary/` (latest `run_at` + `summary`). Requires **`netbox_archive.view_archiveddeletion`**. **404** on the API until at least one persisted run exists.
- Cleanup now honors per-record legal holds and per-class retention windows when `retention_until` is present.
- Expired records are marked pending disposal first; destruction requires explicit approval metadata and leaves a disposal ledger.
- Disposal enforcement now requires distinct approver and operator identities to preserve separation of duties.
- Verification now checks for missing required metadata, legal-hold disposal violations, expired active records, disposal entries missing approval data, and unresolved capture failures.
- `report_archived_deletions` emits human-readable or JSON summaries by object type, retention class, actor, integrity status, hold status, and disposition.
- Compliance dashboard and compliance summary API now require the dedicated `netbox_archive.verify_archiveddeletion` permission.
- **Capture failure log:** read-only list and detail UI (`/plugins/netbox-archive/capture-failures/`) plus REST `GET /api/plugins/netbox_archive/archive-capture-failures/` (list and retrieve). Gated by **`netbox_archive.view_log_archivecapturefailure`** so operators can search and review historical `ArchiveCaptureFailure` rows without granting full archived-deletion evidence access. Compliance aggregates still require `verify_archiveddeletion`.
- Archived deletions now define separate permissions for evidence viewing, verification, export, legal-hold management, and disposal approval.
- Legal hold changes are auditable through `set_archived_deletion_legal_hold`, which records actor and reason for each hold action. The same actions are available from the **archived deletion detail** page in NetBox (`manage_legal_hold_archiveddeletion`).
- **Governance UI:** pending-disposal **disposal** (approver + operator identities, dry run) on the detail page requires `approve_disposal_archiveddeletion` and `delete_archiveddeletion`. **Export ZIP** matches the CLI package shape: compliance dashboard and **`/plugins/netbox-archive/export/evidence-package.zip`**, or per-record **`…/archived-deletions/<id>/export.zip`** (`export_archiveddeletion`). The archived deletion **list** supports filters (disposition, legal hold, retention class, search).
- `export_archived_deletions` writes an evidence package containing JSON payloads, a CSV summary report, and a manifest with file hashes, record counts, and an overall package hash.
- Archived deletions now capture provenance metadata including actor display name, request path, request method, source IP, event timestamp, and change reference, with explicit `unavailable` markers when the event pipeline does not supply them.
- For local development, opt-in event observation can capture sanitized raw delete-event payload samples when `debug_capture_delete_events` is enabled, and `report_archive_observed_events` can be used to inspect the observed shapes.

## Running tests

Tests are Django tests under `netbox_archive.tests` and expect a NetBox app context (models, `utilities.testing`, etc.). From the **dev** Docker stack ([dev/README.md](dev/README.md)):

```text
docker compose exec netbox /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py test netbox_archive.tests
```

The `netbox_archive/tests/__init__.py` package marker is required for `manage.py test netbox_archive.tests` discovery.

## Project documentation

| Document | Purpose |
|----------|---------|
| [docs/compliance-implementation-plan.md](docs/compliance-implementation-plan.md) | Compliance phases, status, acceptance vs code |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | **Operators:** verification, export, disposal, failures, prune, legal hold |
| [docs/RECONCILIATION.md](docs/RECONCILIATION.md) | **Operators:** reconciliation and changelog correlation |
| [docs/IMPLEMENTATION_GAPS.md](docs/IMPLEMENTATION_GAPS.md) | **Current state summary** and **ranked next implementation targets** |
| [docs/ROADMAP.md](docs/ROADMAP.md) | NetBox version strategy, backlog, decisions |
| [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) | Repo boundaries, quality gates, success criteria |
| [AGENTS.md](AGENTS.md) | Contributors and automation agents |

## Known limitations and next work

Archive behavior depends on NetBox emitting delete events; deletes outside that path (raw SQL, non-request contexts for some models, etc.) may not be archived. **Provenance** fields may be the literal marker `unavailable`—verification still treats required columns as present unless you add a stricter policy (backlog). **What to implement next:** [docs/IMPLEMENTATION_GAPS.md#next-implementation-targets-ranked](docs/IMPLEMENTATION_GAPS.md#next-implementation-targets-ranked).

## Development tooling

Local development tooling is managed through the repository virtual environment
and `requirements-dev.txt`.

Install the development tools:

```text
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

Install the Git hooks (commit and push):

```text
.venv\Scripts\python -m pre_commit install --hook-types pre-commit pre-push
```

Agent-oriented onboarding and repo boundaries are in [AGENTS.md](AGENTS.md). **Operators:** [docs/OPERATIONS.md](docs/OPERATIONS.md) (day-to-day controls), [docs/RECONCILIATION.md](docs/RECONCILIATION.md) (changelog vs archive). Planning, roadmap, and **prioritized implementation gaps**: [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md), [docs/ROADMAP.md](docs/ROADMAP.md), [docs/IMPLEMENTATION_GAPS.md](docs/IMPLEMENTATION_GAPS.md). To work with the sibling **netbox-archive-harness** repo in one editor window, open [netbox-archive.code-workspace](netbox-archive.code-workspace) (see [docs/MULTI_ROOT_WORKSPACE.md](docs/MULTI_ROOT_WORKSPACE.md)).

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
