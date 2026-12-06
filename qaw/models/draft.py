"""Spec-First 草案与质量门禁模型。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

DraftType = Literal["pytest_case", "recipe", "service_method", "refactor_case"]
DraftStatus = Literal[
    "editing",
    "confirmed",
    "rendered",
    "gate_failed",
    "gate_passed",
    "applied",
    "rejected",
]


class DraftActionCall(BaseModel):
    assign_to: str = "data"
    capability: str = Field(..., min_length=1)
    args: dict[str, Any] = Field(default_factory=dict)
    expect_mode: Literal["ok", "failed", "raw"] = "ok"
    expected_code: int | None = None
    expected_message_contains: str | None = None


class DraftAssertion(BaseModel):
    expr: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)


class CaseDraftSpec(BaseModel):
    target_file: str = Field(..., min_length=1)
    function_name: str = Field(..., pattern=r"^test_[a-z0-9_]+$")
    title: str = Field(..., min_length=2)
    expected: str = ""
    notes: str = ""
    markers: list[str] = Field(default_factory=list)
    fixtures: list[str] = Field(default_factory=list)
    setup_calls: list[DraftActionCall] = Field(default_factory=list)
    action_call: DraftActionCall
    assertions: list[DraftAssertion] = Field(..., min_length=1)


class GateErrorItem(BaseModel):
    line: int | None = None
    rule: str
    message: str


class GateCheckItem(BaseModel):
    name: Literal["ruff", "ast_guard", "pytest_collect", "smoke_run"]
    passed: bool | None = None
    errors: list[GateErrorItem] = Field(default_factory=list)


class GateReport(BaseModel):
    passed: bool = False
    gates: list[GateCheckItem] = Field(default_factory=list)


class DraftOut(BaseModel):
    id: str
    project_id: str
    draft_type: DraftType
    status: DraftStatus
    spec: dict[str, Any]
    rendered_files: dict[str, str] = Field(default_factory=dict)
    diff_text: str = ""
    gate_report: GateReport = Field(default_factory=GateReport)
    created_by: str = "local"
    updated_at: str


class ApplyResult(BaseModel):
    draft_id: str
    written_files: list[str] = Field(default_factory=list)
    status: DraftStatus = "applied"
