from __future__ import annotations

import sys
from pathlib import Path

from changeproof.core import fingerprint
from changeproof.executor import execute_plan
from changeproof.models import ChangedPath, ChangeSet, ChangeStatus, Policy, Surface
from changeproof.planner import build_plan
from changeproof.reporters import write_bundle


def make_plan(command: list[str], *, max_output_bytes: int = 1_024, timeout_seconds: int = 5):
    change_payload = {
        "repository": str(Path.cwd()),
        "base": "base",
        "head": "WORKTREE",
        "changed_paths": [
            ChangedPath(path="src/app.py", status=ChangeStatus.MODIFIED, surfaces=[Surface.SOURCE]).model_dump(mode="json")
        ],
    }
    changes = ChangeSet(**change_payload, diff_fingerprint=fingerprint(change_payload))
    policy = Policy.model_validate({"checks": [{"id": "check", "title": "Check", "command": command, "triggers": ["source"], "max_output_bytes": max_output_bytes, "timeout_seconds": timeout_seconds}]})
    return build_plan(changes, policy), policy


def test_successful_execution_writes_hashes(tmp_path: Path) -> None:
    plan, policy = make_plan([sys.executable, "-c", "print('ok')"])
    manifest = execute_plan(plan, policy, tmp_path / "bundle")
    assert manifest.verified
    assert manifest.executions[0].passed
    final = write_bundle(manifest, tmp_path / "bundle")
    assert (tmp_path / "bundle/manifest.json").exists()
    assert final.artifact_sha256["checks/check.stdout.log"]


def test_nonzero_execution_is_not_verified(tmp_path: Path) -> None:
    plan, policy = make_plan([sys.executable, "-c", "import sys; print('bad'); sys.exit(3)"])
    manifest = execute_plan(plan, policy, tmp_path / "bundle")
    assert not manifest.verified
    assert manifest.executions[0].return_code == 3


def test_timeout_is_recorded(tmp_path: Path) -> None:
    plan, policy = make_plan([sys.executable, "-c", "import time; time.sleep(2)"], timeout_seconds=1)
    manifest = execute_plan(plan, policy, tmp_path / "bundle")
    assert not manifest.verified
    assert manifest.executions[0].timed_out


def test_output_is_bounded(tmp_path: Path) -> None:
    plan, policy = make_plan([sys.executable, "-c", "print('x' * 5000)"], max_output_bytes=1_024)
    manifest = execute_plan(plan, policy, tmp_path / "bundle")
    assert manifest.executions[0].output_truncated
    assert (tmp_path / "bundle/checks/check.stdout.log").stat().st_size <= 1_024
