"""用例语义索引与能力目录模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

CaseStatus = Literal["passed", "failed", "skipped", "unrun"]
CapabilityKind = Literal["service_method", "api_entry", "helper_primitive", "fixture"]


class CaseAssertion(BaseModel):
    expr: str
    message: str = ""


class CaseItem(BaseModel):
    id: str
    project_id: str
    nodeid: str
    file_path: str
    line_no: int
    module_path: str
    module_label: str = ""
    title: str
    expected: str = ""
    notes: str = ""
    markers: list[str] = Field(default_factory=list)
    fixtures: list[str] = Field(default_factory=list)
    called_methods: list[str] = Field(default_factory=list)
    assertions: list[CaseAssertion] = Field(default_factory=list)
    linked_endpoints: list[str] = Field(default_factory=list)
    file_sha256: str = ""
    last_status: CaseStatus = "unrun"
    flaky_score: float = 0.0
    updated_at: str = ""


class CaseDetail(CaseItem):
    source_snippet: str = ""


class PagedCases(BaseModel):
    total: int
    items: list[CaseItem] = Field(default_factory=list)


class CapabilityOut(BaseModel):
    id: str
    project_id: str
    kind: CapabilityKind
    module_name: str
    symbol_name: str
    signature: str
    summary: str = ""
    file_path: str
    line_no: int
    is_write_op: bool = False
    updated_at: str = ""


class SyncIndexResult(BaseModel):
    project_id: str
    scanned_files: int
    upserted_cases: int
    removed_cases: int
    upserted_capabilities: int
    duration_ms: int
