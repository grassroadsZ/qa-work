"""业务需求 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
``register_requirement_tools(mcp)`` 接线，本模块不改 server.py。

需求的事实来源是挂载项目下的 `.qaw/requirements/<slug>/index.md`
文档（文件式服务），list/create/get/update 均读写文档；
import_requirements 把文档导入数据库做快照（幂等 upsert）。

工具函数的返回 dict 风格与错误处理照抄 server.py：成功时
``{"ok": True, "data": ...}``，业务异常时 ``{"ok": False, "error": ...}``，
未知异常收敛为 INTERNAL_ERROR，工具本身不抛异常。
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from qaw.config import WorkbenchConfig
from qaw.core import QawError, requirement_service
from qaw.core.project_service import get_project
from qaw.db import connect, init_db

REQUIREMENT_TOOL_NAMES = (
    "list_requirements",
    "create_requirement",
    "get_requirement",
    "update_requirement",
    "import_requirements",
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
    except NotImplementedError as exc:
        return {
            "ok": False,
            "error": {
                "code": "NOT_IMPLEMENTED",
                "message": f"该能力尚未实现（相关泳道仍在开发中）：{exc}",
                "details": {},
            },
        }
    except Exception as exc:  # noqa: BLE001 - MCP 工具必须返回结构化错误而非崩溃
        return {
            "ok": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"内部错误：{exc}",
                "details": {"type": type(exc).__name__},
            },
        }


def _project_root(conn: sqlite3.Connection, project_id: str) -> Path:
    return Path(get_project(conn, project_id).root_path)


def register_requirement_tools(mcp: Any) -> None:
    """在给定的 FastMCP 实例上注册需求工具（list/create/get/update/import）。"""

    @mcp.tool()
    def list_requirements(project_id: str, status: str = "") -> dict[str, Any]:
        """列出指定项目下的需求文档（读 `.qaw/requirements/` 下的 Markdown）。"""
        def action(conn: sqlite3.Connection) -> Any:
            docs = requirement_service.list_requirements(_project_root(conn, project_id))
            if status:
                docs = [doc for doc in docs if doc.status == status]
            return docs

        return _execute(action)

    @mcp.tool()
    def create_requirement(
        project_id: str,
        title: str,
        background: str = "",
        goal: str = "",
        scope: str = "",
        rules: list[dict[str, Any]] | None = None,
        owner: str = "local",
    ) -> dict[str, Any]:
        """新建需求文档（写 `.qaw/requirements/<slug>/index.md`）。"""
        return _execute(
            lambda conn: requirement_service.create_requirement(
                _project_root(conn, project_id),
                title=title,
                background=background,
                goal=goal,
                scope=scope,
                rules=rules,
                owner=owner,
            )
        )

    @mcp.tool()
    def get_requirement(project_id: str, slug: str) -> dict[str, Any]:
        """按 slug 读取单份需求文档（含业务规则表）。"""
        return _execute(
            lambda conn: requirement_service.get_requirement(
                _project_root(conn, project_id), slug
            )
        )

    @mcp.tool()
    def update_requirement(
        project_id: str,
        slug: str,
        title: str | None = None,
        background: str | None = None,
        goal: str | None = None,
        scope: str | None = None,
        status: str | None = None,
        rules: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """更新需求文档；传 rules 时整组替换规则并 version +1。"""
        return _execute(
            lambda conn: requirement_service.update_requirement(
                _project_root(conn, project_id),
                slug,
                title=title,
                background=background,
                goal=goal,
                scope=scope,
                status=status,
                rules=rules,
            )
        )

    @mcp.tool()
    def import_requirements(project_id: str) -> dict[str, Any]:
        """把项目下的需求文档导入数据库做快照（按 id 幂等 upsert），返回计数。"""
        return _execute(
            lambda conn: requirement_service.import_requirements(
                conn, project_id, _project_root(conn, project_id)
            )
        )
