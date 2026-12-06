"""缺陷归因与跨会话知识库模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["P0", "P1", "P2", "P3"]
DefectCategory = Literal["bug", "env_block", "flaky", "spec_gap"]
DefectStatus = Literal["open", "confirmed", "fixed", "closed"]
KnowledgeTopic = Literal[
    "env_quirk",
    "flaky_verdict",
    "defect_pattern",
    "contract_change",
    "business_rule",
]


class DefectOut(BaseModel):
    id: str
    project_id: str
    run_id: str | None = None
    nodeid: str | None = None
    title: str
    severity: Severity = "P2"
    category: DefectCategory = "bug"
    status: DefectStatus = "open"
    evidence_md: str = ""
    root_cause: str = ""
    regression_list: list[str] = Field(default_factory=list)
    owner: str = ""
    created_at: str
    updated_at: str


class KnowledgeOut(BaseModel):
    id: str
    project_id: str
    topic: KnowledgeTopic
    title: str
    content_md: str
    tags: list[str] = Field(default_factory=list)
    verified_by: str = ""
    updated_at: str
