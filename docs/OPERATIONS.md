# Operations guide (verification, export, disposal, failures)

_Last updated: **2026-03-29**._

This guide is for **NetBox administrators, compliance reviewers, and archive operators**. It complements the reconciliation-focused [RECONCILIATION.md](./RECONCILIATION.md) with **verification**, **reporting**, **capture-failure triage**, **retention/prune**, **legal hold**, **evidence export**, and **disposal**.

Configuration reference remains in [README.md](../README.md). Phase-level context: [compliance-implementation-plan.md](./compliance-implementation-plan.md).

## How to run commands

Run management commands from the same environment you use for NetBox (venv or container), typically:

```bash
cd /opt/netbox/netbox   # or your install path
python manage.py <command> [options]
```

**Docker example** (adjust compose service name/path if yours differs):

```bash
docker compose exec netbox /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py verify_archived_deletions
```

## Quick reference

| Goal | Command |
|------|---------|
| Integrity & governance check | `verify_archived_deletions` |
| Persist integrity status on rows | `verify_archived_deletions --update-status` |
| Summary counts / breakdowns | `report_archived_deletions` / `--format json` |
| Reconcile counts & changelog vs archive | `reconcile_archived_deletions` — see [RECONCILIATION.md](./RECONCILIATION.md) |
| Mark expired rows pending disposal | `prune_archived_deletions` |
| Apply / release legal hold | `set_archived_deletion_legal_hold` |
| Evidence package to disk | `export_archived_deletions --output-dir <path>` |
| Destroy pending archive rows (after approval) | `dispose_archived_deletions` |

---

## 1. Verification (`verify_archived_deletions`)

### What it checks

The command evaluates **all** archived deletion rows (unless you pass `--pk` one or more times) and reports:

- **Per-row hash** matches the canonical evidence payload.
- **Required metadata** fields are present (non-empty where required by the verifier).
- **Governance:** e.g. legal hold must not be combined with pending disposal in a violating way; expired rows should be dispositioned per policy; disposal ledger rows must carry approval metadata and **different** approver vs operator where enforced.
- **Strict provenance (optional):** when enabled, rows where key provenance columns still hold the literal `unavailable` sentinel are reported as findings (`provenance_unavailable`). Enable via `PLUGINS_CONFIG["strict_provenance_verification"]` or CLI flags below.
- **Unresolved `ArchiveCaptureFailure`** rows (any failure with `resolved_at` empty).

Errors are printed as individual lines; the command ends with a one-line summary counts line.

### Exit code

- **0** — no findings (`failure_count` is zero).
- **Non-zero** — any integrity or governance finding, or unresolved capture failures (via `CommandError`).

Use this in **scheduled jobs or CI** only after tuning noise (e.g. resolve historical failures first).

### Updating stored integrity status

To write results back to `ArchivedDeletion.integrity_status` and `integrity_verified_at`:

```bash
python manage.py verify_archived_deletions --update-status
```

Scope to specific rows:

```bash
python manage.py verify_archived_deletions --pk 1001 --pk 1002 --update-status
```

**Strict provenance** (optional, for policies that require real actor/request/IP/timestamp metadata rather than the `unavailable` placeholder):

- **Config:** set `PLUGINS_CONFIG["netbox_archive"]["strict_provenance_verification"]` to `true` so verification, the compliance summary API, and the compliance dashboard use strict checks by default.
- **CLI override:** `verify_archived_deletions --strict-provenance` forces strict mode for that run; `--no-strict-provenance` forces it off even when config enables it.

Fields checked: `actor_display_name`, `request_path`, `request_method`, `source_ip`, `event_occurred_at_status`, and `change_reference` when they still equal the configured `unavailable` sentinel.

**Note:** Many archives legitimately retain `unavailable` (e.g. deletes outside a request context). Turn strict mode on only when your control narrative requires it.

### Suggested cadence

| Environment | Suggestion |
|-------------|------------|
| Production | Weekly or monthly full run; **daily** if you have heavy delete volume or regulatory sampling. |
| After upgrade / plugin change | Full run with `--update-status` after validating in a staging clone. |
| Before audit window | Full run; archive console output or re-run with logging. |

