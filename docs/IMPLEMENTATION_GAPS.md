# Implementation gaps and next targets

Last reviewed: **2026-03-29**. This complements [ROADMAP.md](./ROADMAP.md) (themes and decisions) and [compliance-implementation-plan.md](./compliance-implementation-plan.md) (phases).

## Current implementation state (summary)

What the **netbox-archive** plugin does today in production-oriented terms:

| Area | Status |
|------|--------|
| **Delete capture** | Archives `OBJECT_DELETED` pipeline events into immutable `ArchivedDeletion` rows when `archive_delete_events` is true; synthetic enqueue for Bookmark, Notification, Subscription; failures recorded as `ArchiveCaptureFailure`. |
| **Config** | `archive_delete_events` and `archive_journal_entries` in `PLUGINS_CONFIG` are enforced (`plugin_config.py`). |
| **Integrity** | Per-row SHA-256 over canonical payload; model immutability for evidence fields; `verify_archived_deletions` and compliance summary. **No** hash chain (`previous_record_hash`). |
| **Provenance** | Actor, request path/method, IP, timestamps, change reference—with literal `unavailable` where missing. |
| **Retention / disposal** | Classes, `retention_until`, legal hold, pending disposal → CLI disposal with ledger and separation of duties. |
| **Reporting / export** | `report_archived_deletions`, evidence export with manifest, compliance dashboard (permission-gated). |
| **Capture failure log** | Read-only UI (`/plugins/netbox-archive/capture-failures/`) and REST `archive-capture-failures` with filters/search; permission `view_log_archivecapturefailure` (see [OPERATIONS.md](./OPERATIONS.md#4-archive-capture-failures-triage)). |
| **Reconciliation** | `reconcile_archived_deletions`: counts + unresolved failures; **`--objectchange --days N`** matches `core.ObjectChange` deletes to archives (missing, duplicates, orphans), JSON + fail flags. **End-user doc:** [RECONCILIATION.md](./RECONCILIATION.md). |
| **Operator docs** | **[OPERATIONS.md](./OPERATIONS.md)** — verification, reporting, capture-failure triage, prune, legal hold, export-before-dispose, disposal checklist, permissions. |
| **Tests** | Django suite under `netbox_archive.tests` (run inside NetBox); includes reconciliation unit tests, plugin flags, delete-target registry. |
| **Harness** | Sibling **netbox-archive-harness** repo for broader delete scenarios (not in this package). |

## Gap list (by theme)

| Priority | Gap | Notes |
|----------|-----|-------|
| A | **Operator runbooks** | **Shipped:** [OPERATIONS.md](./OPERATIONS.md) + [RECONCILIATION.md](./RECONCILIATION.md). Optional later: org-specific annexes (ticket templates, RACI). |
| A | **Provenance-aware verification** | Optional strict mode: flag or fail when provenance is literally `unavailable` if policy requires real actor/path/IP. |
| B | **Reconciliation follow-ons** | Surface results in NetBox UI or read-only API; correlation outside `ObjectChange`; richer “suspicious” heuristics. |
| B | **Phase 6 — interactive governance** | Legal hold, disposal approval, or export triggers from NetBox UI with existing permission model. |
| C | **Retention prune vs `retention_days: None`** | Today prune skips all expiry marking when global days unset; may surprise operators using only per-class windows—UX, docs, or behavior split. |
| C | **Retention class automation** | Map object types/tags to `retention_class` instead of defaulting to `operational`. |
| C | **Event-rule coverage** | Extend synthetic enqueue beyond three `extras` models if NetBox excludes more types. |
| C | **Hash chain** | `previous_record_hash` + verification if append-only ledger is required. |
| C | **Disposal identity binding** | Approver/operator tied to NetBox users or ticket IDs vs CLI strings only. |
| C | **Phase 8 tests** | E2E export × dashboard × disposal × legal hold; harness-driven payload permutations. |

## Next implementation targets (ranked)

Suggested order for the **next engineering or doc sprints** (pick based on your control narrative):

1. **Provenance-aware verification** — Add optional flags or config to `verify_archived_deletions` / summary API so `unavailable` provenance can surface as findings.
2. **Reconciliation UX** — Persist or expose last run summary (job hook, simple model, or API) so operators do not rely only on CLI JSON in CI.
3. **Phase 6 interactive flows** — Start with lowest-risk surface (e.g. read-only reconciliation report page) before mutating legal hold/disposal from UI.
4. **Org-specific runbook annexes** — Ticket templates, RACI, retention policy cross-walk (outside this repo unless you add `docs/examples/`).

## Retention prune vs `retention_days: None`

When `retention_days` is `None`, `prune_archived_deletions` returns immediately and does not evaluate `retention_until` or age-based cutoff. If you rely on scheduled prune to move expired rows to pending disposal, keep a numeric global `retention_days` or use explicit operational procedures.

## Non-implementation reminders (still your responsibility)

- DB backups, IAM, SIEM, change management, WORM/offline evidence storage — see compliance plan **Non-Goals**.

## End-user documentation

- [OPERATIONS.md](./OPERATIONS.md) — verification, export, disposal, failures, prune, legal hold, permissions.
- [RECONCILIATION.md](./RECONCILIATION.md) — reconciliation and `--objectchange` for operators.

## Related code pointers

- Event pipeline: `netbox_archive/events.py`, `netbox_archive/plugin_config.py`
- Reconciliation: `netbox_archive/reconciliation.py`, `netbox_archive/management/commands/reconcile_archived_deletions.py`
- Verification: `netbox_archive/verification.py`
- Compliance API: `netbox_archive/api/views.py` (`ComplianceSummaryAPIView`)
- Capture failure log: `netbox_archive/views.py`, `netbox_archive/api/views.py` (`ArchiveCaptureFailureViewSet`), `netbox_archive/filtersets.py`, `netbox_archive/navigation.py`
