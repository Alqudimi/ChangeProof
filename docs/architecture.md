# Architecture

## Boundary

ChangeProof is a local-first decision and evidence layer. It receives a Git repository, a revision range, and a versioned policy. It returns a deterministic verification plan and, only when explicitly requested, a bounded execution bundle. It does not replace a build system, test runner, security scanner, or hosted CI product.

## Layers

```text
Typer CLI
  -> application orchestration
      -> Git adapter
      -> path classifier
      -> policy loader
      -> deterministic planner
      -> bounded executor
      -> evidence writer
      -> reporters (terminal, JSON, Markdown, SARIF)
  -> Pydantic domain models
```

The planner and pure helpers are independent of Typer and presentation. This keeps the important decision path easy to unit test and makes future adapters possible without coupling the policy format to a hosted service.

## Data flow

1. The Git adapter resolves the repository root and reads `git diff --name-status -M` for a base/head pair or the working tree.
2. The classifier maps every changed path to one or more surfaces. Generated/vendor paths are isolated from source paths; unknown paths remain high-risk.
3. The policy loader validates check IDs, command arrays, trigger surfaces, globs, timeouts, and fallback references.
4. The planner evaluates every check, records matched paths, selects or skips it, assigns confidence, and hashes the canonical plan.
5. The executor runs only selected commands when `--execute` is present. It uses `shell=False`, a minimal environment, a process group, a timeout, and bounded output.
6. The bundle writer writes logs, `plan.json`, `report.md`, `report.sarif.json`, and a manifest with SHA-256 hashes.

## Safety and failure model

An invalid repository or policy exits with code 2. An execution timeout or non-zero process exit is recorded, never hidden, and makes the bundle unverified when the check is critical. Evidence write failures also exit with code 2 because an unrecorded run cannot honestly be called proven. For high-risk or unknown changes, the planner selects the configured fallback checks and labels the decision `fallback`.

## Extension points

Future adapters can implement coverage-driven test selection, Nx/Bazel/Cargo graphs, containerized executors, GitHub annotations, policy packs, and artifact stores. They should preserve the domain contract: every decision needs a reason, every executed command is an argument vector, and every bundle connects the result to an exact plan and policy fingerprint.

## Security model

Repository content and policy files are data, not instructions to the application. The execution boundary is explicit. Shell strings are rejected by design; use an executable plus arguments. The runner does not clone remotes, use network APIs, or persist the ambient environment. Secret-looking environment keys are redacted before metadata is written. ChangeProof is not a sandbox, so users must review policy commands and must not execute untrusted policies without isolation.

## Performance model

Planning is proportional to changed paths, checks, and glob rules. It does not scan source contents in the MVP. Execution is sequential to keep evidence ordering reproducible. Logs are streamed to disk after process completion with a configured byte cap; the manifest contains digests rather than unbounded log content.
