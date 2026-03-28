PYTHON ?= .venv/Scripts/python.exe
PRE_COMMIT ?= $(PYTHON) -m pre_commit

.PHONY: dev-install hooks-install hooks-run format lint types bandit semgrep secrets templates security audit

dev-install:
	$(PYTHON) -m pip install -r requirements-dev.txt

hooks-install:
	$(PRE_COMMIT) install --hook-types pre-commit pre-push

hooks-run:
	$(PRE_COMMIT) run --all-files

format:
	$(PYTHON) -m ruff format .

lint:
	$(PYTHON) -m ruff check .

types:
	$(PYTHON) dev/scripts/run_mypy.py --config-file pyproject.toml


bandit:
	$(PYTHON) -m bandit -c pyproject.toml -r netbox_archive -x netbox_archive/tests,netbox_archive/migrations,dev,.venv

semgrep:
	$(PYTHON) dev/scripts/run_semgrep.py

secrets:
	$(PRE_COMMIT) run detect-secrets --all-files

templates:
	$(PRE_COMMIT) run djlint --all-files

security: bandit semgrep secrets

audit:
	$(PYTHON) -m pip_audit
