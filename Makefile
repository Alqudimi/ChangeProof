.PHONY: install lint typecheck audit test docs build check

install:
	python -m pip install -e ".[dev]"

lint:
	ruff check .

typecheck:
	mypy src

audit:
	pip-audit -r requirements-audit.txt

test:
	pytest -q --cov=changeproof --cov-report=term-missing --cov-fail-under=80

docs:
	python scripts/check_docs.py

build:
	python -m build

check: lint typecheck audit test docs build
