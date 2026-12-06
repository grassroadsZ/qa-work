"""执行任务、断言轨迹、套件编排与归因模型。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

RunType = Literal["pytest", "recipe", "gate_check"]
RunStatus = Literal["queued", "running", "passed", "failed", "cancelled", "error"]
FailureKind = Literal["env_block", "assertion_fail", "flaky", "script_error", "unknown"]


class RunSummary(BaseModel):
    total: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    error: int = 0
    duration_ms: int = 0


class OutputFieldItem(BaseModel):
    key: str
    label: str
    value: Any = None


class RunOutputPayload(BaseModel):
    fields: list[OutputFieldItem] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)


class AssertionTraceItem(BaseModel):
    expr: str
    passed: bool
    actual: str = ""
    message: str = ""


class HttpTraceItem(BaseModel):
    method: str
    url: str
    status_code: int
    duration_ms: int = 0
    req_preview: str = ""
    resp_preview: str = ""


class RunCaseResultOut(BaseModel):
    nodeid: str
    outcome: Literal["passed", "failed", "skipped", "error"]
    duration_ms: int = 0
    failure_kind: FailureKind | None = None
    error_summary: str = ""
    assertions_log: list[AssertionTraceItem] = Field(default_factory=list)
    http_trace: list[HttpTraceItem] = Field(default_factory=list)


class PytestRunRequest(BaseModel):
    env: str
    targets: list[str] = Field(default_factory=list)
    markers: str = ""
    extra_args: list[str] = Field(default_factory=list)


class RunOut(BaseModel):
    id: str
    project_id: str
    run_type: RunType
    target_ref: str
    environment: str
    operator: str = "local"
    lock_key: str | None = None
    command_text: str = ""
    status: RunStatus
    summary: RunSummary = Field(default_factory=RunSummary)
    output: RunOutputPayload = Field(default_factory=RunOutputPayload)
    log_path: str | None = None
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None


class RunDetail(RunOut):
    params: dict[str, Any] = Field(default_factory=dict)
    case_results: list[RunCaseResultOut] = Field(default_factory=list)


class SuiteStep(BaseModel):
    order: int
    type: Literal["recipe", "pytest"]
    ref: str
    params: dict[str, Any] = Field(default_factory=dict)
    stop_on_fail: bool = True
