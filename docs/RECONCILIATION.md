# Reconciliation guide (for operators)

_Last updated: **2026-03-29** (aligned with plugin reconciliation implementation)._

This guide is for **NetBox administrators and compliance operators** who need to check that the archive plugin is keeping up with deletions and to spot gaps between NetBox’s official change log and archived rows.

For other operational tasks (verification, export, disposal, capture failures), see **[OPERATIONS.md](./OPERATIONS.md)**. For developer backlog, see [IMPLEMENTATION_GAPS.md](./IMPLEMENTATION_GAPS.md).

## What `reconcile_archived_deletions` does

The command has two layers:

1. **Always (no extra flags)** — Counts **archived deletions** and **archive capture failures** in scope. Unresolved capture failures mean the plugin recorded a problem while trying to archive a delete (for example bad event payload or persist error). Those rows remain in the database until resolved by a later successful archive for the same identity, where applicable.

2. **With `--objectchange` (and `--days N`)** — Compares **NetBox core change log** delete entries (`core.ObjectChange`, action “delete”) to **archived deletion** rows in the **same time window**. This answers: “For deletes NetBox logged, do we have a matching archive row?” and surfaces duplicate or unexplained archive rows.

You must pass **`--days`** when using **`--objectchange`** so both queries stay bounded (full-table scans are avoided).

## Prerequisites

