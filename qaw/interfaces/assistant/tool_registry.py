"""窄口工具注册表：MCP 与 Web 内嵌 AI 助手共用的唯一工具定义来源。

单一事实来源：21 个工具函数的实现（签名、中文 docstring、底层调用）
只定义在这里。``qaw/interfaces/mcp/server.py`` 只做薄注册（把这里的函数
挂到 FastMCP 上），助手经 ``call_tool`` / ``to_openai_tools`` 调用同一套
函数、同一份 JSON Schema 定义，不存在第二份复制粘贴的定义。

权限级别：
- ``read``：只读查询，不改任何状态；
- ``exec_test``：触发索引同步 / 入队执行 / 渲染检查（只入队或只预览，
  不直接写目标仓库）；
- ``write_repo``：提交草案 / 缺陷草稿 / 知识库条目（写库内记录，正式
  落盘仍走草案状态机与人工确认）。

本模块不依赖 ``mcp`` 包，也不提供任何通用文件读写 / shell 工具。
"""

from __future__ import annotations

import inspect
import sqlite3
import typing
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from types import UnionType
from typing import Any, get_args, get_origin

from pydantic import BaseModel, TypeAdapter, ValidationError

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
    suite_service,
)
from qaw.db import connect, init_db

_CONFIG: ContextVar[WorkbenchConfig | None] = ContextVar("qaw_tool_config", default=None)


def current_config() -> WorkbenchConfig:
    return _CONFIG.get() or WorkbenchConfig.from_env()


@contextmanager
def use_config(config: WorkbenchConfig) -> Iterator[None]:
    token = _CONFIG.set(config)
    try:
        yield
    finally:
        _CONFIG.reset(token)

# ---------------------------------------------------------------------------
# 工具实现：与原 MCP server.py 完全一致的行为（信封、错误结构不变）
# ---------------------------------------------------------------------------


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    cfg = current_config()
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
    except Exception as exc:  # noqa: BLE001 - 工具必须返回结构化错误而非崩溃
        return {
            "ok": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"内部错误：{exc}",
                "details": {"type": type(exc).__name__},
            },
        }


def list_projects() -> dict[str, Any]:
    """列出已挂载项目及允许环境。"""
    return _execute(lambda conn: project_service.list_projects(conn))


def sync_project_index(project_id: str, full: bool = False) -> dict[str, Any]:
    """增量或全量扫描项目 pytest 用例与能力目录。"""
    return _execute(
        lambda conn: catalog_service.sync_project_index(conn, project_id, full=full)
    )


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


def get_case_detail(project_id: str, case_id: str) -> dict[str, Any]:
    """读取单条用例的语义卡片与精简源码片段。"""
    return _execute(lambda conn: catalog_service.get_case_detail(conn, project_id, case_id))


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


def get_endpoint_schema(project_id: str, endpoint_id: str) -> dict[str, Any]:
    """获取单个接口展开 $ref 后的请求/响应 Schema 与必填字段。"""
    return _execute(
        lambda conn: apifox_service.get_endpoint_schema(conn, project_id, endpoint_id)
    )


def get_api_coverage_gaps(project_id: str, snapshot_id: str | None = None) -> dict[str, Any]:
    """返回指定快照中尚未关联用例的接口列表。"""
    return _execute(
        lambda conn: apifox_service.get_coverage_gaps(conn, project_id, snapshot_id)
    )


def list_capabilities(project_id: str, q: str = "", kind: str = "") -> dict[str, Any]:
    """查询项目已有 Service/Helper/Fixture 签名（写草案前必调）。"""
    return _execute(
        lambda conn: catalog_service.list_capabilities(conn, project_id, q=q, kind=kind)
    )


def list_recipes(project_id: str, category: str = "") -> dict[str, Any]:
    """查询可用造数与工具脚本列表及其参数 Schema。"""
    return _execute(
        lambda conn: recipe_service.list_recipes(conn, project_id, category=category)
    )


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


def get_run_result(run_id: str) -> dict[str, Any]:
    """读取执行摘要、失败断言与脱敏 HTTP 轨迹。"""
    return _execute(lambda conn: runner_service.get_run(conn, run_id))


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


def query_knowledge(project_id: str, q: str = "", topic: str = "") -> dict[str, Any]:
    """查询工作台 SQLite 跨会话知识库条目。"""
    return _execute(
        lambda conn: knowledge_service.query_knowledge(conn, project_id, q=q, topic=topic)
    )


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


