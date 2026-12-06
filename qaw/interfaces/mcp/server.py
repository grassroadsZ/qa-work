"""QAWorkbench MCP Server：为外部 Agent 提供与 CLI/Web 共享的窄口工具。"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from qaw.config import WorkbenchConfig
from qaw.core import (
    QawError,
    apifox_service,
    catalog_service,
    defect_service,
    draft_service,
    knowledge_service,
    project_service,
    recipe_service,
    runner_service,
)
from qaw.db import connect, init_db

TOOL_NAMES = (
    "list_projects",
    "sync_project_index",
    "search_cases",
    "get_case_detail",
    "search_endpoints",
    "get_endpoint_schema",
    "get_api_coverage_gaps",
    "list_capabilities",
    "list_recipes",
    "run_recipe",
    "run_pytest_scope",
    "get_run_result",
    "submit_draft",
    "render_and_check_draft",
    "create_defect_draft",
    "query_knowledge",
    "save_knowledge",
)

mcp = FastMCP(
    "qaw",
    instructions=(
        "QAWorkbench 测试工作台。先调用 list_projects 获取 project_id，"
        "再按需检索用例、接口与 Recipe；所有执行类工具只负责入队，"
        "使用 get_run_result 查询执行结果。"
    ),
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


@mcp.tool()
def list_projects() -> dict[str, Any]:
    """列出已挂载项目及允许环境。"""
    return _execute(lambda conn: project_service.list_projects(conn))


@mcp.tool()
def sync_project_index(project_id: str, full: bool = False) -> dict[str, Any]:
    """增量或全量扫描项目 pytest 用例与能力目录。"""
    return _execute(
        lambda conn: catalog_service.sync_project_index(conn, project_id, full=full)
    )


@mcp.tool()
def search_cases(
    project_id: str,
    q: str = "",
    module: str = "",
    marker: str = "",
    status: str = "",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """按关键词、模块、marker 或执行状态检索用例语义卡片。"""
    return _execute(
        lambda conn: catalog_service.search_cases(
            conn,
            project_id,
            q=q,
            module=module,
            marker=marker,
            status=status,
            limit=limit,
            offset=offset,
        )
    )


@mcp.tool()
def get_case_detail(project_id: str, case_id: str) -> dict[str, Any]:
    """读取单条用例的语义卡片与精简源码片段。"""
    return _execute(lambda conn: catalog_service.get_case_detail(conn, project_id, case_id))


@mcp.tool()
def search_endpoints(
    project_id: str,
    q: str = "",
    folder: str = "",
    change_status: str = "",
) -> dict[str, Any]:
    """按路径/目录/变更状态（added/modified）检索接口。"""
    return _execute(
        lambda conn: apifox_service.search_endpoints(
            conn,
            project_id,
            q=q,
            folder=folder,
            change_status=change_status,
        )
    )


@mcp.tool()
def get_endpoint_schema(project_id: str, endpoint_id: str) -> dict[str, Any]:
    """获取单个接口展开 $ref 后的请求/响应 Schema 与必填字段。"""
    return _execute(
        lambda conn: apifox_service.get_endpoint_schema(conn, project_id, endpoint_id)
    )


@mcp.tool()
def get_api_coverage_gaps(project_id: str, snapshot_id: str | None = None) -> dict[str, Any]:
    """返回未覆盖或已变更待补测的接口列表。"""
    return _execute(
        lambda conn: apifox_service.get_coverage_gaps(conn, project_id, snapshot_id)
    )


@mcp.tool()
def list_capabilities(project_id: str, q: str = "", kind: str = "") -> dict[str, Any]:
    """查询项目已有 Service/Helper/Fixture 签名（写草案前必调）。"""
    return _execute(
        lambda conn: catalog_service.list_capabilities(conn, project_id, q=q, kind=kind)
    )


@mcp.tool()
def list_recipes(project_id: str, category: str = "") -> dict[str, Any]:
    """查询可用造数与工具脚本列表及其参数 Schema。"""
    return _execute(
        lambda conn: recipe_service.list_recipes(conn, project_id, category=category)
    )


@mcp.tool()
def run_recipe(
    project_id: str,
    recipe_id: str,
    env: str,
    params: dict[str, Any] | None = None,
    confirmed: bool = False,
    operator: str = "mcp",
) -> dict[str, Any]:
    """校验参数与环境白名单后入队执行 Recipe，返回 run_id。"""
    return _execute(
        lambda conn: runner_service.enqueue_recipe_run(
            conn,
            project_id,
            recipe_id=recipe_id,
            env=env,
            params=params or {},
            operator=operator,
            confirmed=confirmed,
        )
    )


@mcp.tool()
def run_pytest_scope(
    project_id: str,
    env: str,
    targets: list[str],
    markers: str = "",
    operator: str = "mcp",
) -> dict[str, Any]:
    """按安全环境规则入队执行指定用例/目录/套件，返回 run_id。"""
    return _execute(
        lambda conn: runner_service.enqueue_pytest_run(
            conn,
            project_id,
            env=env,
            targets=targets,
            markers=markers,
            operator=operator,
        )
    )


@mcp.tool()
def get_run_result(run_id: str) -> dict[str, Any]:
    """读取执行摘要、失败断言与脱敏 HTTP 轨迹。"""
    return _execute(lambda conn: runner_service.get_run(conn, run_id))


@mcp.tool()
def submit_draft(
    project_id: str,
    draft_type: str,
    spec: dict[str, Any],
    created_by: str = "mcp",
) -> dict[str, Any]:
    """提交用例/Recipe/重构草案 JSON，返回 Schema 校验结果。"""
    return _execute(
        lambda conn: draft_service.submit_draft(
            conn,
            project_id,
            draft_type=draft_type,
            spec=spec,
            created_by=created_by,
        )
    )


@mcp.tool()
def render_and_check_draft(
    draft_id: str,
    run_smoke: bool = False,
    env: str = "",
) -> dict[str, Any]:
    """触发模板渲染与 4 道质量门禁检查（仅预览，不改原仓库）。"""
    return _execute(
        lambda conn: draft_service.render_and_check_draft(
            conn,
            draft_id,
            run_smoke=run_smoke,
            env=env,
        )
    )


@mcp.tool()
def create_defect_draft(
    project_id: str,
    run_id: str,
    nodeid: str,
    title: str = "",
    operator: str = "mcp",
) -> dict[str, Any]:
    """基于失败 run_id 自动组装带证据的缺陷草稿与回归建议。"""
    return _execute(
        lambda conn: defect_service.create_defect_from_run(
            conn,
            project_id,
            run_id=run_id,
            nodeid=nodeid,
            title=title,
            operator=operator,
        )
    )


@mcp.tool()
def query_knowledge(project_id: str, q: str = "", topic: str = "") -> dict[str, Any]:
    """查询 .qa/ 跨会话知识库条目。"""
    return _execute(
        lambda conn: knowledge_service.query_knowledge(conn, project_id, q=q, topic=topic)
    )


@mcp.tool()
def save_knowledge(
    project_id: str,
    topic: str,
    title: str,
    content_md: str,
    tags: list[str],
    verified_by: str,
) -> dict[str, Any]:
    """新增或更新一条经复核的跨会话知识库条目。"""
    return _execute(
        lambda conn: knowledge_service.save_knowledge(
            conn,
            project_id,
            topic=topic,
            title=title,
            content_md=content_md,
            tags=tags,
            verified_by=verified_by,
        )
    )


def main() -> None:
    """以 stdio 传输启动 MCP Server。"""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
