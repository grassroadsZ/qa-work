"""套件 MCP 工具：由总协调人在 ``qaw/interfaces/mcp/server.py`` 中以
``register_suite_tools(mcp)`` 接线，本模块不改 server.py。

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
from qaw.core import QawError, requirement_service, skill_versions, suite_service
from qaw.core.project_service import get_project
from qaw.db import connect, init_db

SUITE_TOOL_NAMES = ("list_suites", "run_suite", "create_suite")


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


def register_suite_tools(mcp: Any) -> None:
    """在给定的 FastMCP 实例上注册套件工具（list_suites、run_suite、create_suite）。"""

    @mcp.tool()
    def list_suites(
        project_id: str, requirement_slug: str | None = None
    ) -> dict[str, Any]:
        """列出指定项目下的无代码编排套件；传 requirement_slug 时只返回
        归属该需求的套件（一个需求可有多个场景套件）。"""
        return _execute(
            lambda conn: suite_service.list_suites(
                conn, project_id, requirement_slug=requirement_slug or None
            )
        )

    @mcp.tool()
    def create_suite(
        project_id: str,
        name: str,
        environment: str,
        steps: list[dict[str, Any]],
        description: str = "",
        requirement_slug: str = "",
        skill_version: str = "",
    ) -> dict[str, Any]:
        """创建套件并关联需求（一个套件 = 一个业务场景，如“全部读接口”、
        “就诊业务流程”）；steps 每步为 {"kind": "pytest", "target": ...}
        或 {"kind": "recipe", "recipe_id": ..., "params": {...}}。
        requirement_slug 给出时先校验需求文档存在，关联以列式落到
        suites.requirement_slug（与 REST 同一份落列方式，不写
        description 标记）；不存在的需求直接拒绝。
        skill_version 缺省按当前版本处理，不支持的版本返回中文错误。"""

        def _run(conn: sqlite3.Connection) -> dict[str, Any]:
            project = get_project(conn, project_id)
            resolved = skill_versions.resolve_skill_version(
                skill_versions.API_CASE_AUTHORING, skill_version
            )
            clean_slug = (requirement_slug or "").strip()
            if clean_slug:
                requirement_service.get_requirement(project.root_path, clean_slug)
            suite = suite_service.create_suite(
                conn,
                project.id,
                name=name,
                description=description or "",
                environment=environment,
                steps=steps,
                created_by="mcp",
                requirement_slug=clean_slug,
            )
            return {
                **_jsonable(suite),
                "requirement_slug": suite.requirement_slug,
                "skill_version": resolved,
            }

        return _execute(_run)

    @mcp.tool()
    def run_suite(
        suite_id: str,
        operator: str = "mcp",
        timeout_seconds: float = 120.0,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        """按序执行套件：每步经执行队列入队，等上一步到终态再入队下一步；
        失败步骤后停止并返回 failed 汇总。需外部 Worker 正在运行。
        返回汇总含套件的 requirement_slug（归属需求）。"""
        return _execute(
            lambda conn: suite_service.run_suite(
                conn,
                suite_id,
                operator=operator,
                timeout_seconds=timeout_seconds,
                confirmed=confirmed,
            )
        )
