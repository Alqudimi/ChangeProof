<p align="center">
  <img src="docs/logo.svg" alt="ChangeProof logo" width="120">
</p>

<h1 align="center">ChangeProof</h1>

<p align="center"><strong>Evidence-driven verification for every change.</strong></p>

[![CI](https://github.com/Alqudimi/ChangeProof/actions/workflows/ci.yml/badge.svg)](https://github.com/Alqudimi/ChangeProof/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-0f766e.svg)](LICENSE)
[![Security](https://img.shields.io/badge/security-local--first-0f766e.svg)](SECURITY.md)

**ChangeProof turns a Git diff into a conservative verification plan—and produces evidence of what actually ran.**

ChangeProof is a vendor-neutral, local-first CLI for ordinary repositories and CI pipelines. It classifies changed surfaces, applies a committed policy, selects checks with human-readable reasons, and can execute those checks with shell-free subprocesses, bounded timeouts, redacted environment metadata, and portable SHA-256 evidence bundles.

> **Evidence, not assumptions.** A skipped check is never presented as proof that it is semantically unnecessary. When impact cannot be established safely, ChangeProof chooses the configured fallback checks and records the reduced confidence.

## Why ChangeProof exists

Teams commonly choose between two bad defaults: run every check for every change, or run an undocumented subset based on tribal knowledge. The first wastes time and CI capacity; the second is difficult to review and easy to get wrong. Build systems such as Bazel and Nx solve graph-aware execution inside their ecosystems, while coverage-driven tools such as pytest-testmon solve narrower language-specific problems. ChangeProof occupies a smaller, complementary boundary: a transparent change-to-verification decision layer for repositories that do not want to migrate their build system.

ChangeProof is **not** a test framework, a build system, a hosted CI optimizer, a generic repository score, or an AI code reviewer. It does not claim to prove test impact, race freedom, or complete semantic coverage.

## What it does

- **Plans before it runs:** inspect a diff and see selected and skipped checks with reasons.
- **Classifies change surfaces:** source, tests, docs, dependencies, CI, packaging, configuration, generated, and unknown.
- **Uses explicit policy:** checks are argument arrays with trigger surfaces, globs, timeouts, criticality, and conservative fallback behavior.
- **Fails safely:** dependency, CI, packaging, configuration, delete/rename, and unknown changes can activate fallback checks.
- **Captures proof:** exact revisions, changed paths, policy and plan fingerprints, command vectors, exit codes, durations, output hashes, and redaction counts.
- **Integrates with CI:** JSON, Markdown, and SARIF reports plus stable exit codes.
- **Stays local-first:** no telemetry, hosted account, database, or API key is required.

## Quick start

ChangeProof requires Python 3.11 or newer and Git.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

# Inspect the previous commit against the working tree.
changeproof plan . --base HEAD~1

# Generate a starter policy.
changeproof init-policy changeproof.yml

# Execute selected checks and write a portable evidence bundle.
changeproof verify . --base HEAD~1 --policy changeproof.yml --execute --output-dir .changeproof
```

A dry run never executes commands. To run commands, pass `--execute` explicitly.

## Example plan

```text
ChangeProof plan: 2 selected / 4 checks
Changed paths: 1 | fingerprint: 6f...
  M src/changeproof/planner.py [source]
RUN  lint             (high) — Matched change surfaces and paths: src/changeproof/planner.py.
RUN  tests            (high) — Matched change surfaces and paths: src/changeproof/planner.py.
SKIP docs             (low) — No configured trigger surface or path glob matched the change set.
SKIP typecheck        (low) — No configured trigger surface or path glob matched the change set.
```

## Policy

Commit a `changeproof.yml` file when a repository needs project-specific checks. Commands are YAML lists, not shell strings. Pipes, redirects, command substitution, and shell interpolation are intentionally unsupported.

```yaml
version: 1
fallback_checks: [tests, lint]
checks:
  - id: tests
    title: Unit and integration tests
    command: [python, -m, pytest, -q]
    triggers: [source, tests, dependency, configuration, packaging]
    timeout_seconds: 300
    critical: true
    fallback: true
  - id: lint
    title: Ruff lint
    command: [ruff, check, .]
    triggers: [source, tests, configuration]
    timeout_seconds: 120
    critical: true
    fallback: true
  - id: docs
    title: Documentation validation
    command: [python, scripts/check_docs.py]
    triggers: [docs]
    timeout_seconds: 60
    critical: false
```

The complete example is available at [`examples/changeproof.yml`](examples/changeproof.yml). `critical: true` controls whether a failed check makes the evidence bundle unverified. `always_run: true` is available for checks such as smoke tests or policy validation.

## Evidence bundle

A successful execution writes a directory such as:

```text
.changeproof/
├── manifest.json          # canonical run record and artifact hashes
├── plan.json              # deterministic plan
├── report.md              # review-friendly report
├── report.sarif.json      # GitHub code-scanning-compatible result format
└── checks/
    ├── lint.stdout.log
    ├── lint.stderr.log
    ├── tests.stdout.log
    └── tests.stderr.log
```

`manifest.json` links the exact change set to the policy fingerprint, plan fingerprint, command argument vectors, bounded execution metadata, and SHA-256 hashes of all other artifacts. The bundle is portable and inspectable without a server.

## CI integration

The repository includes a GitHub Actions example in [`.github/workflows/ci.yml`](.github/workflows/ci.yml). A consumer repository can use the same pattern:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- run: python -m pip install changeproof
- run: changeproof verify . --base "${{ github.event.pull_request.base.sha || 'HEAD~1' }}" --execute --output-dir .changeproof
- uses: actions/upload-artifact@v4
  if: always()
  with:
    name: changeproof-evidence
    path: .changeproof
```

The sample workflow is intentionally read-only and uses no secrets. For a pull request, provide a full-depth checkout so the base revision is available.

## Output and exit codes

| Command | Meaning |
|---|---|
| `changeproof plan` | Deterministic planning only; never executes checks. |
| `changeproof verify` | Planning only unless `--execute` is present. |
| `changeproof init-policy` | Writes a starter policy without modifying source files. |
| Exit `0` | No critical failure; a plan may be empty or contain only passing critical checks. |
| Exit `1` | At least one executed critical check failed or timed out. |
| Exit `2` | Invalid repository, policy, arguments, or an execution/evidence error. |

## Architecture

ChangeProof uses a library-first layered design:

```text
CLI (Typer)
  └── Application services
      ├── Git adapter and diff reader
      ├── Path classifier
      ├── YAML policy loader
      ├── Deterministic planning engine
      ├── Bounded shell-free executor
      ├── Evidence bundle writer
      └── Terminal / JSON / Markdown / SARIF reporters
```

The domain models are Pydantic types with strict extra-field rejection. The planner is deterministic and pure with respect to its inputs. Adapters are kept outside the decision rules so coverage databases, build graphs, container runners, and remote artifact stores can be added later without rewriting the domain.

See [`docs/architecture.md`](docs/architecture.md) for the data flow, error flow, security model, and extension points.

## Security posture

Planning is read-only. Execution is opt-in and passes an argument vector to `subprocess.Popen(..., shell=False)`. The runner uses a minimal environment allow-list, refuses NUL bytes, runs inside the repository root, creates a new process group, applies a timeout, caps captured output, and redacts sensitive environment assignments. ChangeProof does not fetch remote repositories or send telemetry in v0.1.

This tool is not a sandbox. Do not execute untrusted policy commands without reviewing them, and do not publish evidence bundles that contain sensitive repository data. See [`SECURITY.md`](SECURITY.md) for reporting guidance and threat boundaries.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check .
mypy src
pytest -q --cov=changeproof --cov-report=term-missing
python -m build
```

The test suite covers path classification, path validation, policy validation, deterministic planning, fallback behavior, successful execution, non-zero exits, timeouts, output truncation, report generation, and CLI flows.

## Roadmap

The first release intentionally favors correctness and honest boundaries. Planned extensions include coverage adapters for pytest/Vitest/Go/JVM, optional Bazel/Nx/Cargo graph adapters, containerized execution profiles, GitHub annotations, policy packs, historical trend comparison, and pluggable artifact stores. These are not represented as implemented features today.

## Contributing

Read [`CONTRIBUTING.md`](CONTRIBUTING.md), run the full local verification command, and include tests and documentation for behavior changes. The project uses conventional commit prefixes and prefers small, reviewable pull requests.

## License

ChangeProof is released under the [MIT License](LICENSE).
