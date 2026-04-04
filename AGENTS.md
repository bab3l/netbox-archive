# Agent and contributor guide

This file orients automated agents and humans working on **netbox-archive**: a NetBox plugin that archives deleted objects with strong record-keeping, auditability, tamper evidence, and governance controls suitable for environments that care about SOX-style evidence and ISO 20000 / 27000 operational discipline.

## Repository map

| Area | Purpose |
|------|---------|
| `netbox_archive/` | Plugin package: models, signals, API, UI, management commands, retention, disposal, `plugin_config.py` |
| `netbox_archive/tests/` | Django tests (`APITestCase`); requires NetBox app context—run via `manage.py test netbox_archive.tests` in a NetBox environment (e.g. [dev/README.md](../dev/README.md) Docker stack) |
| `docs/` | Product, compliance; **state + next targets:** `IMPLEMENTATION_GAPS.md`; **operators:** `OPERATIONS.md`, `RECONCILIATION.md` |
| `dev/` | Scripts for mypy, semgrep, local tooling |
| `typings/` | Typing stubs for NetBox/Django integration |

**Sibling repository:** `netbox-archive-harness` holds manifest-driven delete scenarios, payload observation, and broad entity coverage. Do not put that deep harness here; keep focused tests in `netbox_archive/tests/`.

**Multi-root workspace:** Open `netbox-archive.code-workspace` (sibling `../netbox-archive-harness`) or read [docs/MULTI_ROOT_WORKSPACE.md](docs/MULTI_ROOT_WORKSPACE.md). The harness has its own [AGENTS.md](../netbox-archive-harness/AGENTS.md) when cloned side by side.

## NetBox version baseline

- **First release target:** NetBox **4.1.11** (see `README.md` and `pyproject.toml` classifiers).
- Future work will add support across later NetBox major/minor lines where APIs and plugin hooks change. See `docs/ROADMAP.md`.

## Non-negotiables for changes

1. **Compliance posture:** Favor explicit provenance, immutable archive semantics, permission checks, and auditable side effects over convenience. Do not weaken verification, hashing, or disposal separation of duties without an explicit product decision documented in `docs/`.
2. **Scope:** Touch only what the task requires; match existing style and abstractions.
3. **Tests:** Add or update tests in `netbox_archive/tests/` for behavior and regression. Harness-only findings should drive plugin fixes here with tests.
4. **Security:** No secrets in code; use `detect-secrets` baseline; run bandit on the package.

## Commands (from repo root)

With `.venv` and `requirements-dev.txt` installed:

```text
.venv\Scripts\python -m pre_commit install --hook-types pre-commit pre-push
.venv\Scripts\python -m pre_commit run --all-files
```

Or use `make` / `dev\scripts\dev.ps1` as described in `README.md` (`lint`, `types`, `format`, `security`, `audit`).

Plugin tests run **inside NetBox** (not standalone pytest in this repo’s default layout):

```text
cd dev
docker compose exec netbox /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py test netbox_archive.tests
```

If you add `pytest-django` and NetBox settings locally, `pytest netbox_archive/tests/` may work; the supported path above matches CI-style NetBox 4.1.x.

## Where to read next

- `docs/PROJECT_PLAN.md` — goals, boundaries, test split, hook strategy
- `docs/ROADMAP.md` — NetBox version ladder and harness performance track
- `docs/compliance-implementation-plan.md` — phased compliance features and status
- `docs/OPERATIONS.md` — operator guide: verify, export, disposal, capture failure log (UI/API), reconciliation summary (UI/API), prune, legal hold
- `docs/RECONCILIATION.md` — operator guide for `reconcile_archived_deletions`, `--objectchange`, persisted summary (`ArchiveReconciliationRun`, `--no-persist`)
- `docs/IMPLEMENTATION_GAPS.md` — current implementation snapshot and **ranked next targets**
- `docs/MULTI_ROOT_WORKSPACE.md` — opening plugin + harness in one VS Code / Cursor window

## Cursor rules

Project-specific agent rules live under `.cursor/rules/` (`*.mdc`). They refine this guide for day-to-day edits.
