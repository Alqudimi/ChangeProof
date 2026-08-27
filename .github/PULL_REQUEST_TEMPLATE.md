## Problem

Describe the user or maintainer problem this change solves.

## Design

Explain the chosen behavior and any alternatives considered. Mention policy-schema, compatibility, or security implications.

## Verification

- [ ] `ruff check .`
- [ ] `mypy src`
- [ ] `pytest -q --cov=changeproof --cov-report=term-missing`
- [ ] `python scripts/check_docs.py`
- [ ] `python -m build`

## Evidence and risk

Describe the tests added or updated, failure paths covered, and any remaining limitation. Do not include secrets or unredacted repository data.
