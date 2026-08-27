"""Typed domain models for ChangeProof."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Surface(StrEnum):
    SOURCE = "source"
    TESTS = "tests"
    DOCS = "docs"
    DEPENDENCY = "dependency"
    CI = "ci"
    PACKAGING = "packaging"
    CONFIGURATION = "configuration"
    GENERATED = "generated"
    UNKNOWN = "unknown"


class Confidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    FALLBACK = "fallback"


class ChangeStatus(StrEnum):
    ADDED = "A"
    COPIED = "C"
    DELETED = "D"
    MODIFIED = "M"
    RENAMED = "R"
    TYPE_CHANGED = "T"
    UNMERGED = "U"
    UNKNOWN = "?"


class EvidenceModel(BaseModel):
    """Reject accidental extra fields in persisted artifacts."""

    model_config = ConfigDict(extra="forbid")


class ChangedPath(EvidenceModel):
    path: str = Field(min_length=1)
    status: ChangeStatus
    surfaces: list[Surface] = Field(min_length=1)
    high_risk: bool = False

    @field_validator("path")
    @classmethod
    def validate_relative_path(cls, value: str) -> str:
        candidate = Path(value)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise ValueError("changed paths must be repository-relative")
        return value.replace("\\", "/")


class ChangeSet(EvidenceModel):
    repository: str
    base: str
    head: str
    changed_paths: list[ChangedPath]
    diff_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class CheckSpec(EvidenceModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,63}$")
    title: str = Field(min_length=1, max_length=160)
    command: list[str] = Field(min_length=1, max_length=64)
    triggers: list[Surface] = Field(min_length=1)
    globs: list[str] = Field(default_factory=list, max_length=128)
    timeout_seconds: int = Field(default=120, ge=1, le=3600)
    max_output_bytes: int = Field(default=1_000_000, ge=1_024, le=10_000_000)
    critical: bool = True
    fallback: bool = False
    always_run: bool = False

    @field_validator("command")
    @classmethod
    def validate_command(cls, value: list[str]) -> list[str]:
        if any(not part or "\x00" in part for part in value):
            raise ValueError("command arguments must be non-empty and contain no NUL bytes")
        return value


class Policy(EvidenceModel):
    version: Literal[1] = 1
    fallback_checks: list[str] = Field(default_factory=list, max_length=128)
    checks: list[CheckSpec] = Field(min_length=1, max_length=128)

    @field_validator("checks")
    @classmethod
    def unique_check_ids(cls, value: list[CheckSpec]) -> list[CheckSpec]:
        ids = [check.id for check in value]
        if len(ids) != len(set(ids)):
            raise ValueError("check ids must be unique")
        return value

    @model_validator(mode="after")
    def validate_fallback_ids(self) -> Policy:
        ids = {check.id for check in self.checks}
        missing = sorted(set(self.fallback_checks) - ids)
        if missing:
            raise ValueError(f"fallback_checks reference unknown checks: {', '.join(missing)}")
        return self


class PlanItem(EvidenceModel):
    check_id: str
    title: str
    selected: bool
    confidence: Confidence
    reasons: list[str] = Field(min_length=1)
    matched_paths: list[str] = Field(default_factory=list)


class Plan(EvidenceModel):
    change_set: ChangeSet
    policy_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    plan_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    items: list[PlanItem]
    fallback: bool = False


class ExecutionResult(EvidenceModel):
    check_id: str
    command: list[str]
    started_at: str
    finished_at: str
    duration_ms: int = Field(ge=0)
    return_code: int | None
    timed_out: bool = False
    output_truncated: bool = False
    stdout_file: str | None = None
    stderr_file: str | None = None
    stdout_sha256: str | None = None
    stderr_sha256: str | None = None
    redactions: int = 0

    @property
    def passed(self) -> bool:
        return self.return_code == 0 and not self.timed_out


class EvidenceManifest(EvidenceModel):
    schema_version: Literal[1] = 1
    created_at: str
    plan: Plan
    executions: list[ExecutionResult] = Field(default_factory=list)
    artifact_sha256: dict[str, str] = Field(default_factory=dict)
    verified: bool = False
