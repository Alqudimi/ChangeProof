# Changelog

All notable changes to ChangeProof are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and releases follow semantic versioning while the project is below 1.0.

## [0.1.2] - 2026-08-27

### Changed

- Synchronized the package version metadata with the latest release line.

## [0.1.1] - 2026-08-27

### Changed

- Updated GitHub Actions references to the current Node.js-compatible major versions.

## [0.1.0] - 2026-08-27

### Added

- Deterministic Git diff reading and change-surface classification.
- Validated YAML policies with trigger surfaces, path globs, timeouts, criticality, and fallback checks.
- Explainable plan output in terminal, JSON, Markdown, and SARIF.
- Explicit opt-in, shell-free bounded execution with output limits and redacted environment metadata.
- Portable evidence bundles with command vectors, timestamps, exit states, logs, and SHA-256 artifact hashes.
- Unit, integration, failure-path, and CLI tests.
- GitHub Actions workflow, Docker image, contributor guide, code of conduct, and security policy.

### Boundaries

- Coverage adapters, build-graph adapters, remote artifact stores, container isolation, GitHub annotations, and historical trends are roadmap items, not implemented features in 0.1.0.