### UI / API

Users with **`netbox_archive.verify_archiveddeletion`** can open the **compliance dashboard** and **compliance summary API** (see NetBox plugin navigation) for a rolled-up view aligned with verification logic (including **aggregate** capture-failure counts). **Row-level** failure history is a separate permission — see [§4](#4-archive-capture-failures-triage).

---

## 2. Reporting (`report_archived_deletions`)

Human-readable or JSON summaries:

- Totals and breakdowns for archived deletions (by object type, retention class, actor, integrity status, legal hold, disposition).
- Disposals and capture-failure counts (including unresolved).

Examples:

```bash
python manage.py report_archived_deletions
python manage.py report_archived_deletions --days 30
python manage.py report_archived_deletions --days 30 --format json
```

Use JSON for **tickets, dashboards, or archival** alongside verification output.

---

## 3. Reconciliation

**Changelog vs archive** correlation, capture-failure counts, and CI fail flags are covered in **[RECONCILIATION.md](./RECONCILIATION.md)**. Run reconciliation on a schedule that matches your risk tolerance (e.g. daily with `--days 1`).

**Latest run in NetBox:** each command execution **persists** a summary row by default (see **Persisted summary** in [RECONCILIATION.md](./RECONCILIATION.md#persisted-summary-in-netbox-ui-and-api)). Users with **`netbox_archive.view_archiveddeletion`** can open **Reconciliation summary** under the plugin menu or call **`GET /api/plugins/netbox_archive/reconciliation-summary/`**. Use **`--no-persist`** on the command when you do not want a stored row.

---

## 4. Archive capture failures (triage)

Failures are stored in **`ArchiveCaptureFailure`** when the pipeline cannot archive a delete (incomplete event identity, unsupported type, persist error, etc.).

### Failure reasons (short)

| Reason | Typical meaning |
|--------|-----------------|
| `incomplete_identity` | Delete event missing `object_type` / `object_id` (or equivalent). |
| `unsupported_object_type` | Content type could not be resolved. |
| `archive_persist_failed` | Exception while building or saving `ArchivedDeletion`. |

Rows may **repeat** (`occurrences`, `last_seen_at`); **`resolved_at`** is set when a later successful archive lines up with the same identity (where applicable).

### UI and REST API (searchable history)

Users with **`netbox_archive.view_log_archivecapturefailure`** (“Can view archive capture failure records”) can browse failures without using raw SQL. The codename ends with `_archivecapturefailure` so NetBox can attach **object permissions** to the `ArchiveCaptureFailure` type; list and API checks use this permission (not the generic `view_archivecapturefailure` default, if you rely on least privilege).

| Surface | Location |
|---------|----------|
| Plugin menu | **Capture failure log** (hidden unless the user has the permission) |
| List (filters + search) | `/plugins/netbox-archive/capture-failures/` |
| Detail (includes `event_payload`) | `/plugins/netbox-archive/capture-failures/<id>/` |
| REST list | `GET /api/plugins/netbox_archive/archive-capture-failures/` |
| REST detail | `GET /api/plugins/netbox_archive/archive-capture-failures/<id>/` |

Endpoints are **read-only** (list and retrieve). List filters use query parameters (same semantics as the UI):

- **`q`** — search across object id, object type label, failure message, and event type
- **`object_id`** — contains match
- **`failure_reason`** — one or more of `incomplete_identity`, `unsupported_object_type`, `archive_persist_failed`
- **`request_id`** — UUID
- **`resolved`** — `true` or `false` (resolved vs unresolved)
- **`created_after`**, **`created_before`** — ISO 8601 datetimes on `created_at`
- **`object_type`** — ContentType primary key

Treat **`event_payload`** on detail/API responses as **sensitive** (may contain operational or request-derived data).

**Aggregates (unchanged):** Users with **`netbox_archive.verify_archiveddeletion`** still see rolled-up capture-failure counts on the **compliance dashboard** and **compliance summary API**; that does not grant row-level failure log access.

### Operational response

1. Run **`reconcile_archived_deletions --days N`** and note **unresolved** failure counts by reason.
2. Run **`verify_archived_deletions`** — unresolved failures are also surfaced as findings.
3. **Inspect rows** via the **capture failure log** UI or REST API above, or use the **database** (Django shell / read-only SQL) for ad hoc queries and bulk export.
4. **Remediate root cause** (configuration, NetBox upgrade, event payload shape) and confirm new deletes archive cleanly.
5. Re-run verification; failures that are **truly obsolete** may remain until superseded by matching successful archives or manual data cleanup per your policy.

---

## 5. Retention and prune (`prune_archived_deletions`)

**Prune does not delete evidence immediately.** It **marks** eligible **active** rows as **pending disposal** (respecting legal hold). Two modes:

| Config | What prune evaluates |
|--------|----------------------|
| **`retention_days`** set (global) | Rows with **`retention_until` &lt; now**, **or** rows with **null** `retention_until` whose **`deleted_at`** is older than the global cut-off (`now − retention_days`). |
| **`retention_days`** is **`None`** | Only rows with a **non-null** **`retention_until` &lt; now**. Rows with **no** `retention_until` stay active (no implicit age cut-off). Use **`--days N`** for a one-off global cut-off, or set global `retention_days`, or ensure archives carry `retention_until` via `retention_class_days` / prior config. |

```bash
python manage.py prune_archived_deletions
python manage.py prune_archived_deletions --days 90
python manage.py prune_archived_deletions --dry-run
```

A **scheduled NetBox job** is registered when **`retention_cleanup_job_interval_minutes`** is set **and** you have **`retention_days`** and/or **`retention_class_days`** configured ([README.md](../README.md)).

---

## 6. Legal hold (`set_archived_deletion_legal_hold`)

Held rows must not be disposed; prune should not mark held rows as pending in normal flows.

### NetBox UI

Users with **`netbox_archive.manage_legal_hold_archiveddeletion`** can apply or release a hold from the **archived deletion detail** page: **`/plugins/netbox-archive/archived-deletions/<id>/`** (form posts to **`…/archived-deletions/<id>/legal-hold/`**). The signed-in username is recorded as the actor; the reason is required. Same audit trail as the CLI command (`ArchivedDeletionLegalHoldAction`).

```bash
python manage.py set_archived_deletion_legal_hold --pk 100 --hold --actor compliance --reason "Matter 2025-04 open"
python manage.py set_archived_deletion_legal_hold --pk 100 --release --actor compliance --reason "Matter closed"
```

Actions are **audited** (`ArchivedDeletionLegalHoldAction`). Use **distinct, meaningful** `actor` strings (or future user-bound identities) for your control narrative.

---

## 7. Evidence export (`export_archived_deletions`)

Produces a **package** under `--output-dir`: JSON payloads, CSV summary, manifest with **per-file and overall hashes**, plus related tables (e.g. disposals, legal-hold actions) as implemented in code.

### NetBox UI

Users with **`netbox_archive.export_archiveddeletion`** can download the same ZIP shape in the browser:

| Surface | URL / action |
|---------|----------------|
| Full package (optional `?days=N`) | **`/plugins/netbox-archive/export/evidence-package.zip`** — also linked from the **compliance dashboard** |
| Single archived row (optional `?days=N` to intersect the window) | **`/plugins/netbox-archive/archived-deletions/<id>/export.zip`** — card on the **archived deletion detail** page |

CLI export to a filesystem path remains preferable for **scheduled jobs** and **air-gapped** handoff naming.

```bash
python manage.py export_archived_deletions --output-dir /secure/exports/archive-run-20260329
python manage.py export_archived_deletions --output-dir /secure/exports/archive-week --days 7
```

### Export-before-dispose (recommended)

For long retention or litigation readiness:

1. **Export** a window that covers rows you are about to dispose (or export full if policy requires).
2. **Verify** package hashes and store the manifest with your records.
3. **Then** run **disposal** for approved pending rows.

After disposal, **full archived JSON for those objects is removed** from `ArchivedDeletion`; the **disposal ledger** retains summary metadata and hashes, not necessarily the entire payload.

Protect **`--output-dir`** with filesystem permissions and backup policy consistent with your **ISO / SOX** environment (plugin does not upload to WORM for you).

---

## 8. Disposal (`dispose_archived_deletions`) — checklist

**Separation of duties:** `--approved-by` and `--disposed-by` must be **different** strings (enforced).

### NetBox UI

Disposal from the browser is limited to **one row at a time**, only when **`retention_disposition`** is **`pending-disposal`** and the row is **not** on legal hold. The user needs **`netbox_archive.approve_disposal_archiveddeletion`** and **`netbox_archive.delete_archiveddeletion`**. The form on **`/plugins/netbox-archive/archived-deletions/<id>/`** posts to **`…/dispose/`**; approver and operator identities are entered as text (must differ), matching the CLI model. **Dry run** is supported via the checkbox.

### Suggested checklist

1. **Prune** (or confirm rows are already `pending-disposal` by policy).
2. **Review** pending list in NetBox UI (Archived deletions) or via `report_archived_deletions`.
3. **Legal hold:** confirm no target row is on hold (or exclude held rows; disposal skips held records).
4. **Export** evidence package for the scope if required (see **Evidence export** above).
5. **Verify** integrity for the scope if required (`verify_archived_deletions --pk ...`).
6. **Dispose** with documented approver and operator:

```bash
python manage.py dispose_archived_deletions --pk 100 --approved-by compliance-jdoe --disposed-by archive-ops --reason "Retention expired per policy 7.3"
# or batch:
python manage.py dispose_archived_deletions --all-pending --approved-by compliance-jdoe --disposed-by archive-ops --reason "Monthly approved disposal"
```

7. **Dry run first** when batching:

```bash
python manage.py dispose_archived_deletions --all-pending --approved-by a --disposed-by b --reason "test" --dry-run
```

8. **Record** ticket IDs in your change system; map `approved_by` / `disposed_by` to real identities per your SoD policy.

---

## 9. Permissions (summary)

Typical permissions (exact codenames in NetBox **Admin → Users → Permissions / Object permissions**):

- **View archived deletions** (`view_archiveddeletion`) — standard model view; archived deletion list/detail UI, most archived-deletion REST endpoints, **reconciliation summary** UI, and **`reconciliation-summary`** REST endpoint (latest persisted `reconcile_archived_deletions` output)
- **Verify** (`verify_archiveddeletion`) — compliance dashboard / compliance summary API
- **Export** (`export_archiveddeletion`)
- **Legal hold** (`manage_legal_hold_archiveddeletion`)
- **Disposal approve** (`approve_disposal_archiveddeletion`) — together with **`delete_archiveddeletion`**, allows disposal from the archived deletion **detail** UI (pending-disposal rows only); CLI remains for batch (`--all-pending`, etc.)
- **Capture failure log** (`view_log_archivecapturefailure`) — capture failure list/detail UI and `archive-capture-failures` REST API only (read-only)

Grant **least privilege**; keep verification, disposal paths, and **failure log** access **separate** where possible.

---

## 10. Related documentation

| Document | Use |
|----------|-----|
| [RECONCILIATION.md](./RECONCILIATION.md) | Changelog vs archive, `reconcile_archived_deletions --objectchange`, persisted summary (UI/API) |
| [README.md](../README.md) | `PLUGINS_CONFIG`, all command names, dev stack |
| [IMPLEMENTATION_GAPS.md](./IMPLEMENTATION_GAPS.md) | Product backlog and ranked next engineering targets |
| [compliance-implementation-plan.md](./compliance-implementation-plan.md) | Phase intent vs implementation |
| [ROADMAP.md](./ROADMAP.md) | Version and harness direction |

---

## Non-goals (organizational)

This plugin does **not** replace **database backups**, **IAM reviews**, **SIEM retention**, or **enterprise WORM storage**. Align exports and runbooks with those controls separately.
