"""Command-line interface for ChangeProof."""

from __future__ import annotations

import json
from pathlib import Path
from typing import NoReturn

import typer

from .core import ChangeProofError, default_base, read_changes, repository_root
from .executor import execute_plan
from .models import Plan, Policy
from .planner import build_plan
from .policy import load_policy, write_example_policy
from .reporters import render_plan_markdown, render_sarif, write_bundle

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Explainable, conservative verification planning for Git changes.")


def _format_error(exc: Exception) -> NoReturn:
    typer.echo(f"error: {exc}", err=True)
    raise typer.Exit(code=2)


def _load_plan(path: Path, base: str, head: str, policy_path: Path | None) -> tuple[Plan, Policy]:
    root = repository_root(path)
    resolved_base = base or default_base(root)
    policy = load_policy(policy_path)
    change_set = read_changes(root, resolved_base, head)
    return build_plan(change_set, policy), policy


def _emit_plan(plan: Plan, output_format: str, output: Path | None) -> None:
    output_format = output_format.lower()
    if output_format not in {"terminal", "json", "markdown", "sarif"}:
        raise ChangeProofError("format must be one of: terminal, json, markdown, sarif")
    if output_format == "json":
        content = json.dumps(plan.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    elif output_format == "markdown":
        content = render_plan_markdown(plan)
    elif output_format == "sarif":
        content = json.dumps(render_sarif(plan), indent=2, ensure_ascii=False) + "\n"
    else:
        selected = [item for item in plan.items if item.selected]
        typer.echo(f"ChangeProof plan: {len(selected)} selected / {len(plan.items)} checks")
        typer.echo(f"Changed paths: {len(plan.change_set.changed_paths)} | fingerprint: {plan.plan_fingerprint}")
        if plan.change_set.changed_paths:
            for changed in plan.change_set.changed_paths:
                typer.echo(f"  {changed.status.value} {changed.path} [{', '.join(surface.value for surface in changed.surfaces)}]")
        for item in plan.items:
            decision = "RUN " if item.selected else "SKIP"
            typer.echo(f"{decision} {item.check_id:<16} ({item.confidence.value}) — {item.reasons[0]}")
        return
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content, encoding="utf-8")
        typer.echo(f"Wrote {output}")
    else:
        typer.echo(content, nl=False)


@app.command("plan")
def plan_cmd(
    path: Path = typer.Argument(Path("."), help="Path inside a Git repository."),
    base: str = typer.Option("", "--base", help="Base revision. Defaults to HEAD~1 or HEAD."),
    head: str = typer.Option("", "--head", help="Head revision. Defaults to the working tree."),
    policy: Path | None = typer.Option(None, "--policy", help="YAML policy file."),
    output_format: str = typer.Option("terminal", "--format", help="terminal, json, markdown, or sarif."),
    output: Path | None = typer.Option(None, "--output", help="Write the selected format to a file."),
) -> None:
    """Create a deterministic verification plan without running checks."""
    try:
        plan, _ = _load_plan(path, base, head, policy)
        _emit_plan(plan, output_format, output)
    except (ChangeProofError, OSError) as exc:
        _format_error(exc)


@app.command("verify")
def verify_cmd(
    path: Path = typer.Argument(Path("."), help="Path inside a Git repository."),
    base: str = typer.Option("", "--base", help="Base revision. Defaults to HEAD~1 or HEAD."),
    head: str = typer.Option("", "--head", help="Head revision. Defaults to the working tree."),
    policy: Path | None = typer.Option(None, "--policy", help="YAML policy file."),
    execute: bool = typer.Option(False, "--execute", help="Execute selected checks. Without this flag only the plan is shown."),
    output_dir: Path = typer.Option(Path(".changeproof"), "--output-dir", help="Evidence bundle directory."),
    output_format: str = typer.Option("terminal", "--format", help="terminal, json, markdown, or sarif."),
) -> None:
    """Plan a change and optionally execute its selected checks."""
    try:
        plan, loaded_policy = _load_plan(path, base, head, policy)
        if not execute:
            _emit_plan(plan, output_format, None)
            typer.echo("Dry run only. Add --execute to run selected commands.")
            return
        manifest = execute_plan(plan, loaded_policy, output_dir)
        manifest = write_bundle(manifest, output_dir)
        if output_format == "terminal":
            typer.echo(f"Evidence bundle: {output_dir}")
            typer.echo(f"Verified: {'yes' if manifest.verified else 'no'}")
            for result in manifest.executions:
                state = "PASS" if result.passed else "FAIL"
                typer.echo(f"{state} {result.check_id:<16} exit={result.return_code} duration={result.duration_ms}ms")
        elif output_format == "json":
            typer.echo(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False))
        elif output_format == "markdown":
            typer.echo((output_dir / "report.md").read_text(encoding="utf-8"))
        elif output_format == "sarif":
            typer.echo(json.dumps(render_sarif(plan, manifest), indent=2, ensure_ascii=False))
        else:
            raise ChangeProofError("format must be one of: terminal, json, markdown, sarif")
        if not manifest.verified:
            raise typer.Exit(code=1)
    except typer.Exit:
        raise
    except (ChangeProofError, OSError) as exc:
        _format_error(exc)


@app.command("init-policy")
def init_policy(path: Path = typer.Argument(Path("changeproof.yml"), help="Policy path to create.")) -> None:
    """Write a documented starter policy."""
    try:
        write_example_policy(path)
        typer.echo(f"Wrote {path}")
    except OSError as exc:
        _format_error(exc)


if __name__ == "__main__":
    app()