- **Change logging** — ObjectChange reconciliation only works if NetBox is recording object changes. If change logging is disabled or heavily pruned, you may see many **archives without a matching changelog delete** even when archiving is healthy.
- **Archive plugin enabled** — `archive_delete_events` should be `true` in `PLUGINS_CONFIG` if you expect every UI/API delete to be archived. See [README.md](../README.md#retention-settings).
- **NetBox version** — This plugin targets NetBox **4.1.x**, where `ObjectChange` lives under **`core`** (not `extras`).

## Basic usage (counts only)

From the NetBox application directory (or container), as you usually run `manage.py`:

```bash
# All time (can be heavy on large databases for row counts)
python manage.py reconcile_archived_deletions

# Last 7 days only (recommended)
python manage.py reconcile_archived_deletions --days 7
```

**Unresolved capture failures** — Investigate with the **capture failure log** (UI or REST) if you grant `view_log_archivecapturefailure`, with `verify_archived_deletions`, and with the compliance summary API (for aggregates, if you use `verify_archiveddeletion`). See [OPERATIONS.md](./OPERATIONS.md#4-archive-capture-failures-triage). To make automation fail when anything is unresolved:

```bash
python manage.py reconcile_archived_deletions --days 7 --fail-on-unresolved
```

## ObjectChange reconciliation (changelog vs archive)

```bash
python manage.py reconcile_archived_deletions --days 7 --objectchange
```

### How matching works

For each **changelog delete** row in the window, the command looks for an **archived deletion** with the same **content type** and **object id**.

1. If both sides have a **`request_id`**, a match prefers rows with the **same** `request_id`.
2. Otherwise, it may match on **time**: archive `captured_at` within **`--proximity-seconds`** of the changelog row’s timestamp (default **300** seconds).

If your deletes are slow or queued, increase proximity, for example:

```bash
python manage.py reconcile_archived_deletions --days 7 --objectchange --proximity-seconds 600
```

### Reading the text output

After the capture-failure summary, you will see a block similar to:

| Line | Meaning |
|------|--------|
| **Changelog delete rows in window** | Count of `ObjectChange` rows with action delete in `[now − days, now]`. |
| **Archived deletions in window** | Count of `ArchivedDeletion` rows with `captured_at` in that same window. |
| **Matched by request_id** | Pairs linked strongly via matching request UUID. |
| **Matched by time proximity only** | Pairs linked only by type/id and closeness in time (weaker signal). |
| **Missing archive for changelog delete** | Changelog says something was deleted, but no archive row matched. **Worth investigating** — may indicate archive pipeline failure, disabled archiving, or a path that never emits events. |
| **Duplicate archive keys** | More than one archive row in the window for the same `(object type, object id)`. Unusual; may indicate duplicates or ID reuse depending on your data. |
| **Archive without matching changelog delete** | Archive exists in the window but no matching changelog delete. Often **expected** (changelog off for some operations, imports, timing outside the window, or objects not logged). Use as a **soft** signal unless you know every delete must appear in the changelog. |

Samples (first 20 of each problem category) are printed under each heading.

### Machine-readable output (JSON)

```bash
python manage.py reconcile_archived_deletions --days 7 --objectchange --format json
```

The top-level JSON includes your usual counts plus an **`objectchange_reconciliation`** object with:

- Counts and **samples** for missing changelog deletes, duplicate keys, and orphan archives.
- **`window_start` / `window_end`** — ISO timestamps for the analysis window (aligned with `--days`).

Use this for dashboards, tickets, or CI artifacts.

### Persisted summary in NetBox (UI and API)

By default, each successful **`reconcile_archived_deletions`** run **stores** the same summary structure the command uses for JSON output in an append-only table (**`ArchiveReconciliationRun`**). That lets operators review the **latest** scheduled or CI run **inside NetBox** without hunting for captured stdout alone.

| Surface | Details |
|---------|--------|
| **Management command** | Persist is **on** by default. Pass **`--no-persist`** when you only want ephemeral output (adhoc checks, or avoiding extra rows). |
| **Plugin UI** | **Plugins → NetBox Archive → Reconciliation summary** — `/plugins/netbox-archive/reconciliation/`. Shows key counts, ObjectChange subsection when present, and full JSON. Empty state explains that no run has been persisted yet. |
| **REST API** | **`GET /api/plugins/netbox_archive/reconciliation-summary/`** — returns **`{ "run_at", "summary" }`** for the latest row (same `summary` shape as CLI JSON). **`404`** if nothing has ever been persisted. Requires **`netbox_archive.view_archiveddeletion`**. |

**Note:** Failure exits from **`--fail-on-unresolved`** / **`--fail-on-missing-archive`** / **`--fail-on-orphan-archive`** still happen **after** the summary is written, so the stored row reflects the run that failed the gate.

### Failing the job on problems

| Flag | When to use |
|------|-------------|
| `--fail-on-unresolved` | You require **zero** unresolved `ArchiveCaptureFailure` rows in scope. |
| `--fail-on-missing-archive` | With `--objectchange`: fail if **any** changelog delete in the window has **no** matching archive. Strong check for “every logged delete must be archived.” |
| `--fail-on-orphan-archive` | With `--objectchange`: fail if **any** archive in the window has **no** matching changelog delete. Only enable if your process guarantees full changelog coverage; otherwise expect false positives. |

Example CI check:

```bash
python manage.py reconcile_archived_deletions --days 1 --objectchange --fail-on-missing-archive --fail-on-unresolved
```

## What this does **not** do

- It does **not** fix missing archives automatically.
- It does **not** replace **database backups**, **SIEM**, or **change-management** records; it is one consistency check inside NetBox.
- It does **not** prove every possible delete in the universe was logged to `ObjectChange`—only that logged deletes line up with archives under the rules above.

## Related commands

Full operator context for these commands is in **[OPERATIONS.md](./OPERATIONS.md)**.

- **`verify_archived_deletions`** — Integrity and governance checks (hashes, metadata, legal hold, disposal, unresolved capture failures).
- **`report_archived_deletions`** — Human or JSON summaries by type, actor, retention, etc.
- **`export_archived_deletions`** — Evidence packages for auditors.

See [README.md](../README.md) for the full command list.

## Getting help

- Implementation details: `netbox_archive/reconciliation.py`, `netbox_archive/management/commands/reconcile_archived_deletions.py`, model **`ArchiveReconciliationRun`** (migration **`0011`**), API **`ReconciliationRunSummaryAPIView`**, UI **`ReconciliationSummaryView`**.
- Product context: [compliance-implementation-plan.md](./compliance-implementation-plan.md), [PROJECT_PLAN.md](./PROJECT_PLAN.md).
