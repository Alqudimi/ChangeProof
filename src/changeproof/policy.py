"""Policy loading and the safe built-in policy."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from .core import ChangeProofError
from .models import Policy

DEFAULT_POLICY: dict[str, Any] = {
    "version": 1,
    "fallback_checks": ["tests", "lint"],
    "checks": [
        {
            "id": "tests",
            "title": "Python test suite",
            "command": ["python", "-m", "pytest", "-q"],
            "triggers": ["source", "tests", "dependency", "configuration", "packaging"],
            "timeout_seconds": 300,
            "critical": True,
            "fallback": True,
        },
        {
            "id": "lint",
            "title": "Ruff lint",
            "command": ["ruff", "check", "."],
            "triggers": ["source", "tests", "configuration"],
            "timeout_seconds": 120,
            "critical": True,
            "fallback": True,
        },
        {
            "id": "typecheck",
            "title": "Mypy type check",
            "command": ["mypy", "src"],
            "triggers": ["source", "tests", "dependency"],
            "timeout_seconds": 180,
            "critical": False,
            "fallback": False,
        },
        {
            "id": "docs",
            "title": "Documentation validation",
            "command": ["python", "scripts", "check_docs.py"],
            "triggers": ["docs"],
            "timeout_seconds": 60,
            "critical": False,
        },
    ],
}


def load_policy(path: Path | None) -> Policy:
    if path is None:
        return Policy.model_validate(DEFAULT_POLICY)
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ChangeProofError(f"Unable to read policy file {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ChangeProofError(f"Invalid YAML in policy file {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ChangeProofError("Policy root must be a YAML mapping")
    try:
        return Policy.model_validate(raw)
    except ValidationError as exc:
        raise ChangeProofError(f"Invalid ChangeProof policy: {exc}") from exc


def write_example_policy(path: Path) -> None:
    path.write_text(yaml.safe_dump(DEFAULT_POLICY, sort_keys=False), encoding="utf-8")
