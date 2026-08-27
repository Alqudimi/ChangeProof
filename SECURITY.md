# Security Policy

## Scope

ChangeProof is a local-first planning and evidence CLI. In v0.1 it does not make network requests, clone remote repositories, upload artifacts, or provide a sandbox for arbitrary code.

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |
| Older versions | Best effort only |

## Reporting a vulnerability

Please do not open a public issue for a suspected security vulnerability. Use GitHub's private vulnerability reporting for this repository when available. If that channel is unavailable, contact the maintainer through the email listed on the maintainer's GitHub profile and include the repository name, affected version, reproduction steps, impact, and a minimal sanitized proof of concept.

Do not include credentials, private source, personal data, or unredacted logs in a report. We will acknowledge a valid report, investigate it, and coordinate disclosure and a fix where appropriate.

## Threat boundaries

The execution boundary is opt-in via `--execute`. Policies are treated as executable instructions only after the user explicitly chooses execution, and users must review policy files before running them. Commands are passed as argument arrays with `shell=False`; shell pipelines and substitutions are not supported. The runner uses a minimal environment, a process-group timeout, and output limits, but these controls do not replace a container or operating-system sandbox.

Evidence bundles can contain command output and repository-derived data. Treat them as sensitive artifacts and review them before publishing.
