# Implementation gaps and next targets

Last reviewed: **2026-03-29**. This complements [ROADMAP.md](./ROADMAP.md) (themes and decisions) and [compliance-implementation-plan.md](./compliance-implementation-plan.md) (phases).

**Path to 1.0.0:** Each gap below is tracked to closure (implement, document, or explicitly defer) in **[RELEASE_1.0_PLAN.md](./RELEASE_1.0_PLAN.md)** §3. That plan is the authoritative checklist for GA; this file remains the inventory and technical notes.

## Current implementation state (summary)

What the **netbox-archive** plugin does today in production-oriented terms:

| Area | Status |
|------|--------|
| **Delete capture** | Archives `OBJECT_DELETED` pipeline events into immutable `ArchivedDeletion` rows when `archive_delete_events` is true; synthetic enqueue for Bookmark, Notification, Subscription; failures recorded as `ArchiveCaptureFailure`. |
| **Config** | `archive_delete_events` and `archive_journal_entries` in `PLUGINS_CONFIG` are enforced (`plugin_config.py`). |
| **Integrity** | Per-row SHA-256 over canonical payload; model immutability for evidence fields; `verify_archived_deletions` and compliance summary. **No** hash chain (`previous_record_hash`). |
| **Provenance** | Actor, request path/method, IP, timestamps, change reference—with literal `unavailable` where missing. |
| **Retention / disposal** | Classes, `retention_until`, legal hold, pending disposal → **`prune_archived_deletions`** marks expired active rows (global cut-off and/or per-record **`retention_until`** when global days unset) → CLI disposal with ledger and separation of duties. |
| **Reporting / export** | `report_archived_deletions`, evidence export with manifest, compliance dashboard (permission-gated). **NetBox UI:** full ZIP from compliance dashboard; per-record ZIP on archived deletion detail (`export_archiveddeletion`). |
| **Interactive governance (Phase 6)** | **Shipped:** legal hold and pending-disposal disposal forms on **`/plugins/netbox-archive/archived-deletions/<id>/`** (permissions `manage_legal_hold_archiveddeletion`; disposal needs `approve_disposal_archiveddeletion` **and** `delete_archiveddeletion`). Archived deletion **list** supports filters (disposition, legal hold, retention class, search). CLI remains available for batch and automation. |
| **Capture failure log** | Read-only UI (`/plugins/netbox-archive/capture-failures/`) and REST `archive-capture-failures` with filters/search; permission `view_log_archivecapturefailure` (see [OPERATIONS.md](./OPERATIONS.md#4-archive-capture-failures-triage)). |
| **Reconciliation** | `reconcile_archived_deletions`: counts + unresolved failures; **`--objectchange --days N`** matches `core.ObjectChange` deletes to archives (missing, duplicates, orphans), JSON + fail flags. Each run **persists** the same JSON-shaped summary to **`ArchiveReconciliationRun`** (omit **`--no-persist`**); latest run is readable in the plugin UI and **`GET …/reconciliation-summary/`** (`view_archiveddeletion`). **End-user doc:** [RECONCILIATION.md](./RECONCILIATION.md). |
| **Operator docs** | **[OPERATIONS.md](./OPERATIONS.md)** — verification, reporting, capture-failure triage, prune, legal hold, export-before-dispose, disposal checklist, permissions. |
| **Tests** | Django suite under `netbox_archive.tests` (run inside NetBox); includes reconciliation unit tests, plugin flags, delete-target registry. |
| **Harness** | Sibling **netbox-archive-harness** repo for broader delete scenarios (not in this package). |

## Gap list (by theme)

| Priority | Gap | Notes |
|----------|-----|-------|
| A | **Operator runbooks** | **Shipped:** [OPERATIONS.md](./OPERATIONS.md) + [RECONCILIATION.md](./RECONCILIATION.md). Optional later: org-specific annexes (ticket templates, RACI). |
| A | **Provenance-aware verification** | **Shipped:** `strict_provenance_verification` in `PLUGINS_CONFIG`, CLI `--strict-provenance` / `--no-strict-provenance`, compliance API/dashboard honor config. See [OPERATIONS.md](./OPERATIONS.md#1-verification-verify_archived_deletions). |
| B | **Reconciliation follow-ons** | **Shipped (1.0 slice):** last-run summary persisted + read-only UI (`/plugins/netbox-archive/reconciliation/`) + REST `reconciliation-summary` (permission `view_archiveddeletion`). **Still open:** correlation outside `ObjectChange`; richer “suspicious” heuristics; multi-run history in UI (DB is append-only). |
| B | **Phase 6 — interactive governance** | **Shipped:** detail-page legal hold (`POST …/legal-hold/`), disposal (`POST …/dispose/`) for `pending-disposal` rows, per-record and dashboard ZIP downloads; same permission model as CLI. **Open:** REST mutating endpoints for hold/dispose (optional); bulk UI actions. |
| C | **Retention prune vs `retention_days: None`** | **Shipped:** when global `retention_days` is unset, prune uses **`retention_until` only**; scheduled job runs if `retention_class_days` (or global days) is set. Rows without `retention_until` need global days, `--days`, or backfill. |
| C | **Retention class automation** | Map object types/tags to `retention_class` instead of defaulting to `operational`. |
| C | **Event-rule coverage** | Extend synthetic enqueue beyond three `extras` models if NetBox excludes more types. |
| C | **Hash chain** | `previous_record_hash` + verification if append-only ledger is required. |
| C | **Disposal identity binding** | Approver/operator tied to NetBox users or ticket IDs vs CLI strings only. |
| C | **Phase 8 tests** | E2E export × dashboard × disposal × legal hold; harness-driven payload permutations. |

## Next implementation targets (ranked)

**For 1.0.0**, follow milestones in [RELEASE_1.0_PLAN.md](./RELEASE_1.0_PLAN.md) §4 (M1–M5). The items below remain a sensible technical ordering inside that plan:

1. **Provenance-aware verification** — **Shipped** (see gap table): config, CLI, compliance API/dashboard.
2. **Reconciliation UX** — **Shipped:** `ArchiveReconciliationRun`, default persist on `reconcile_archived_deletions`, **`--no-persist`** to skip; UI + `reconciliation-summary` API (**best-effort 1.0** target met).
3. **Phase 6 interactive flows** — **Shipped** for NetBox UI + existing permissions (see summary table). Optional follow-ons: REST actions, bulk disposal/hold from list.
4. **Org-specific runbook annexes** — Ticket templates, RACI, retention policy cross-walk (outside this repo unless you add `docs/examples/`; **not** a 1.0 plugin requirement).

## Retention prune vs `retention_days: None`

When `retention_days` is `None`, prune still marks **active** rows with **`retention_until` in the past**. It does **not** infer an age cut-off for rows whose `retention_until` is null; use global `retention_days`, **`--days N`**, or ensure `retention_until` is populated. The recurring cleanup job is scheduled only when **`retention_cleanup_job_interval_minutes`** is set **and** **`retention_days` and/or `retention_class_days`** is configured.

## Non-implementation reminders (still your responsibility)

- DB backups, IAM, SIEM, change management, WORM/offline evidence storage — see compliance plan **Non-Goals**.

## End-user documentation

- [OPERATIONS.md](./OPERATIONS.md) — verification, export, disposal, failures, prune, legal hold, permissions.
- [RECONCILIATION.md](./RECONCILIATION.md) — reconciliation and `--objectchange` for operators.

## Related code pointers

- Event pipeline: `netbox_archive/events.py`, `netbox_archive/plugin_config.py`
- Reconciliation: `netbox_archive/reconciliation.py`, `netbox_archive/management/commands/reconcile_archived_deletions.py`, model `ArchiveReconciliationRun` (`0011`), `ReconciliationRunSummaryAPIView`, `ReconciliationSummaryView` / template `reconciliation_summary.html`
- Verification: `netbox_archive/verification.py`
- Compliance API: `netbox_archive/api/views.py` (`ComplianceSummaryAPIView`)
- Capture failure log: `netbox_archive/views.py`, `netbox_archive/api/views.py` (`ArchiveCaptureFailureViewSet`), `netbox_archive/filtersets.py`, `netbox_archive/navigation.py`
- Governance UI: `ArchivedDeletionLegalHoldView`, `ArchivedDeletionDisposeView`, `ArchivedDeletionExportZipView`, `ExportEvidencePackageZipView` in `netbox_archive/views.py`; `ArchivedDeletionFilterSet` + list view in `filtersets.py` / `views.py`
