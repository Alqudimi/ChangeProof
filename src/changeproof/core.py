"""Pure helpers and deterministic repository analysis primitives."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from .models import ChangedPath, ChangeSet, ChangeStatus, Surface


class ChangeProofError(Exception):
    """Base error for expected user-facing failures."""


class GitError(ChangeProofError):
    """Raised when Git cannot provide a requested fact."""


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def fingerprint(value: Any) -> str:
    return sha256_bytes(canonical_json(value).encode("utf-8"))


def run_git(root: Path, args: list[str]) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), *args],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
            shell=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitError(f"Git command failed: {' '.join(args)} ({exc})") from exc
    return completed.stdout


def repository_root(path: Path) -> Path:
    candidate = path.expanduser().resolve()
    if not candidate.exists() or not candidate.is_dir():
        raise GitError(f"Repository path does not exist or is not a directory: {candidate}")
    output = run_git(candidate, ["rev-parse", "--show-toplevel"]).strip()
    root = Path(output).resolve()
    if not (root / ".git").exists():
        raise GitError(f"Not a Git repository: {root}")
    return root


def default_base(root: Path) -> str:
    try:
        return run_git(root, ["rev-parse", "--verify", "HEAD~1"]).strip()
    except GitError:
        return run_git(root, ["rev-parse", "--verify", "HEAD"]).strip()


def read_changes(root: Path, base: str, head: str = "") -> ChangeSet:
    revision_args = ["diff", "--name-status", "-M", base]
    if head:
        revision_args.insert(4, head)
    output = run_git(root, revision_args)
    changed: list[ChangedPath] = []
    for raw_line in output.splitlines():
        if not raw_line.strip():
            continue
        fields = raw_line.split("\t")
        code = fields[0][:1] or "?"
        status = ChangeStatus(code) if code in ChangeStatus._value2member_map_ else ChangeStatus.UNKNOWN
        path = fields[-1]
        surfaces = classify_path(path)
        changed.append(
            ChangedPath(
                path=path,
                status=status,
                surfaces=surfaces,
                high_risk=is_high_risk(status, surfaces),
            )
        )
    changed.sort(key=lambda item: item.path)
    head_value = head or "WORKTREE"
    payload = {
        "repository": str(root),
        "base": base,
        "head": head_value,
        "changed_paths": [item.model_dump(mode="json") for item in changed],
    }
    return ChangeSet(
        repository=str(root),
        base=base,
        head=head_value,
        changed_paths=changed,
        diff_fingerprint=fingerprint(payload),
    )


def classify_path(path: str) -> list[Surface]:
    normalized = path.replace("\\", "/")
    lower = normalized.lower()
    name = lower.rsplit("/", 1)[-1]
    surfaces: list[Surface] = []

    if any(part in lower.split("/") for part in ("dist", "build", "coverage", ".venv", "node_modules", "__pycache__")):
        surfaces.append(Surface.GENERATED)
    if lower.startswith(".github/workflows/") or name in {"jenkinsfile", ".gitlab-ci.yml"}:
        surfaces.append(Surface.CI)
    if lower.startswith(("docs/", "documentation/")) or name.startswith(("readme", "contributing", "code_of_conduct", "security", "changelog")) or lower.endswith((".md", ".rst", ".adoc")):
        surfaces.append(Surface.DOCS)
    if name in {"pyproject.toml", "poetry.lock", "uv.lock", "requirements.txt", "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "go.mod", "go.sum", "cargo.toml", "cargo.lock", "pom.xml", "gemfile", "gemfile.lock"} or name.endswith((".lock", ".requirements")):
        surfaces.append(Surface.DEPENDENCY)
    if name in {"dockerfile", "docker-compose.yml", "docker-compose.yaml", "makefile", "setup.py", "setup.cfg", "build.gradle", "justfile"}:
        surfaces.append(Surface.PACKAGING)
    if lower.startswith(("test/", "tests/", "spec/", "__tests__/")) or re.search(r"(^|/)(test_|tests?|spec_|.*_(test|spec))[^/]*\.(py|js|jsx|ts|tsx|go|rs|java)$", lower):
        surfaces.append(Surface.TESTS)
    if name in {"pytest.ini", "tox.ini", ".pre-commit-config.yaml", "ruff.toml", ".ruff.toml", "mypy.ini", "tsconfig.json", "vite.config.ts", "eslint.config.js", ".editorconfig"} or lower.startswith("config/") or name.endswith((".ini", ".cfg")):
        surfaces.append(Surface.CONFIGURATION)
    if lower.endswith((".py", ".pyi", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".cpp", ".c", ".h", ".php")):
        surfaces.append(Surface.SOURCE)
    if not surfaces:
        surfaces.append(Surface.UNKNOWN)
    # Generated output should not accidentally look like source-triggered work.
    if Surface.GENERATED in surfaces:
        return [Surface.GENERATED]
    return list(dict.fromkeys(surfaces))


def is_high_risk(status: ChangeStatus, surfaces: list[Surface]) -> bool:
    return status in {ChangeStatus.DELETED, ChangeStatus.RENAMED, ChangeStatus.UNKNOWN} or any(
        surface in surfaces
        for surface in (Surface.DEPENDENCY, Surface.CI, Surface.PACKAGING, Surface.CONFIGURATION, Surface.UNKNOWN)
    )


def matches_globs(path: str, globs: list[str]) -> bool:
    return not globs or any(fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(path, f"**/{pattern}") for pattern in globs)


def redact(value: str) -> tuple[str, int]:
    patterns = re.compile(r"(?i)(token|secret|password|passwd|api[_-]?key|private[_-]?key|authorization)")
    count = 0
    lines: list[str] = []
    for line in value.splitlines(keepends=True):
        if "=" in line and patterns.search(line.split("=", 1)[0]):
            key = line.split("=", 1)[0]
            newline = "\n" if line.endswith("\n") else ""
            lines.append(f"{key}=<REDACTED>{newline}")
            count += 1
        else:
            lines.append(line)
    return "".join(lines), count


def safe_environment() -> dict[str, str]:
    allow = {"PATH", "HOME", "LANG", "LC_ALL", "PYTHONPATH", "VIRTUAL_ENV", "CI"}
    env = {key: value for key, value in os.environ.items() if key in allow}
    return env
