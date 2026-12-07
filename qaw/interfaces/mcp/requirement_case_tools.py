"""需求用例 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
``register_requirement_case_tools(mcp)`` 接线，本模块不改 server.py。

工具函数的返回 dict 风格与错误处理照抄 server.py：成功时
``{"ok": True, "data": ...}``，业务异常时 ``{"ok": False, "error": ...}``，
未知异常收敛为 INTERNAL_ERROR，工具本身不抛异常。

生成是无状态的：每次调用都按挂载项目里
``.qaw/requirements/<slug>/index.md`` 的当前文档重新生成同一批用例。
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from pydantic import BaseModel

from qaw.config import WorkbenchConfig
from qaw.core import QawError, requirement_case_service, skill_versions
from qaw.core.project_service import get_project
from qaw.db import connect, init_db

REQUIREMENT_CASE_TOOL_NAMES = (
    "generate_requirement_cases",
    "list_requirement_cases",
    "export_requirement_cases",
    "submit_requirement_cases_as_drafts",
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


def _resolve_root(conn: sqlite3.Connection, project_id: str) -> tuple[str, str]:
    project = get_project(conn, project_id)
    return project.root_path, project.id


def _generate(conn: sqlite3.Connection, project_id: str, slug: str) -> Any:
    root_path, resolved_id = _resolve_root(conn, project_id)
    return requirement_case_service.generate_cases(root_path, slug, conn=conn, project_id=resolved_id)


def register_requirement_case_tools(mcp: Any) -> None:
    """在给定的 FastMCP 实例上注册需求用例工具。"""

    @mcp.tool()
    def generate_requirement_cases(
        project_id: str, slug: str, skill_version: str = ""
    ) -> dict[str, Any]:
        """按需求文档确定性生成可执行测试用例（每规则至少 1 条正向）。

        任务开始时声明所用 skill 版本（skill_version，如
        api_case_authoring@1.0.0 或 1.0.0）：缺省按当前版本处理，
        返回里带本次任务绑定的版本；不支持的版本返回中文错误。"""

        def _run(conn: sqlite3.Connection) -> dict[str, Any]:
            resolved = skill_versions.resolve_skill_version(
                skill_versions.API_CASE_AUTHORING, skill_version
            )
            cases = _generate(conn, project_id, slug)
            return {"cases": _jsonable(cases), "skill_version": resolved}

        return _execute(_run)

    @mcp.tool()
    def list_requirement_cases(project_id: str, slug: str) -> dict[str, Any]:
        """列出需求文档生成的用例（重新生成，与 generate 同一批）。"""
        return _execute(lambda conn: _generate(conn, project_id, slug))

    @mcp.tool()
    def export_requirement_cases(project_id: str, slug: str, fmt: str = "markdown") -> dict[str, Any]:
        """导出需求用例（markdown / json / csv），返回文件名与文本内容。"""

        def _run(conn: sqlite3.Connection) -> dict[str, str]:
            root_path, resolved_id = _resolve_root(conn, project_id)
            filename, content = requirement_case_service.export_cases(
                root_path, slug, fmt, conn=conn, project_id=resolved_id
            )
            return {"filename": filename, "content": content}

        return _execute(_run)

    @mcp.tool()
    def submit_requirement_cases_as_drafts(
        project_id: str,
        slug: str,
        case_ids: list[str],
        operator: str = "mcp",
    ) -> dict[str, Any]:
        """把选中的用例提交为 pytest_case 草案（editing 状态，幂等）。"""

        def _run(conn: sqlite3.Connection) -> dict[str, Any]:
            root_path, resolved_id = _resolve_root(conn, project_id)
            draft_ids = requirement_case_service.submit_cases_as_drafts(
                conn,
                resolved_id,
                root_path,
                slug,
                list(case_ids),
                operator=operator,
            )
            return {"slug": slug, "draft_ids": draft_ids}

        return _execute(_run)
