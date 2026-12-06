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
from qaw.core import QawError, suite_service
from qaw.db import connect, init_db

SUITE_TOOL_NAMES = ("list_suites", "run_suite")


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
    """在给定的 FastMCP 实例上注册套件工具（list_suites、run_suite）。"""

    @mcp.tool()
    def list_suites(project_id: str) -> dict[str, Any]:
        """列出指定项目下的无代码编排套件。"""
        return _execute(lambda conn: suite_service.list_suites(conn, project_id))

    @mcp.tool()
    def run_suite(
        suite_id: str,
        operator: str = "mcp",
        timeout_seconds: float = 120.0,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        """按序执行套件：每步经执行队列入队，等上一步到终态再入队下一步；
        失败步骤后停止并返回 failed 汇总。需外部 Worker 正在运行。"""
        return _execute(
            lambda conn: suite_service.run_suite(
                conn,
                suite_id,
                operator=operator,
                timeout_seconds=timeout_seconds,
                confirmed=confirmed,
            )
        )
