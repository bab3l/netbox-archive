# Plan: netbox-archive 1.0.0 (full release)

Last updated: **2026-03-29**

This document is the working plan to reach a **1.0.0** release: stable semantics for operators, documented NetBox compatibility, and closure of [implementation gaps](./IMPLEMENTATION_GAPS.md) **to the best of our ability**, with explicit callouts where we defer scope to **1.x** so the tag stays honest.

**Companion docs:** [ROADMAP.md](./ROADMAP.md) (version ladder and long-term backlog), [IMPLEMENTATION_GAPS.md](./IMPLEMENTATION_GAPS.md) (gap inventory), [OPERATIONS.md](./OPERATIONS.md), [RECONCILIATION.md](./RECONCILIATION.md).

---

## 1. Definition of done for 1.0.0

We will tag **1.0.0** when all of the following are true:

1. **Release artifacts** — Version `1.0.0` in packaging metadata, **CHANGELOG** entry, git tag **`v1.0.0`**, and README/classifiers reflecting production-ready intent (not “Alpha” placeholder).
2. **Compatibility** — Documented matrix: supported NetBox line(s), upgrade steps from **0.1.x** (migrations, new permissions, config keys), and any breaking changes since last pre-1.0 tag.
3. **Quality gate** — Automated run of the plugin test suite **against the pinned NetBox version** (CI or documented mandatory pre-release step). Contributor story for **mypy** is resolved (CI with NetBox on `PYTHONPATH`, or documented official waiver and optional hook skip).
4. **Gap closure** — Every row in the gap list (Section 3) has a **1.0 disposition**: shipped, partially shipped with docs, or **explicitly deferred to 1.x** with rationale in this file and a short note in [IMPLEMENTATION_GAPS.md](./IMPLEMENTATION_GAPS.md).
5. **Operator readiness** — “Upgrading to 1.0” notes (permissions, migrations, reconcile/capture-failure workflows) live in README or OPERATIONS.

---

## 2. Workstreams (execution order)

Complete **2.1** early so parallel work has a green bar; use **2.2**–**2.4** as parallel tracks where possible.

### 2.1 Release engineering and hygiene

| # | Task | Exit criteria |
|---|------|-----------------|
| RE-1 | Add **CHANGELOG.md** (Keep a Changelog style or project standard) | All user-visible changes since 0.1.0 summarized; migrations and permissions called out. |
| RE-2 | Bump **`pyproject.toml`** / packaging to `version = "1.0.0"` | Classifiers and description match GA intent. |
| RE-3 | README: **compatibility table**, upgrade blurb, link to CHANGELOG | Matches [ROADMAP.md](./ROADMAP.md) ladder. |
| RE-4 | **Tag process** | Document `v1.0.0` tagging and optional PyPI/GitHub Release steps in README or CONTRIBUTING. |
| RE-5 | **SECURITY.md** or README security contact (optional but recommended) | Path for responsible disclosure stated. |

### 2.2 CI and developer experience

| # | Task | Exit criteria |
|---|------|-----------------|
| CI-1 | **NetBox-backed test job** | `manage.py test netbox_archive` (or equivalent) runs on supported NetBox in CI or documented release checklist with log artifact. |
| CI-2 | **mypy** | Either runs in CI with Django/NetBox stubs path, or CONTRIBUTING documents `SKIP=mypy` and states mypy is optional locally. |
| CI-3 | **Harness smoke** (sibling repo) | Documented minimal smoke run before 1.0 tag; automate if feasible. |

### 2.3 Implementation gaps → 1.0 disposition

See **Section 3** for the full gap table and targets.

### 2.4 Documentation pass

| # | Task | Exit criteria |
|---|------|-----------------|
| DOC-1 | **Upgrading to 1.0** section | OPERATIONS or README: migrations `0009`/`0010`/`0011`, `view_log_archivecapturefailure`, reconcile flags + persisted summary / `--no-persist`. |
| DOC-2 | **IMPLEMENTATION_GAPS.md** | “Last reviewed” updated; each gap references 1.0 disposition (link to subsection below). |
| DOC-3 | **ROADMAP.md** | 1.0 row in compatibility table; pointer to this plan. |

---

## 3. Gap list resolution for 1.0

Each item from [IMPLEMENTATION_GAPS.md](./IMPLEMENTATION_GAPS.md) is assigned a **1.0 target**. “Best effort” means we ship the best complete slice we can; if we cannot, we **document deferral** and do not claim the feature under 1.0 guarantees.

