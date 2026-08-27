# Verification record

This document records the checks performed for the v0.1.x line. It reports observed results, not guarantees about every operating system or repository.

## Local checks

| Check | Result | Evidence |
|---|---|---|
| Ruff | Pass | `ruff check .` returned `All checks passed!`. |
| Mypy | Pass | `mypy src` reported no issues in 8 source files. |
| Dependency audit | Pass | `pip-audit -r requirements-audit.txt` reported no known vulnerabilities. |
| Bandit | Pass | `bandit -r src -ll` reported no issues; 0 high-severity issues. |
| Tests | Pass | 14 tests passed. |
| Coverage | Pass | 82.98% total coverage; CI enforces a minimum of 80%. |
| Documentation smoke checks | Pass | `python scripts/check_docs.py` passed. |
| Distribution build | Pass | `python -m build` produced sdist and wheel for version 0.1.2. |
| Clean wheel install | Pass | A fresh virtual environment installed the wheel and executed `changeproof --help` and `changeproof init-policy`. |
| Live evidence run | Pass | The repository's own staged `Makefile` change selected lint/tests; both exited 0 and the generated manifest was verified with 7 hashed artifacts. |
| Docker build | Pass in GitHub Actions | The local sandbox did not provide a Docker executable; the `container` job built the image successfully in GitHub Actions. |

## GitHub verification

The public repository is [Alqudimi/ChangeProof](https://github.com/Alqudimi/ChangeProof). The default branch is `main`. The final observed CI run completed successfully for both `quality` and `container`: [run 33118488256](https://github.com/Alqudimi/ChangeProof/actions/runs/33118488256). The latest published release is [v0.1.2](https://github.com/Alqudimi/ChangeProof/releases/tag/v0.1.2). The `main` branch also contains a subsequent README-only consistency fix that passed CI.

## Known boundaries

The MVP does not claim semantic test-impact completeness, race-freedom proofs, coverage-driven selection, remote repository cloning, container isolation of arbitrary policy commands, or hosted historical analytics. When a high-risk or unknown change is not safely mapped, the planner uses configured fallback checks and labels the plan accordingly.

## Reproduction

From a clean checkout:

```bash
python -m pip install -e ".[dev]"
ruff check .
mypy src
pip-audit -r requirements-audit.txt
bandit -r src -ll
pytest -q --cov=changeproof --cov-fail-under=80
python scripts/check_docs.py
python -m build
```
