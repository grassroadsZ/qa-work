"""Spec-First 无代码生成草案状态机与门禁服务契约（泳道 B 实现）。"""

from __future__ import annotations

import sqlite3
from typing import Any

from qaw.models import ApplyResult, DraftOut


def submit_draft(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    draft_type: str,
    spec: dict[str, Any],
    created_by: str = "local",
) -> DraftOut:
    """校验结构化草案 Schema 并创建 editing 状态记录。"""
    raise NotImplementedError("泳道 B 实现: submit_draft")


def confirm_draft(
    conn: sqlite3.Connection,
    draft_id: str,
    *,
    spec_patch: dict[str, Any] | None = None,
    operator: str = "local",
) -> DraftOut:
    """人工确认/微调中文草案，将状态推进至 confirmed。"""
    raise NotImplementedError("泳道 B 实现: confirm_draft")


def render_and_check_draft(
    conn: sqlite3.Connection,
    draft_id: str,
    *,
    run_smoke: bool = False,
    env: str = "",
) -> DraftOut:
    """使用确定性 Jinja2 模板渲染代码、生成 Unified Diff 并执行 4 道机械质量门禁。"""
    raise NotImplementedError("泳道 B 实现: render_and_check_draft")


def apply_draft(
    conn: sqlite3.Connection,
    draft_id: str,
    *,
    operator: str,
    approved: bool = False,
) -> ApplyResult:
    """仅当门禁全绿且 approved=True 时将渲染结果写入目标仓库。"""
    raise NotImplementedError("泳道 B 实现: apply_draft")
