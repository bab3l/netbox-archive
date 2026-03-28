# Compliance Implementation Plan

## Objective

Extend `netbox_archive` from a best-effort delete archive into a retention and validation control that is more credible for SOX-style evidence retention and ISO 20000 operational control validation.

This plan assumes the current plugin already:

- captures deleted-object payloads and journal entries
- exposes read-only UI and API views for archived deletions
- supports retention-based cleanup
- has passing tests and static analysis

The work below focuses on four control goals:

1. preserve evidence reliably
2. make retained records tamper-evident
3. prove archive completeness and integrity
4. support validation and audit workflows

## Target Outcomes

By the end of this plan, the plugin should support:

- immutable or effectively immutable archive records
- tamper-evident record integrity checks
- legal hold and retention classification
- reconciliation of archive failures and missed events
- explicit verification commands and reports
- auditable disposal workflows
- exportable evidence packages for review and audit

## Implementation Status

Status as of 2026-03-22.

- Phase 1: complete
	- tamper-evident archive fields, canonical hashing, immutability checks, and verification command are implemented
- Phase 2: complete
	- retention classification and provenance fields for actor display name, request path, request method, source IP, event timestamp, and change reference are implemented with explicit unavailable markers
- Phase 3: complete
	- retention windows, legal hold, pending-disposal workflow, disposal ledger, and disposal approval metadata are implemented
- Phase 4: complete
	- archive capture failures and reconciliation reporting are implemented
- Phase 5: complete
	- verification now checks integrity and governance conditions, and reporting is available in text and JSON formats with UI/API summaries
- Phase 6: partial
	- dedicated compliance permissions, legal-hold audit entries, permission-gated compliance summary surfaces, and disposal separation-of-duties enforcement are implemented
	- remaining work is to extend those permissions to any future interactive approval/export workflows beyond CLI and summary surfaces
- Phase 7: complete
	- evidence package export, CSV summaries, and manifest hashing are implemented
- Phase 8: partial
	- tests exist for integrity, provenance, retention, disposal, reconciliation, reporting, access control, and export package integrity
	- broader end-to-end workflow coverage now includes compliance summary/dashboard regressions and export filtering across disposals and legal-hold actions
	- local runtime observation of real delete-event shapes is now available as an opt-in development aid for future provenance hardening

## Phase 1: Tamper-Evident Archive Records

### Goal

Make each archived deletion independently verifiable and resistant to silent modification.

### Changes

Add the following fields to `ArchivedDeletion`:

- `captured_at`
- `event_occurred_at`
- `archive_schema_version`
- `record_hash`
- `hash_algorithm`
- `previous_record_hash`
- `integrity_status`

Update archive construction to:

- build a canonical JSON payload from the evidence fields
- hash the canonical payload using a stable algorithm such as SHA-256
- optionally chain records using `previous_record_hash`
- store the schema version used for serialization

Add model-layer protections to prevent routine update/delete operations on archived rows.

### Acceptance Criteria

- each new archive row contains a deterministic hash
- identical evidence produces the same hash across runs
- modifying a row causes a verification failure
- ordinary application flows cannot edit archived rows through the model or UI

## Phase 2: Provenance and Evidence Quality

### Goal

Capture enough context to support audit review and operational validation.

### Changes

Extend archived metadata to include:

- actor display name
- request path
- request method
- source IP if available
- originating event timestamp if available
- deletion reason or changelog rationale
- change ticket or reference ID when present
- archive capture source

Where event metadata is missing, explicitly mark fields as unavailable rather than leaving ambiguous blanks.

Add a `retention_class` field so records can be categorized, for example:

- `financial-control`
- `service-management`
- `operational`
- `investigation`

### Acceptance Criteria

- archived records distinguish between missing and present provenance
- archive payload contains sufficient actor and request metadata for review
- records can be grouped by retention class

## Phase 3: Retention Governance and Legal Hold

### Goal

Replace simple age-based deletion with governed retention behavior.

### Changes

Add fields such as:

- `retention_until`
- `legal_hold`
- `legal_hold_reason`
- `retention_disposition`
- `disposed_at`
- `disposed_by`

Change retention processing so it:

- never deletes records on legal hold
- computes retention expiry per record or per class
- marks records as disposal-eligible before deleting them
- records who approved disposal and when

Split current cleanup behavior into two steps:

1. identify and mark disposal candidates
2. dispose of approved candidates

### Acceptance Criteria

- legal hold blocks disposal
- records can have different retention windows by class
- disposal decisions are auditable
- direct retention cleanup no longer bypasses governance

## Phase 4: Archive Completeness and Failure Handling

### Goal

Prove the archive is complete enough to rely on during review.

### Changes

Create a new model for archive failures or skipped events, for example `ArchiveCaptureFailure`, containing:

- failure timestamp
- event type
- object identity details
- failure reason
- raw event payload snapshot
- retry status
- resolved status

