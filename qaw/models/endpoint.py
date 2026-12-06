"""Apifox / OpenAPI 接口契约模型。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ChangeStatus = Literal["added", "modified", "unchanged", "removed"]


class EndpointSummary(BaseModel):
    id: str
    project_id: str
    snapshot_id: str
    method: str
    path: str
    folder: str = ""
    summary: str = ""
    required_fields: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    change_status: ChangeStatus = "unchanged"


class EndpointDetail(EndpointSummary):
    request_schema: dict[str, Any] = Field(default_factory=dict)
    response_schema: dict[str, Any] = Field(default_factory=dict)


class SnapshotDiffOut(BaseModel):
    snapshot_id: str
    project_id: str
    version_label: str
    endpoint_count: int
    added: list[str] = Field(default_factory=list)
    modified: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)


class CoverageGap(BaseModel):
    endpoint_id: str
    method: str
    path: str
    folder: str = ""
    summary: str = ""
    change_status: ChangeStatus = "unchanged"
    linked_case_count: int = 0
