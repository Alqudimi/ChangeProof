# Contributing to ChangeProof

Thank you for helping make ChangeProof safer and more useful. The project values small, evidence-backed changes over broad refactors.

## Development setup

Use Python 3.11 or newer and Git:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Before opening a pull request

Run the complete local gate:

```bash
ruff check .
mypy src
pytest -q --cov=changeproof --cov-report=term-missing
python scripts/check_docs.py
python -m build
```

A behavior change should include a focused test and update the relevant documentation. Changes to planning decisions must test both the selected decision and its human-readable reason. Changes to execution must include a failure-path or security regression test where relevant.

## Design expectations

Keep the domain independent of the CLI and presentation layers. Do not add shell-string execution, hidden network calls, ambient environment persistence, or claims stronger than the evidence supports. Preserve stable fingerprints for semantically identical plans and keep output formats deterministic where timestamps are not required.

## Pull requests

Use a conventional commit prefix such as `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `build:`, or `ci:`. Explain the problem, the chosen behavior, the tests run, and any security or compatibility implications. Keep pull requests focused and include a migration note when a policy schema changes.

## Issues

For bugs, include the ChangeProof version, Python version, operating system, policy excerpt without secrets, revision range, and a sanitized report. Never attach unredacted logs, credentials, private source, or proprietary repository data.
