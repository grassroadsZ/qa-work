"""QAWorkbench MCP Server：为外部 Agent 提供与 CLI/Web 共享的窄口工具。

薄注册层：17 个工具函数的实现与定义全部在
``qaw/interfaces/assistant/tool_registry.py``（与 Web 内嵌 AI 助手共用
同一套工具函数、同一份定义），这里只把它们挂到 FastMCP 上，不复制
任何工具行为。
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from qaw.interfaces.assistant.tool_registry import (
    CORE_TOOL_NAMES as TOOL_NAMES,
)
from qaw.interfaces.assistant.tool_registry import (
    create_defect_draft as _create_defect_draft,
)
from qaw.interfaces.assistant.tool_registry import (
    get_api_coverage_gaps as _get_api_coverage_gaps,
)
from qaw.interfaces.assistant.tool_registry import get_apifox_config_status as _get_apifox_config_status
from qaw.interfaces.assistant.tool_registry import (
    get_case_detail as _get_case_detail,
)
from qaw.interfaces.assistant.tool_registry import (
    get_endpoint_schema as _get_endpoint_schema,
)
from qaw.interfaces.assistant.tool_registry import get_run_result as _get_run_result
from qaw.interfaces.assistant.tool_registry import list_capabilities as _list_capabilities
from qaw.interfaces.assistant.tool_registry import list_projects as _list_projects
from qaw.interfaces.assistant.tool_registry import list_recipes as _list_recipes
from qaw.interfaces.assistant.tool_registry import list_suites as _list_suites
from qaw.interfaces.assistant.tool_registry import query_knowledge as _query_knowledge
from qaw.interfaces.assistant.tool_registry import render_and_check_draft as _render_and_check_draft
from qaw.interfaces.assistant.tool_registry import run_pytest_scope as _run_pytest_scope
from qaw.interfaces.assistant.tool_registry import run_recipe as _run_recipe
from qaw.interfaces.assistant.tool_registry import run_suite as _run_suite
from qaw.interfaces.assistant.tool_registry import save_knowledge as _save_knowledge
from qaw.interfaces.assistant.tool_registry import search_cases as _search_cases
from qaw.interfaces.assistant.tool_registry import search_endpoints as _search_endpoints
from qaw.interfaces.assistant.tool_registry import submit_draft as _submit_draft
from qaw.interfaces.assistant.tool_registry import sync_apifox as _sync_apifox
from qaw.interfaces.assistant.tool_registry import sync_project_index as _sync_project_index

__all__ = [
    "TOOL_NAMES",
    "create_defect_draft",
    "get_api_coverage_gaps",
    "get_case_detail",
    "get_endpoint_schema",
    "get_run_result",
    "list_capabilities",
    "list_projects",
    "list_recipes",
    "main",
    "mcp",
    "query_knowledge",
    "render_and_check_draft",
    "run_pytest_scope",
    "run_recipe",
    "save_knowledge",
    "search_cases",
    "search_endpoints",
    "submit_draft",
    "sync_project_index",
]

mcp = FastMCP(
    "qaw",
    instructions=(
        "QAWorkbench 测试工作台。先调用 list_projects 获取 project_id，"
        "再按需检索用例、接口与 Recipe；所有执行类工具只负责入队，"
        "使用 get_run_result 查询执行结果。"
    ),
)

# 与 tool_registry 共用同一函数对象；@mcp.tool() 只做注册，不改行为。
list_projects = mcp.tool()(_list_projects)
sync_project_index = mcp.tool()(_sync_project_index)
search_cases = mcp.tool()(_search_cases)
get_case_detail = mcp.tool()(_get_case_detail)
search_endpoints = mcp.tool()(_search_endpoints)
get_endpoint_schema = mcp.tool()(_get_endpoint_schema)
get_api_coverage_gaps = mcp.tool()(_get_api_coverage_gaps)
list_capabilities = mcp.tool()(_list_capabilities)
list_recipes = mcp.tool()(_list_recipes)
run_recipe = mcp.tool()(_run_recipe)
run_pytest_scope = mcp.tool()(_run_pytest_scope)
get_run_result = mcp.tool()(_get_run_result)
submit_draft = mcp.tool()(_submit_draft)
render_and_check_draft = mcp.tool()(_render_and_check_draft)
create_defect_draft = mcp.tool()(_create_defect_draft)
query_knowledge = mcp.tool()(_query_knowledge)
save_knowledge = mcp.tool()(_save_knowledge)

# Phase 2B 扩展工具：TOOL_NAMES 仍为助手共用的 17 个核心工具（与
# tool_registry.REGISTRY 保持一致）；套件 2 个与 Apifox 2 个工具另行
# 注册，工具名分别见 SUITE_TOOL_NAMES 与 APIFOX_TOOL_NAMES。
from qaw.interfaces.mcp.apifox_tools import APIFOX_TOOL_NAMES
from qaw.interfaces.mcp.suite_tools import SUITE_TOOL_NAMES

list_suites = mcp.tool()(_list_suites)
run_suite = mcp.tool()(_run_suite)
sync_apifox = mcp.tool()(_sync_apifox)
get_apifox_config_status = mcp.tool()(_get_apifox_config_status)

__all__ += [
    "APIFOX_TOOL_NAMES",
    "SUITE_TOOL_NAMES",
    "get_apifox_config_status",
    "list_suites",
    "run_suite",
    "sync_apifox",
]


def main() -> None:
    """以 stdio 传输启动 MCP Server。"""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
