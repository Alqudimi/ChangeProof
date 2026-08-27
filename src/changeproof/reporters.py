"""Human and machine-readable reports plus bundle finalization."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .executor import write_manifest
from .models import EvidenceManifest, Plan


def render_plan_markdown(plan: Plan) -> str:
    selected = sum(1 for item in plan.items if item.selected)
    lines = [
        "# ChangeProof verification plan",
        "",
        f"- Repository: `{plan.change_set.repository}`",
        f"- Base: `{plan.change_set.base}`",
        f"- Head: `{plan.change_set.head}`",
        f"- Changed paths: **{len(plan.change_set.changed_paths)}**",
        f"- Selected checks: **{selected}**",
        f"- Plan fingerprint: `{plan.plan_fingerprint}`",
        "",
        "## Changed surfaces",
        "",
        "| Status | Path | Surfaces | Risk |",
        "|---|---|---|---|",
    ]
    for changed in plan.change_set.changed_paths:
        lines.append(f"| `{changed.status}` | `{changed.path}` | {', '.join(surface.value for surface in changed.surfaces)} | {'high' if changed.high_risk else 'normal'} |")
    if not plan.change_set.changed_paths:
        lines.append("| — | *(none)* | — | — |")
    lines += ["", "## Decisions", "", "| Check | Decision | Confidence | Reasons |", "|---|---|---|---|"]
    for item in plan.items:
        reasons = "<br>".join(reason.replace("|", "\\|") for reason in item.reasons)
        lines.append(f"| `{item.check_id}` | {'run' if item.selected else 'skip'} | `{item.confidence.value}` | {reasons} |")
    lines += ["", "> The plan is conservative. A skipped check means no configured trigger matched; it is not proof that the check is semantically unnecessary.", ""]
    return "\n".join(lines)


def render_execution_markdown(manifest: EvidenceManifest) -> str:
    lines = [render_plan_markdown(manifest.plan), "## Execution", "", f"- Bundle verified: **{'yes' if manifest.verified else 'no'}**", "", "| Check | Exit | Duration | Timeout | Output truncated | Redactions |", "|---|---:|---:|---|---|---:|"]
    for result in manifest.executions:
        exit_code = "timeout" if result.timed_out else str(result.return_code)
        lines.append(f"| `{result.check_id}` | {exit_code} | {result.duration_ms} ms | {'yes' if result.timed_out else 'no'} | {'yes' if result.output_truncated else 'no'} | {result.redactions} |")
    lines += ["", "## Evidence", "", "The manifest records the exact argument vectors, timestamps, exit states, output digests, plan fingerprint, policy fingerprint, and artifact hashes. Raw logs are stored under `checks/`.", ""]
    return "\n".join(lines)


def render_sarif(plan: Plan, manifest: EvidenceManifest | None = None) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    executions = {item.check_id: item for item in (manifest.executions if manifest else [])}
    for item in plan.items:
        execution = executions.get(item.check_id)
        if not item.selected:
            level = "note"
            message = "Skipped: " + " ".join(item.reasons)
        elif execution is None:
            level = "warning"
            message = "Selected but not executed; run changeproof verify with --execute."
        elif execution.passed:
            level = "note"
            message = f"Passed in {execution.duration_ms} ms."
        else:
            level = "error" if item.check_id else "warning"
            message = f"Check failed with exit code {execution.return_code}."
            if execution.timed_out:
                message = "Check timed out."
        results.append({"ruleId": item.check_id, "level": level, "message": {"text": message}})
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "ChangeProof", "informationUri": "https://github.com/Alqudimi/ChangeProof", "rules": [{"id": item.check_id, "name": item.title} for item in plan.items]}}, "results": results}],
    }


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_bundle(manifest: EvidenceManifest, output_dir: Path, include_sarif: bool = True) -> EvidenceManifest:
    output_dir.mkdir(parents=True, exist_ok=True)
    plan_json_path = output_dir / "plan.json"
    plan_json_path.write_text(json.dumps(manifest.plan.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    markdown = render_execution_markdown(manifest) if manifest.executions else render_plan_markdown(manifest.plan)
    (output_dir / "report.md").write_text(markdown, encoding="utf-8")
    if include_sarif:
        (output_dir / "report.sarif.json").write_text(json.dumps(render_sarif(manifest.plan, manifest), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    artifacts: dict[str, str] = {}
    for path in sorted(output_dir.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            artifacts[str(path.relative_to(output_dir))] = _file_sha256(path)
    final = manifest.model_copy(update={"artifact_sha256": artifacts})
    write_manifest(final, output_dir)
    return final
