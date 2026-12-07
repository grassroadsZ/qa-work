"""草案确认/采纳/读取 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
``register_draft_tools(mcp)`` 接线，本模块不改 server.py。

补齐 AI 闭环缺的三个 MCP 入口（提交与渲染已在 17 个核心工具里）：
``get_draft``（读状态、Diff 与门禁报告）、``confirm_draft``（确认/微调）、
``apply_draft``（采纳落盘）。

红线：采纳一步必须显式传 ``approved=True``，服务层 ``draft_service.apply_draft``
在 approved 缺省/false 或门禁未全绿时直接拒绝，绝不默认自动落盘。
工具函数的返回 dict 风格与错误处理照抄 server.py：成功时
``{"ok": True, "data": ...}``，业务异常时 ``{"ok": False, "error": ...}``，
未知异常收敛为 INTERNAL_ERROR，工具本身不抛异常。
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from pydantic import BaseModel

from qaw.config import WorkbenchConfig
from qaw.core import QawError, draft_service
from qaw.db import connect, init_db

DRAFT_TOOL_NAMES = (
    "get_draft",
    "confirm_draft",
    "apply_draft",
)


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    cfg = WorkbenchConfig.from_env()
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        yield conn
    finally:
        conn.close()


def _jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    return value


def _execute(action: Callable[[sqlite3.Connection], Any]) -> dict[str, Any]:
    try:
        with _db() as conn:
            data = action(conn)
        return {"ok": True, "data": _jsonable(data)}
    except QawError as exc:
        return {"ok": False, "error": exc.to_dict()}
    except Exception as exc:  # noqa: BLE001 - MCP 工具必须返回结构化错误而非崩溃
        return {
            "ok": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"内部错误：{exc}",
                "details": {"type": type(exc).__name__},
            },
        }


def get_draft(draft_id: str) -> dict[str, Any]:
    """读草案：状态、spec、渲染结果、Unified Diff 与门禁报告。"""
    return _execute(lambda conn: draft_service.get_draft(conn, draft_id))


def confirm_draft(
    draft_id: str, spec_patch: dict[str, Any] | None = None
) -> dict[str, Any]:
    """确认草案（editing / gate_failed → confirmed），可带 spec_patch 微调。

    仅 editing 与 gate_failed 状态可确认；其余状态一律拒绝，
    避免跳过渲染与门禁直接采纳。
    """
    return _execute(
        lambda conn: draft_service.confirm_draft(
            conn, draft_id, spec_patch=spec_patch, operator="mcp"
        )
    )


def apply_draft(draft_id: str, approved: bool = False) -> dict[str, Any]:
    """采纳落盘：门禁全绿 + approved=True 时才把渲染结果写入目标仓库。

    approved 必须由调用方显式传 true；缺省或 false 时服务层直接拒绝，
    绝不默认自动落盘。
    """
    return _execute(
        lambda conn: draft_service.apply_draft(
            conn, draft_id, operator="mcp", approved=approved
        )
    )


def register_draft_tools(mcp: Any) -> None:
    """在给定的 FastMCP 实例上注册草案工具（get/confirm/apply）。"""
    mcp.tool()(get_draft)
    mcp.tool()(confirm_draft)
    mcp.tool()(apply_draft)
