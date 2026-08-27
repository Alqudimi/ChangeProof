"""Bounded, shell-free check execution and evidence bundle writing."""

from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from .core import ChangeProofError, redact, safe_environment
from .models import EvidenceManifest, ExecutionResult, Plan, Policy


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _terminate(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        process.kill()


def execute_plan(plan: Plan, policy: Policy, output_dir: Path) -> EvidenceManifest:
    output_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = output_dir / "checks"
    logs_dir.mkdir(parents=True, exist_ok=True)
    checks = {check.id: check for check in policy.checks}
    executions: list[ExecutionResult] = []

    for item in plan.items:
        if not item.selected:
            continue
        check = checks[item.check_id]
        started = now_iso()
        started_at = datetime.now(UTC)
        timed_out = False
        try:
            process = subprocess.Popen(
                check.command,
                cwd=plan.change_set.repository,
                env=safe_environment(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                start_new_session=True,
            )
            try:
                stdout, stderr = process.communicate(timeout=check.timeout_seconds)
                return_code = process.returncode
            except subprocess.TimeoutExpired as exc:
                timed_out = True
                _terminate(process)
                partial_stdout, partial_stderr = process.communicate()
                stdout = (exc.output or b"") + partial_stdout
                stderr = (exc.stderr or b"") + partial_stderr
                return_code = None
        except OSError as exc:
            raise ChangeProofError(f"Unable to execute check {check.id}: {exc}") from exc

        stdout_text, stdout_redactions = redact(stdout.decode("utf-8", errors="replace"))
        stderr_text, stderr_redactions = redact(stderr.decode("utf-8", errors="replace"))
        stdout_bytes = stdout_text.encode("utf-8")
        stderr_bytes = stderr_text.encode("utf-8")
        output_truncated = len(stdout_bytes) > check.max_output_bytes or len(stderr_bytes) > check.max_output_bytes
        stdout_bytes = stdout_bytes[: check.max_output_bytes]
        stderr_bytes = stderr_bytes[: check.max_output_bytes]
        stdout_path = logs_dir / f"{check.id}.stdout.log"
        stderr_path = logs_dir / f"{check.id}.stderr.log"
        stdout_path.write_bytes(stdout_bytes)
        stderr_path.write_bytes(stderr_bytes)
        finished = now_iso()
        duration = int((datetime.now(UTC) - started_at).total_seconds() * 1000)
        executions.append(
            ExecutionResult(
                check_id=check.id,
                command=check.command,
                started_at=started,
                finished_at=finished,
                duration_ms=max(0, duration),
                return_code=return_code,
                timed_out=timed_out,
                output_truncated=output_truncated,
                stdout_file=str(stdout_path.relative_to(output_dir)),
                stderr_file=str(stderr_path.relative_to(output_dir)),
                stdout_sha256=digest_bytes(stdout_bytes),
                stderr_sha256=digest_bytes(stderr_bytes),
                redactions=stdout_redactions + stderr_redactions,
            )
        )

    critical = {check.id for check in policy.checks if check.critical}
    verified = all(result.passed for result in executions if result.check_id in critical)
    return EvidenceManifest(created_at=now_iso(), plan=plan, executions=executions, verified=verified)


def write_manifest(manifest: EvidenceManifest, output_dir: Path) -> Path:
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest_path
