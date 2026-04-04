# Project plan

## Mission

Deliver a NetBox plugin that **archives deletions** with faithful capture of object state and related evidence (including journal/history, tags, custom fields, and relevant plugin-owned data where the event pipeline exposes it). The plugin should be defensible in **SOX** and **ISO 20000 / ISO 27001**-minded environments: complete enough records, **auditability**, **tamper evidence**, **governed retention and disposal**, and **least-privilege access** to sensitive evidence.

This plugin is **one control** among many (backups, IAM, SIEM, change management). It does not replace those.

## Current implementation snapshot

Detailed phase status lives in [compliance-implementation-plan.md](./compliance-implementation-plan.md) (last updated **2026-03-29**). In summary:

- Phases 2, 3, and 7 are **complete** for core deliverables. Phases 1, 4, 5, and 8 have **documented partials** (no hash chain, non-changelog correlation and extra heuristics still open, optional strict provenance, ongoing tests)—see [compliance-implementation-plan.md](./compliance-implementation-plan.md) **Documentation vs code** table.
- **Operator docs** — [OPERATIONS.md](./OPERATIONS.md) (verify, export, disposal, failures, reconciliation summary) and [RECONCILIATION.md](./RECONCILIATION.md) (changelog correlation, persisted last-run UI/API). **Changelog reconciliation** is shipped (CLI + JSON + persisted summary); non-changelog sources and richer heuristics remain backlog.
- Phase 6 is **complete** for UI + CLI: permissions, SoD, legal hold/disposal/export on archived deletion **detail** and compliance dashboard, list filters ([OPERATIONS.md](./OPERATIONS.md) §§6–8).
- **What to build next:** [IMPLEMENTATION_GAPS.md](./IMPLEMENTATION_GAPS.md#next-implementation-targets-ranked).

## Repository responsibilities

### netbox-archive (this repo)

- Ship the installable plugin and **all unit/integration tests** that run without a full NetBox UI harness.
- Enforce static analysis, formatting, typing, and security scanning via **pre-commit** and **pre-push** hooks (see below).
- Document supported NetBox versions and upgrade path in [ROADMAP.md](./ROADMAP.md).

### netbox-archive-harness (sibling repo)

- **Manifest-driven scenarios** for API/UI delete paths, payload shape observation, and coverage tracking across object families.
- **Not** the home for fast CI unit tests; findings here should result in **tests and fixes in netbox-archive**.
- Performance work (concurrency, batching, selective runs) is expected here as scenario count grows (see [ROADMAP.md](./ROADMAP.md)).
- Contributor/agent entrypoint: harness `AGENTS.md` (in a side-by-side clone: `../netbox-archive-harness/AGENTS.md`). Multi-root setup: [MULTI_ROOT_WORKSPACE.md](./MULTI_ROOT_WORKSPACE.md).

## Quality and security gates

| Layer | Tooling | When |
|-------|---------|------|
| Commit | `pre-commit-hooks`, `detect-secrets`, `djlint`, `semgrep` (local), `ruff` on staged Python | Every commit |
| Push | Full-project `ruff check` / `ruff format --check`, `mypy`, `bandit` | Every push |
| Manual / periodic | `pip-audit` (pre-commit `manual` stage), full `pre_commit run --all-files` | Local or CI |

Install both hook types:

```text
python -m pre_commit install --hook-types pre-commit pre-push
```

## Decision log (lightweight)

For significant behavior or compliance-impacting changes, prefer a short note in a PR description or a bullet in [ROADMAP.md](./ROADMAP.md) under “Decisions” rather than silent code-only changes.

## Success criteria (ongoing)

1. **Correctness:** Archived payloads match NetBox delete-event semantics for supported types on the pinned release.
2. **Integrity:** Verification commands detect tampering and per-row hash issues (optional hash chaining is not implemented today).
3. **Governance:** Legal hold, retention class, and disposal approvals behave as documented; SoD preserved where enforced.
4. **Operability:** Reports and exports are suitable for audit sampling and reconciliation; operator guidance is in [OPERATIONS.md](./OPERATIONS.md) and [RECONCILIATION.md](./RECONCILIATION.md).
5. **Maintainability:** Tests and types catch regressions; harness expands coverage without duplicating unit-test responsibilities.