Update the event pipeline so skipped or failed archive events are persisted instead of only logged.

Add a reconciliation command that:

- enumerates archived deletions by period
- enumerates recorded failures by period
- reports unresolved failures
- flags duplicate or suspiciously missing events

### Acceptance Criteria

- every skipped or failed archive attempt is queryable
- unresolved failures are visible through CLI and UI/API
- reconciliation reports can be run for a date range

## Phase 5: Verification and Validation Tooling

### Goal

Make the plugin usable as a validation control instead of only a retention store.

### Changes

Add a management command such as `verify_archived_deletions` that checks:

- row hash validity
- hash-chain continuity
- required metadata presence
- legal-hold violations
- expired-but-not-disposed records
- disposed-without-approval records
- unresolved archive failures

Add a second command such as `report_archived_deletions` that produces summary reports by:

- date range
- object type
- retention class
- actor
- integrity status
- hold status

Expose verification summaries in the UI and API.

### Acceptance Criteria

- verification command exits non-zero on integrity or governance violations
- report command produces machine-readable and human-readable summaries
- UI shows archive health indicators

## Phase 6: Access Control and Separation of Duties

### Goal

Separate archive access, validation, and disposal approvals from normal operators.

### Changes

Introduce distinct permissions or roles for:

- view archived evidence
- export archived evidence
- verify archive integrity
- manage legal holds
- approve disposal

Restrict sensitive operations so the same user cannot both alter retention policy and approve disposal without a second control.

### Acceptance Criteria

- archive evidence access can be limited to compliance reviewers
- disposal approval is separable from normal operational access
- legal hold management is auditable

### Current Status

- distinct compliance permissions are defined on `ArchivedDeletion`
- compliance dashboard and compliance summary API require verification permission
- legal hold actions are audited with actor and reason
- disposal now enforces distinct approver and operator identities

## Phase 7: Evidence Export

### Goal

Support external audit and review workflows.

### Changes

Add export capability for:

- JSON evidence packages
- CSV summary reports
- manifest files containing totals and hashes

Each export package should include:

- generation timestamp
- filter criteria
- record count
- overall package hash
- individual record hashes
- tool version and schema version

### Acceptance Criteria

- auditors can receive a portable evidence package
- exported package integrity can be rechecked outside NetBox

### Current Status

- export command produces JSON evidence payloads, a CSV summary report, and a manifest with file-level hashes and an overall package hash
- package manifests include generation time, filters, record counts, tool version, schema version, and individual record hashes for archived deletions and disposals

## Phase 8: Test Coverage Expansion

### Goal

Back the compliance-oriented behavior with explicit tests.

### Required Test Areas

- hash generation stability
- hash verification failure detection
- update/delete blocking on archived rows
- legal hold behavior
- retention class handling
- disposal approval workflow
- capture failure persistence
- reconciliation output
- verification command failures and successes
- permission enforcement for evidence access and disposal approval
- export manifest correctness

## Delivery Sequence

Recommended build order:

1. tamper-evident fields and canonical hashing
2. verification command for hash and metadata validation
3. archive failure persistence and reconciliation reporting
4. retention classes and legal hold
5. governed disposal workflow
6. role and permission separation
7. export packages and summary reporting
8. UI refinement and operational dashboards

## Minimum Viable Compliance Upgrade

If implementation needs to be incremental, start with this smallest valuable slice:

1. add `archive_schema_version`, `captured_at`, `record_hash`, `hash_algorithm`
2. add a canonical serializer and SHA-256 hash computation
3. add `verify_archived_deletions`
4. persist skipped archive events to a failure table
5. add `legal_hold` and block cleanup of held records

That subset does not complete a full compliance solution, but it materially improves evidentiary credibility and validation utility.

## Non-Goals

This plugin alone should not be treated as the sole compliance control for SOX or ISO 20000. It should be part of a broader control environment including:

- database backup and recovery controls
- platform access controls
- logging and SIEM retention
- change management workflow controls
- externalized storage protections where required

## Recommended Next Implementation Task

Start the remaining Phase 8 expansion work:

- add broader end-to-end coverage for export workflows and compliance dashboard surfaces
- add more provenance-source permutations from real event payload shapes as they are observed
- expand governance regression coverage around disposal, legal-hold, and export interactions

That hardens the current compliance feature set rather than adding a new major capability area.

## Related documents

- [PROJECT_PLAN.md](./PROJECT_PLAN.md) — repository boundaries, quality gates, success criteria
- [ROADMAP.md](./ROADMAP.md) — NetBox version ladder and harness performance track
- [AGENTS.md](../AGENTS.md) — contributor and agent onboarding
- [MULTI_ROOT_WORKSPACE.md](./MULTI_ROOT_WORKSPACE.md) — plugin + harness in one VS Code / Cursor workspace
