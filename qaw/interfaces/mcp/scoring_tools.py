"""用例打分 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
``register_scoring_tools(mcp)`` 接线，本模块不改 server.py。

工具函数的返回 dict 风格与错误处理照抄 server.py：成功时
``{"ok": True, "data": ...}``，业务异常时 ``{"ok": False, "error": ...}``，
未知异常收敛为 INTERNAL_ERROR，工具本身不抛异常。

与 REST API（``qaw/interfaces/web/routes/scoring_api.py``）返回同一份
数据结构：六个工具都直接调 ``qaw/core/case_scoring_service.py`` 的
返回，不另写一份序列化。

一期工作台不提供内置 AI 打分：这里只有“取打分上下文 + 提交打分结果”
的入口，打分本身由调用这些工具的外部 agent 执行。
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from pydantic import BaseModel

from qaw.config import WorkbenchConfig
from qaw.core import QawError, case_scoring_service
from qaw.core.project_service import get_project
from qaw.db import connect, init_db

SCORING_TOOL_NAMES = (
    "get_requirement_doc",
    "list_generated_cases",
    "list_existing_cases",
    "get_scoring_rubric",
    "submit_case_scores",
    "list_score_reports",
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


def _context(conn: sqlite3.Connection, project_id: str, slug: str) -> dict[str, Any]:
    project = get_project(conn, project_id)
    return case_scoring_service.get_scoring_context(conn, project.id, project.root_path, slug)


def register_scoring_tools(mcp: Any) -> None:
    """在给定的 FastMCP 实例上注册用例打分工具。"""

    @mcp.tool()
    def get_requirement_doc(project_id: str, slug: str) -> dict[str, Any]:
        """读取需求文档（打分上下文里的 requirement 部分，含业务规则表）。"""
        return _execute(lambda conn: _context(conn, project_id, slug)["requirement"])

    @mcp.tool()
    def list_generated_cases(project_id: str, slug: str) -> dict[str, Any]:
        """列出本次生成的用例（打分上下文里的 generated_cases 部分）。"""
        return _execute(lambda conn: _context(conn, project_id, slug)["generated_cases"])

    @mcp.tool()
    def list_existing_cases(project_id: str, slug: str) -> dict[str, Any]:
        """列出已有用例与覆盖关系（打分上下文里的 existing_cases + coverage 部分）。"""
        def _run(conn: sqlite3.Connection) -> dict[str, Any]:
            context = _context(conn, project_id, slug)
            return {
                "existing_cases": context["existing_cases"],
                "coverage": context["coverage"],
            }

        return _execute(_run)

    @mcp.tool()
    def get_scoring_rubric() -> dict[str, Any]:
        """返回打分 rubric（qaw/skills/case_scoring/rubric.yaml 的内容）。"""
        return _execute(lambda conn: case_scoring_service.get_scoring_rubric())

    @mcp.tool()
    def submit_case_scores(
        project_id: str, slug: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """提交打分结果：校验后落盘到需求文件夹下的 scores/（json + md），返回路径与摘要。

        payload 可带 ``skill_version``（如 ``case_scoring@1.0.0`` 或
        ``1.0.0``）：缺省按当前版本处理并记录在落盘记录里；不支持的
        版本返回中文错误，不静默按新版执行。
        """

        def _run(conn: sqlite3.Connection) -> dict[str, Any]:
            project = get_project(conn, project_id)
            return case_scoring_service.submit_case_scores(
                project.root_path, slug, payload
            )

        return _execute(_run)

    @mcp.tool()
    def list_score_reports(project_id: str, slug: str) -> dict[str, Any]:
        """列出历史打分记录（按时间戳倒序，含总体分、时间、文件路径）。"""

        def _run(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            project = get_project(conn, project_id)
            return case_scoring_service.list_score_reports(project.root_path, slug)

        return _execute(_run)
