# ChangeProof — Product and Architecture Design

## Product vision

ChangeProof is a vendor-neutral, local-first verification planner for software changes. It turns a Git diff into a conservative, explainable verification plan, optionally executes the selected checks under explicit limits, and writes a portable evidence bundle that proves what was selected, what was skipped, what ran, and why.

ChangeProof is not a test framework, a build system, a hosted CI optimizer, an AI code reviewer, or a single repository-health score. It complements project-specific tools by making the decision between “run this check” and “this check is not relevant” visible and reviewable.

## Problem statement

Teams often run either the entire CI suite for every change or an undocumented subset chosen by tribal knowledge. The first is expensive and slow; the second is unsafe and hard to audit. Existing solutions are commonly tied to a build graph, a language-specific coverage database, or a hosted observability vendor. Ordinary polyglot repositories need a small, deterministic layer that understands changed surfaces and explicit project policy while failing conservatively when impact cannot be proven.

## Target users and use cases

- Maintainers of Python, Node/TypeScript, and mixed-language repositories.
- Open-source contributors who need to know the smallest safe local verification set.
- CI owners who want transparent path-aware checks without migrating to a monorepo build system.
- Reviewers who need a machine-readable record of the verification decision.
- Security-conscious teams that cannot upload source code or logs to a hosted service.

Core use cases:

1. `changeproof plan . --base origin/main` explains the affected surfaces and recommended checks without executing commands.
2. `changeproof verify . --base origin/main --execute` runs selected checks with no shell interpolation, timeouts, redacted environment metadata, and captured outputs.
3. A GitHub Action publishes Markdown and SARIF summaries as PR artifacts and fails only when a required check fails.
4. A team commits a policy file that maps repository surfaces to commands and defines conservative fallback behavior.
5. A reviewer compares two evidence bundles to see whether a change caused a verification regression.

## MVP scope

The first release must fully implement:

- Local Git diff discovery between a configurable base and head.
- File classification for source, tests, docs, dependencies, CI, packaging, configuration, generated files, and unknown/high-risk paths.
- Validated YAML policy with named checks, trigger surfaces, command argument arrays, timeouts, criticality, and always-run behavior.
- A deterministic planner with explicit reasons and confidence levels (`high`, `medium`, `low`, `fallback`).
- Dry-run plan output in terminal, JSON, and Markdown.
- Safe command execution with `shell=False`, bounded timeout, output size limits, clean working directory, and redacted environment metadata.
- Evidence bundles containing a canonical manifest, per-step logs, hashes, and a Markdown report.
- SARIF 2.1.0 output for findings and failed checks.
- Exit codes suitable for CI: 0 success, 1 required verification failure, 2 invalid usage or policy.
- GitHub Action example and a self-hosted CI workflow.
- Unit, integration, failure-path, security, and CLI tests.

Explicit non-goals for MVP:

- No remote service, database, authentication, telemetry, or API key.
- No attempt to prove semantic test impact or race freedom.
- No execution of arbitrary shell strings.
- No automatic modification of a repository.
- No claim that a selected subset is complete when the policy cannot establish that safely.

## Advanced roadmap

- Coverage adapters for pytest, Vitest/Jest, Go, and JVM test reports.
- Build graph adapters for Nx, Bazel, Cargo, and language package managers.
- Policy packs published as versioned packages.
- GitHub App annotations and PR comments through an opt-in adapter.
- Containerized execution profiles for untrusted repositories.
- Historical trend comparison and verification-cost analytics.
- Pluggable artifact stores and attestations for organizations that need retention.
- A WASM or Rust core for high-volume diff/planning workloads.

## Architecture

The system uses a layered, library-first architecture:

```text
CLI (Typer)
  |
Application services
  |-- DiffService        -> Git adapter
  |-- ClassificationService
  |-- PolicyLoader        -> YAML/JSON adapter
  |-- PlanningService     -> deterministic rules engine
  |-- ExecutionService    -> bounded subprocess runner
  |-- EvidenceService     -> bundle writer + SHA-256 integrity
  |-- ReportService       -> terminal / JSON / Markdown / SARIF
  |
Domain models (Pydantic)
  |
Pure utilities (globs, hashing, redaction, time)
```

The domain layer does not import Git, Typer, Rich, or filesystem-specific presentation code. Adapters are replaceable and the application services accept injected interfaces, which keeps planning tests deterministic and makes future remote or container adapters possible.

## Domain model

`ChangeSet` contains repository root, base/head revisions, changed paths, rename/delete status, and a stable diff fingerprint. `ChangeSurface` is an enum describing the affected area. `CheckSpec` is a policy-defined verification command with trigger surfaces, path globs, timeout, output limits, criticality, and optional environment allow-list. `PlanItem` records selection, confidence, reasons, and matched paths. `ExecutionResult` records start/end timestamps, duration, exit status, timeout state, output digests, and redaction counts. `EvidenceManifest` connects the exact ChangeSet, policy digest, plan, and execution results.

