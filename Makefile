PYTHON ?= .venv/Scripts/python.exe
PRE_COMMIT ?= $(PYTHON) -m pre_commit

.PHONY: dev-install hooks-install hooks-run format lint security audit

dev-install:
	$(PYTHON) -m pip install -r requirements-dev.txt

hooks-install:
	$(PRE_COMMIT) install

hooks-run:
	$(PRE_COMMIT) run --all-files

format:
	$(PYTHON) -m ruff format .

lint:
	$(PYTHON) -m ruff check .

security:
	$(PYTHON) -m bandit -c pyproject.toml -r netbox_archive -x netbox_archive/tests,netbox_archive/migrations,dev,.venv

audit:
	$(PYTHON) -m pip_audit
