from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from changeproof.core import ChangeProofError, classify_path, fingerprint, read_changes, redact, repository_root
from changeproof.models import Surface


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


def make_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "ChangeProof Test")
    (root / "app.py").write_text("print('one')\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-qm", "chore: seed repository")
    return root


def test_classify_path_covers_multiple_surfaces() -> None:
    assert Surface.SOURCE in classify_path("src/app.py")
    assert Surface.TESTS in classify_path("tests/test_app.py")
    assert classify_path(".github/workflows/ci.yml") == [Surface.CI]
    assert Surface.DEPENDENCY in classify_path("uv.lock")
    assert classify_path("dist/app.js") == [Surface.GENERATED]


def test_redact_only_redacts_sensitive_assignments() -> None:
    clean, count = redact("TOKEN=secret\nPATH=/usr/bin\nAPI_KEY=abc\n")
    assert "secret" not in clean
    assert "abc" not in clean
    assert "PATH=/usr/bin" in clean
    assert count == 2


def test_read_changes_is_sorted_and_fingerprinted(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    (root / "app.py").write_text("print('two')\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests/test_app.py").write_text("def test_app(): assert True\n", encoding="utf-8")
    base = git(root, "rev-parse", "HEAD").strip()
    git(root, "add", ".")
    change_set = read_changes(root, base)
    assert [item.path for item in change_set.changed_paths] == ["app.py", "tests/test_app.py"]
    assert len(change_set.diff_fingerprint) == 64
    assert fingerprint(change_set.model_dump(mode="json")) != ""


def test_repository_root_rejects_non_repository(tmp_path: Path) -> None:
    with pytest.raises(ChangeProofError):
        repository_root(tmp_path)