| Priority | Gap | 1.0 target (best effort) | Done when |
|----------|-----|---------------------------|-----------|
| A | Operator runbooks | **Close** | OPERATIONS + RECONCILIATION reviewed for 1.0 accuracy; upgrade blurb added (2.4). |
| A | Provenance-aware verification | **Shipped** | `strict_provenance_verification` in `PLUGINS_CONFIG`, CLI `--strict-provenance` / `--no-strict-provenance`, `verify_archive_health(strict_provenance=...)`, compliance API/dashboard follow config. Documented in [OPERATIONS.md](./OPERATIONS.md) and [README.md](../README.md). |
| B | Reconciliation follow-ons (UI/API) | **Shipped (preferred slice)** | **`ArchiveReconciliationRun`** stores each command summary (append-only); default persist on `reconcile_archived_deletions`, **`--no-persist`** to skip. **UI:** `/plugins/netbox-archive/reconciliation/`. **API:** `GET /api/plugins/netbox_archive/reconciliation-summary/` (`view_archiveddeletion`). **404** until first persisted run. Docs: [RECONCILIATION.md](./RECONCILIATION.md), [OPERATIONS.md](./OPERATIONS.md#3-reconciliation). Broader follow-ons (non-`ObjectChange` correlation, heuristics) remain backlog. |
| B | Phase 6 — interactive governance | **Shipped** | Legal hold, disposal (pending-disposal, SoD), and evidence ZIP from **NetBox UI** with the same permission model as CLI; archived deletion **list** filters. **Optional 1.x:** REST mutating endpoints, bulk actions. |
| C | Retention prune vs `retention_days: None` | **Shipped** | Prune uses **`retention_until` only** when global `retention_days` unset; job schedules when class and/or global retention is configured; **`--days`** overrides; tests + [OPERATIONS.md](./OPERATIONS.md#5-retention-and-prune-prune_archived_deletions). |
| C | Retention class automation | **Best effort** | **Preferred:** `PLUGINS_CONFIG` mapping (e.g. object type → class) or documented extension hook. **Minimum:** design + doc in IMPLEMENTATION_GAPS / ROADMAP as post-1.0 if not implemented. |
| C | Event-rule coverage | **Best effort** | Audit NetBox 4.1.x for models excluded from `event_rules`; extend `signals.py` list **or** document “known exclusions” and capture-failure expectations. |
| C | Hash chain (`previous_record_hash`) | **Assess** | If compliance plan **requires** append-only chain for GA, schedule implementation. **Otherwise:** explicitly **defer to 1.x** and state in README that 1.0 guarantees **per-row** integrity hash only. |
| C | Disposal identity binding | **Best effort** | **Preferred:** optional structured fields (e.g. ticket id) on disposal path. **Minimum:** document CLI string model as intentional for 1.0; link to future enhancement. |
| C | Phase 8 tests / harness | **Best effort** | Expand plugin tests for export × verify × disposal × legal hold intersections where cheap; run harness smoke per CI-3. |

### 3.1 Explicit non-goals for 1.0.0 (unless policy overrides)

These remain **out of scope** for the 1.0.0 tag unless your org elevates them:

- Org-specific RACI annexes, ticket templates (outside repo).
- Bulk mutating governance from the **list** view only (without opening each row); per-row **detail** UI and CLI batch commands are **shipped**.
- Hash chain **if** not required by your compliance sign-off.

---

## 4. Suggested milestone breakdown

| Milestone | Focus | Outputs |
|-----------|--------|---------|
| **M1 — Bar is green** | CI-1, CI-2, RE-1 started | Tests run on NetBox; CHANGELOG scaffold |
| **M2 — Gaps A + retention clarity** | Provenance verification; retention `None` behavior or docs/tests | Operators can enforce provenance policy optionally; retention story unambiguous |
| **M3 — Reconciliation visibility** | Gap B minimum/preferred | **Done:** persisted summary + API + read-only UI (see §3 row B) |
| **M4 — Release candidate** | RE-2–RE-5, DOC-*, gap table 100% dispositioned | RC tag or `1.0.0rc1` optional |
| **M5 — 1.0.0** | Final doc pass, harness smoke, tag | `v1.0.0`, ROADMAP table updated |

---

## 5. Tracking

- Check off rows in this document as work completes (PRs may reference `docs/RELEASE_1.0_PLAN.md`).
- On release, update **Last reviewed** in [IMPLEMENTATION_GAPS.md](./IMPLEMENTATION_GAPS.md) and archive any deferred items under a **Post-1.0** heading there.

---

## 6. Related code pointers (for implementers)

- Provenance / verification: `netbox_archive/verification.py`, `netbox_archive/management/commands/verify_archived_deletions.py`, `netbox_archive/api/views.py` (`ComplianceSummaryAPIView`).
- Retention / prune: `netbox_archive/retention.py`, `netbox_archive/management/commands/prune_archived_deletions.py`, `netbox_archive/jobs.py`.
- Reconciliation: `netbox_archive/reconciliation.py`, `netbox_archive/management/commands/reconcile_archived_deletions.py`, `ArchiveReconciliationRun`, `ReconciliationRunSummaryAPIView`, `ReconciliationSummaryView`.
- Synthetic delete events: `netbox_archive/signals.py`.
- Disposal / legal hold: `netbox_archive/disposal.py`, `netbox_archive/legal_hold.py`, management commands.
