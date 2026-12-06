"""Apifox 在线同步 MCP 工具（Phase 2B）。

由总协调人在 qaw/interfaces/mcp/server.py 中以
``register_apifox_tools(mcp)`` 接线后生效，本模块不直接修改
server.py。模块级函数与 server.py 的工具同款信封
（{"ok": True, "data": ...} / {"ok": False, "error": ...}），
直接调用与经 MCP 注册调用行为一致；本文件自带 _db/_execute，
避免 import server.py 形成循环依赖。
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from pydantic import BaseModel

from qaw.config import WorkbenchConfig
from qaw.core import QawError
from qaw.core.apifox_service import (
    APIFOX_DEFAULT_BASE_URL,
    get_apifox_config,
    sync_from_apifox,
)
from qaw.db import connect, init_db

APIFOX_TOOL_NAMES = ("sync_apifox", "get_apifox_config_status")


@contextmanager
def _db() -> Iterator[tuple[WorkbenchConfig, sqlite3.Connection]]:
    cfg = WorkbenchConfig.from_env()
    cfg.ensure_dirs()
    conn = connect(cfg.db_path)
    try:
        init_db(conn)
        yield cfg, conn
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


def _execute(action: Callable[[WorkbenchConfig, sqlite3.Connection], Any]) -> dict[str, Any]:
    try:
        with _db() as (cfg, conn):
            data = action(cfg, conn)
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


def sync_apifox(
    project_id: str,
    apifox_project_id: str = "",
    token: str = "",
    base_url: str = APIFOX_DEFAULT_BASE_URL,
    timeout: float = 30,
    version_label: str = "",
) -> dict[str, Any]:
    """从 Apifox 在线拉取 OpenAPI 并增量同步，返回快照 Diff 与覆盖率缺口。

    apifox_project_id/token 为空时使用 instance/keys/ 下已保存的配置；
    只读拉取，不写回 Apifox；返回结果不含 Token。
    """
    return _execute(
        lambda cfg, conn: sync_from_apifox(
            conn,
            project_id,
            project_id_apifox=apifox_project_id or None,
            token=token or None,
            base_url=base_url,
            timeout=timeout,
            keys_dir=cfg.keys_dir,
            version_label=version_label or None,
        )
    )


def get_apifox_config_status(project_id: str) -> dict[str, Any]:
    """查看 Apifox 配置状态（只返回 Token 掩码，永不返回明文）。"""
    return _execute(
        lambda cfg, _conn: get_apifox_config(cfg.keys_dir, project_id)
        or {"configured": False, "project_id": project_id}
    )


def register_apifox_tools(mcp: Any) -> Any:
    """把 Apifox 同步工具注册到给定的 FastMCP 实例上，供 server.py 接线调用。"""
    mcp.tool()(sync_apifox)
    mcp.tool()(get_apifox_config_status)
    return mcp