def list_suites(project_id: str) -> dict[str, Any]:
    """列出指定项目下的无代码编排套件。"""
    return _execute(lambda conn: suite_service.list_suites(conn, project_id))


def run_suite(
    suite_id: str,
    operator: str = "mcp",
    timeout_seconds: float = 120.0,
    confirmed: bool = False,
) -> dict[str, Any]:
    """按序入队执行套件，等待各步结果；需要已启动的 Worker。"""
    return _execute(
        lambda conn: suite_service.run_suite(
            conn, suite_id, operator=operator, timeout_seconds=timeout_seconds, confirmed=confirmed
        )
    )


def sync_apifox(
    project_id: str,
    apifox_project_id: str = "",
    token: str = "",
    base_url: str = "",
    timeout: float = 30,
    version_label: str = "",
) -> dict[str, Any]:
    """从 Apifox 只读拉取 OpenAPI，返回快照 Diff 和覆盖缺口。"""
    return _execute(
        lambda conn: apifox_service.sync_from_apifox(
            conn,
            project_id,
            project_id_apifox=apifox_project_id or None,
            token=token or None,
            base_url=base_url or None,
            timeout=timeout,
            keys_dir=current_config().keys_dir,
            version_label=version_label or None,
        )
    )


def get_apifox_config_status(project_id: str) -> dict[str, Any]:
    """读取 Apifox 配置状态，仅返回 Token 掩码。"""
    return _execute(
        lambda conn: apifox_service.get_apifox_config(current_config().keys_dir, project_id)
        or {"configured": False, "project_id": project_id}
    )


# ---------------------------------------------------------------------------
# 注册表：工具名 / 中文描述 / JSON Schema / 权限级别
# ---------------------------------------------------------------------------

