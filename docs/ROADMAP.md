# Roadmap

## Version strategy: NetBox support ladder

**Pinned first release:** NetBox **4.1.11** (production-aligned). The plugin and dev dependencies (Django, DRF, etc.) should stay consistent with that NetBox line until a deliberate bump.

**Future tracks (high level):**

1. **Maintenance on 4.1.x** — bugfixes, compliance hardening, tests, documentation; no breaking API churn.
2. **Minor bumps within 4.x** — adopt when you run them in production; run full test suite and harness smoke on the target patch.
3. **Breaking NetBox releases** — for each major (or documented breaking minor), plan a **compat branch or release series**:
   - Diff plugin registration, event/signal APIs, model imports, and REST patterns against NetBox release notes.
   - Adjust capture/serialization only where NetBox’s delete payload or object graph changed.
   - Re-run harness scenarios for high-value families (see harness `docs/high-value-family-backlog.md`).
4. **Long-term goal:** support **current** NetBox with a clear matrix in this file (version → plugin release).

Concrete version rows should be appended here as you ship:

| NetBox range | Plugin release | Notes |
|--------------|----------------|-------|
| 4.1.11 | 0.1.x (initial) | Baseline |
| *TBD* | *TBD* | Next target after production moves |

## Plugin feature backlog (near term)

Aligned with [compliance-implementation-plan.md](./compliance-implementation-plan.md):

- **Phase 6 completion:** extend compliance permissions to any new interactive approval/export flows beyond CLI and summary surfaces.
- **Phase 8 expansion:** more E2E coverage for export, dashboard, disposal × legal hold × export interactions; more provenance permutations from real `debug_capture_delete_events` samples.
- **Documentation:** operator pack in [OPERATIONS.md](./OPERATIONS.md) and [RECONCILIATION.md](./RECONCILIATION.md). See [IMPLEMENTATION_GAPS.md](./IMPLEMENTATION_GAPS.md#next-implementation-targets-ranked) for ranked next **engineering** targets.

## Compliance and capture hardening backlog

Items identified from gap review (capture reliability, retention evidence, and audit posture):

- **Monitoring and runbooks:** follow [OPERATIONS.md](./OPERATIONS.md) for verification, export-before-dispose, disposal, and failure triage; [RECONCILIATION.md](./RECONCILIATION.md) for changelog correlation.
- **Reconciliation follow-ons:** **Done (CLI + docs):** `--objectchange` vs `core.ObjectChange`, JSON, fail flags, [RECONCILIATION.md](./RECONCILIATION.md). **Open:** UI/API surfacing, non-changelog correlation, extra heuristics.
- **Provenance-aware verification:** treat literal `unavailable` provenance (or missing real actor/path/IP) as warnings or failures where policies require strong audit trail.
- **Retention classification automation:** map object types, tags, or roles to `retention_class` instead of defaulting everything to `operational` unless the event supplies a class.
- **Optional hash chaining:** implement `previous_record_hash` (per Phase 1 doc) if append-only ledger semantics are required beyond per-row SHA-256.
- **Event-rule coverage:** extend the synthetic enqueue pattern beyond Bookmark/Notification/Subscription for any other models NetBox excludes from `event_rules`.
- **Disposal / SoD binding:** optional binding of approver/operator metadata to NetBox users or external ticket IDs when CLI strings are insufficient for control narratives.
- **Post-disposal evidence:** procedural + optional tooling reminders—full payloads exist only until disposal unless exported or the archive DB is backed up.

## netbox-archive-harness: scale and performance

**Problem:** Large manifest scenario counts and UI/API paths are slow when executed strictly sequentially.

**Directions (harness repo):**

1. **Runner concurrency** — bounded worker pool for independent scenarios (respect NetBox rate limits and DB contention); explicit “serial only” flag per scenario for ordering-sensitive cases.
2. **Sharding** — run manifest subsets by tag, app label, or CI matrix shard (`--only`, `--shard k/n`).
3. **Reuse session/auth** — single login per process; connection pooling where applicable.
4. **Selective depth** — default CI runs “smoke” manifest; nightly runs full manifest.
5. **Observability** — per-scenario timings in logs to find tail latency.

Cross-link harness design notes: `netbox-archive-harness/docs/manifest-runner-plan.md`.

## Decisions

_Use this section for short dated decisions that affect agents and contributors._

- **2026-03-28:** `PLUGINS_CONFIG["netbox_archive"]["archive_delete_events"]` and `["archive_journal_entries"]` gate delete archiving, debug observation, capture-failure recording for deletes, synthetic enqueue for event-rule exclusions, and journal capture respectively (see `README.md`).
- **2026-03-28:** `reconcile_archived_deletions --objectchange --days N` adds `core.ObjectChange` delete correlation (see `netbox_archive/reconciliation.py`, `README.md`).
- **2026-03-29:** `ArchiveCaptureFailure` read-only list/detail UI and REST `archive-capture-failures` are gated by `netbox_archive.view_log_archivecapturefailure` (see `docs/OPERATIONS.md`).
