"""Deterministic, explainable verification planning."""

from __future__ import annotations

from .core import fingerprint, matches_globs
from .models import ChangeSet, Confidence, Plan, PlanItem, Policy


def build_plan(change_set: ChangeSet, policy: Policy) -> Plan:
    high_risk = any(item.high_risk for item in change_set.changed_paths)
    has_changes = bool(change_set.changed_paths)
    items: list[PlanItem] = []
    fallback_ids = set(policy.fallback_checks)

    for check in sorted(policy.checks, key=lambda item: item.id):
        matched_paths = [
            changed.path
            for changed in change_set.changed_paths
            if set(changed.surfaces).intersection(check.triggers) and matches_globs(changed.path, check.globs)
        ]
        reasons: list[str] = []
        selected = False
        confidence = Confidence.LOW

        if not has_changes:
            reasons.append("No changed paths were reported for the requested revision range.")
        elif check.always_run:
            selected = True
            confidence = Confidence.HIGH
            reasons.append("Policy marks this check as always-run.")
        elif matched_paths and not high_risk:
            selected = True
            confidence = Confidence.HIGH
            reasons.append(f"Matched change surfaces and paths: {', '.join(matched_paths)}.")
        elif matched_paths and high_risk:
            selected = True
            confidence = Confidence.MEDIUM
            reasons.append(f"Matched change surfaces and paths: {', '.join(matched_paths)}.")
            reasons.append("A high-risk path is present, so the plan records reduced confidence.")
        elif high_risk and check.id in fallback_ids:
            selected = True
            confidence = Confidence.FALLBACK
            reasons.append("A high-risk or unknown change could affect this check.")
            reasons.append("The policy explicitly selects it as a conservative fallback check.")
        else:
            reasons.append("No configured trigger surface or path glob matched the change set.")
            if high_risk:
                reasons.append("A high-risk change exists, but this check is not in the configured fallback set.")

        items.append(
            PlanItem(
                check_id=check.id,
                title=check.title,
                selected=selected,
                confidence=confidence,
                reasons=reasons,
                matched_paths=matched_paths,
            )
        )

    policy_fingerprint = fingerprint(policy.model_dump(mode="json"))
    fallback = any(item.confidence == Confidence.FALLBACK for item in items)
    payload = {
        "change_set": change_set.model_dump(mode="json"),
        "policy_fingerprint": policy_fingerprint,
        "items": [item.model_dump(mode="json") for item in items],
        "fallback": fallback,
    }
    return Plan(
        change_set=change_set,
        policy_fingerprint=policy_fingerprint,
        plan_fingerprint=fingerprint(payload),
        items=items,
        fallback=fallback,
    )