CORE_TOOL_NAMES = (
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
TOOL_NAMES = CORE_TOOL_NAMES + (
    "list_suites",
    "run_suite",
    "sync_apifox",
    "get_apifox_config_status",
)

PERMISSIONS: dict[str, str] = {
    "list_projects": "read",
    "sync_project_index": "exec_test",
    "search_cases": "read",
    "get_case_detail": "read",
    "search_endpoints": "read",
    "get_endpoint_schema": "read",
    "get_api_coverage_gaps": "read",
    "list_capabilities": "read",
    "list_recipes": "read",
    "run_recipe": "exec_test",
    "run_pytest_scope": "exec_test",
    "get_run_result": "read",
    "submit_draft": "write_repo",
    "render_and_check_draft": "exec_test",
    "create_defect_draft": "write_repo",
    "query_knowledge": "read",
    "save_knowledge": "write_repo",
    "list_suites": "read",
    "run_suite": "exec_test",
    "sync_apifox": "exec_test",
    "get_apifox_config_status": "read",
}

PERMISSION_LEVELS = ("read", "exec_test", "write_repo")

#: 明确禁止的通用工具名：注册表永远不得出现文件读写 / shell 执行类工具。
FORBIDDEN_TOOL_NAMES = frozenset(
    {
        "read_file",
        "write_file",
        "edit_file",
        "delete_file",
        "list_files",
        "run_bash",
        "run_shell",
        "exec",
        "execute_command",
        "shell",
        "bash",
    }
)

_TOOL_FUNCS: dict[str, Callable[..., dict[str, Any]]] = {
    name: globals()[name] for name in TOOL_NAMES
}


def _annotation_to_schema(annotation: Any) -> dict[str, Any]:
    """把函数参数注解转成 JSON Schema 片段（定义由签名派生，不手写第二份）。"""
    if annotation is inspect.Parameter.empty or annotation is Any:
        return {}
    origin = get_origin(annotation)
    if origin in (typing.Union, UnionType):
        return {"anyOf": [_annotation_to_schema(item) for item in get_args(annotation)]}
    if annotation is type(None):
        return {"type": "null"}
    if annotation is str:
        return {"type": "string"}
    if annotation is int:
        return {"type": "integer"}
    if annotation is float:
        return {"type": "number"}
    if annotation is bool:
        return {"type": "boolean"}
    if origin in (list, tuple):
        items = get_args(annotation)
        schema: dict[str, Any] = {"type": "array"}
        if items:
            schema["items"] = _annotation_to_schema(items[0])
        return schema
    if origin is dict:
        return {"type": "object"}
    if annotation is dict:
        return {"type": "object"}
    return {}


def _parameters_schema(func: Callable[..., Any]) -> dict[str, Any]:
    """从函数签名派生 OpenAI function-calling 参数 Schema。"""
    try:
        hints = typing.get_type_hints(func)
    except Exception:  # noqa: BLE001 - 注解解析失败时退回空 Schema 描述
        hints = {}
    properties: dict[str, Any] = {}
    required: list[str] = []
    for param in inspect.signature(func).parameters.values():
        if param.name in {"self", "cls"}:
            continue
        schema = _annotation_to_schema(hints.get(param.name, param.annotation))
        if param.default is not inspect.Parameter.empty:
            schema["default"] = param.default
        else:
            required.append(param.name)
        properties[param.name] = schema
    return {"type": "object", "properties": properties, "required": required}


@dataclass(frozen=True)
class ToolDefinition:
    """单个窄口工具的注册信息。"""

    name: str
    description: str
    parameters: dict[str, Any]
    permission: str
    func: Callable[..., dict[str, Any]] = field(repr=False)

    def to_openai_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def _build_registry() -> dict[str, ToolDefinition]:
    registry: dict[str, ToolDefinition] = {}
    for name in TOOL_NAMES:
        func = _TOOL_FUNCS[name]
        registry[name] = ToolDefinition(
            name=name,
            description=(inspect.getdoc(func) or "").strip(),
            parameters=_parameters_schema(func),
            permission=PERMISSIONS[name],
            func=func,
        )
    return registry


REGISTRY: dict[str, ToolDefinition] = _build_registry()


def get_tool(name: str) -> ToolDefinition | None:
    """按名取工具定义，未注册返回 None。"""
    return REGISTRY.get(name)


def list_tool_definitions() -> list[ToolDefinition]:
    """按 TOOL_NAMES 顺序返回全部工具定义。"""
    return [REGISTRY[name] for name in TOOL_NAMES]


def to_openai_tools() -> list[dict[str, Any]]:
    """返回 OpenAI function-calling 格式的工具列表（助手与模型交互用）。"""
    return [definition.to_openai_tool() for definition in list_tool_definitions()]


def call_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """调用注册表中的窄口工具；未知工具或多余参数返回结构化错误，不抛异常。

    只接受注册表内的工具名，天然拒绝任何通用文件读写 / shell 工具。
    """
    definition = REGISTRY.get(name)
    if definition is None:
        return {
            "ok": False,
            "error": {
                "code": "UNKNOWN_TOOL",
                "message": f"未知工具：{name}，助手只能调用注册表内的窄口工具",
                "details": {"tool": name},
            },
        }
    args = dict(arguments or {})
    allowed = set(definition.parameters.get("properties", {}))
    unknown = sorted(set(args) - allowed)
    if unknown:
        return {
            "ok": False,
            "error": {
                "code": "INVALID_ARGUMENTS",
                "message": f"工具 {name} 不支持参数：{', '.join(unknown)}",
                "details": {"tool": name, "unknown_arguments": unknown},
            },
        }
    try:
        hints = typing.get_type_hints(definition.func)
        signature = inspect.signature(definition.func)
        for parameter in signature.parameters.values():
            if parameter.name in args:
                TypeAdapter(hints[parameter.name]).validate_python(args[parameter.name], strict=True)
            elif parameter.default is inspect.Parameter.empty:
                raise TypeError(f"缺少必填参数 {parameter.name}")
    except (ValidationError, TypeError) as exc:
        if isinstance(exc, ValidationError):
            details = [{"field": item["loc"], "message": item["msg"]} for item in exc.errors()]
        else:
            details = [{"message": str(exc)}]
        return {
            "ok": False,
            "error": {"code": "INVALID_ARGUMENTS", "message": f"工具 {name} 参数校验失败", "details": details},
        }
    try:
        return definition.func(**args)
    except TypeError as exc:
        return {
            "ok": False,
            "error": {
                "code": "INVALID_ARGUMENTS",
                "message": f"工具 {name} 参数错误：{exc}",
                "details": {"tool": name},
            },
        }
    except Exception as exc:  # noqa: BLE001 - 工具层永不向循环抛原始异常
        return {
            "ok": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"工具 {name} 内部错误：{exc}",
                "details": {"tool": name, "type": type(exc).__name__},
            },
        }