Every selection must have at least one human-readable reason. Every skipped check must have a reason. The planner never silently drops a check.

## Planning algorithm

1. Resolve and validate the repository root.
2. Resolve base and head using Git, defaulting to the working tree against the configured base when possible.
3. Read changed paths and statuses using `git diff --name-status` without shell execution.
4. Classify each path using ordered rules: generated/vendor exclusions, CI, dependencies, packaging, tests, docs, source, configuration, then unknown.
5. For each policy check, match trigger surfaces and optional path globs.
6. Apply high-risk rules. Dependency, lockfile, workflow, packaging, configuration, deleted, renamed, or unknown changes elevate confidence requirements and may activate the safe fallback profile.
7. Select checks with stable ordering by priority then check ID.
8. If the change is docs-only and the policy marks code checks as surface-triggered, select only documentation checks; if no documentation check exists, return an explicit no-op plan with a warning.
9. If a high-risk or unknown change cannot be mapped safely, select all checks marked `fallback: true` and explain the fallback.
10. Emit a plan fingerprint based on canonical JSON, independent of wall-clock time.

The planner is intentionally conservative. It optimizes transparent selection, not the smallest possible test set.

## Error flow

- Invalid repository path or missing Git: CLI exits 2 with remediation.
- Invalid policy: CLI exits 2 and reports a field-level validation error.
- Unrecognized diff state: planner emits a fallback plan rather than silently skipping checks.
- A command times out: execution records timeout, writes partial logs, and marks the check failed if critical.
- A non-critical check fails: the report records the failure while the overall exit policy remains configurable.
- Output exceeds the configured limit: the runner truncates captured logs, records the truncation, and preserves the process exit state.
- Evidence write failure: verification exits 2 because an unverifiable run must not be reported as proven.

## Security model

ChangeProof treats repository policy and source contents as untrusted input until the user explicitly requests execution. Planning is read-only. Execution requires `--execute`. Commands are represented as argument arrays and passed to `subprocess.Popen` with `shell=False`; no shell expansion, pipes, redirects, or command substitution are supported. The default environment is a minimal allow-list plus safe locale variables, and values for keys matching secret/token/password/private-key patterns are redacted in metadata. Working directories are resolved inside the target repository. A timeout, maximum output bytes, and maximum concurrent processes prevent runaway work. The MVP does not clone remote URLs or make network requests.

The tool must never persist raw environment values, command secrets, or the contents of files outside the evidence directory. Evidence logs are local artifacts and users remain responsible for access control.

## Performance and scalability

Planning is O(F + C × R), where F is the number of changed files, C is the number of checks, and R is the number of glob rules per check. It does not scan file contents by default. The planner should complete in milliseconds for ordinary diffs. Execution is dominated by the selected commands and is intentionally sequential in MVP for reproducible logs; a future executor can support bounded parallelism with explicit ordering metadata. Evidence writes stream logs to disk and hash incrementally, avoiding unbounded memory growth.

## Observability

The CLI emits structured run metadata into the evidence manifest and human-readable progress to stderr. It never phones home. Debug logging is opt-in. Each run has a plan fingerprint, policy fingerprint, check IDs, durations, exit states, and artifact hashes, enabling offline analysis.

## Configuration example

```yaml
version: 1
fallback_checks: [tests, lint, typecheck]
checks:
  - id: tests
    title: Unit and integration tests
    command: [python, -m, pytest, -q]
    triggers: [source, tests, dependency, configuration]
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
  - id: typecheck
    title: Static type check
    command: [mypy, src]
    triggers: [source, tests, dependency]
    timeout_seconds: 180
    critical: false
    fallback: true
  - id: docs
    title: Documentation links and formatting
    command: [python, scripts/check_docs.py]
    triggers: [docs]
    timeout_seconds: 60
    critical: false
```

## Verification contract

A ChangeProof evidence bundle is valid only if it contains a manifest, plan fingerprint, policy fingerprint, exact changed-path list, selected/skipped decisions with reasons, every executed command as an argument array, bounded execution metadata, and SHA-256 digests for captured artifacts. The report explicitly distinguishes observed facts, policy decisions, and heuristic confidence. It must never call a run “verified” when a required check failed or the evidence bundle could not be written.

## Definition of done for v0.1

A clean checkout can install the package, run `changeproof plan .`, run the project's own verification through `changeproof verify . --execute`, render JSON/Markdown/SARIF, pass unit/integration/security tests, build a wheel, build a Docker image, and execute the GitHub Actions workflow without secrets or network-dependent test behavior.
