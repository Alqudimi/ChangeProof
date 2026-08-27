from __future__ import annotations

import json
import subprocess
from pathlib import Path

from typer.testing import CliRunner

from changeproof.cli import app

runner = CliRunner()


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True)


def make_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "ChangeProof Test")
    (root / "src.py").write_text("print('one')\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-qm", "chore: seed repository")
    return root


def test_plan_json_is_machine_readable(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    (root / "src.py").write_text("print('two')\n", encoding="utf-8")
    result = runner.invoke(app, ["plan", str(root), "--base", "HEAD", "--format", "json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data["change_set"]["changed_paths"][0]["path"] == "src.py"
    assert data["plan_fingerprint"]


def test_verify_execute_creates_bundle(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    (root / "src.py").write_text("print('two')\n", encoding="utf-8")
    policy = root / "policy.yml"
    policy.write_text(
        """version: 1\nfallback_checks: [check]\nchecks:\n  - id: check\n    title: Smoke check\n    command: [python, -c, \"print('ok')\"]\n    triggers: [source]\n    fallback: true\n""",
        encoding="utf-8",
    )
    bundle = tmp_path / "bundle"
    result = runner.invoke(app, ["verify", str(root), "--base", "HEAD", "--policy", str(policy), "--execute", "--output-dir", str(bundle)])
    assert result.exit_code == 0, result.output
    assert (bundle / "manifest.json").exists()
    assert (bundle / "report.sarif.json").exists()
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["verified"] is True
