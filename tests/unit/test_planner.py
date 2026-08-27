from __future__ import annotations

from changeproof.core import fingerprint
from changeproof.models import ChangedPath, ChangeSet, ChangeStatus, Policy, Surface
from changeproof.planner import build_plan


def change_set(*items: ChangedPath) -> ChangeSet:
    payload = {"repository": "/tmp/repo", "base": "base", "head": "WORKTREE", "changed_paths": [item.model_dump(mode="json") for item in items]}
    return ChangeSet(**payload, diff_fingerprint=fingerprint(payload))


def policy() -> Policy:
    return Policy.model_validate(
        {
            "fallback_checks": ["tests"],
            "checks": [
                {"id": "tests", "title": "Tests", "command": ["pytest"], "triggers": ["source", "dependency"], "fallback": True},
                {"id": "docs", "title": "Docs", "command": ["check-docs"], "triggers": ["docs"], "critical": False},
            ],
        }
    )


def test_source_change_selects_matching_check() -> None:
    plan = build_plan(change_set(ChangedPath(path="src/app.py", status=ChangeStatus.MODIFIED, surfaces=[Surface.SOURCE])), policy())
    decisions = {item.check_id: item for item in plan.items}
    assert decisions["tests"].selected
    assert decisions["tests"].confidence.value == "high"
    assert not decisions["docs"].selected


def test_docs_change_does_not_run_unrelated_checks() -> None:
    plan = build_plan(change_set(ChangedPath(path="README.md", status=ChangeStatus.MODIFIED, surfaces=[Surface.DOCS])), policy())
    decisions = {item.check_id: item for item in plan.items}
    assert decisions["docs"].selected
    assert not decisions["tests"].selected
    assert decisions["tests"].reasons


def test_unknown_change_uses_conservative_fallback() -> None:
    plan = build_plan(change_set(ChangedPath(path="mystery.bin", status=ChangeStatus.UNKNOWN, surfaces=[Surface.UNKNOWN], high_risk=True)), policy())
    decisions = {item.check_id: item for item in plan.items}
    assert decisions["tests"].selected
    assert decisions["tests"].confidence.value == "fallback"
    assert plan.fallback is True


def test_policy_rejects_unknown_fallback_id() -> None:
    try:
        Policy.model_validate({"fallback_checks": ["missing"], "checks": [{"id": "tests", "title": "Tests", "command": ["pytest"], "triggers": ["source"]}]})
    except ValueError as exc:
        assert "unknown checks" in str(exc)
    else:
        raise AssertionError("invalid fallback id was accepted")
