"""注册与 Web 助手共用的套件工具。"""

from typing import Any

from qaw.interfaces.assistant.tool_registry import list_suites, run_suite

SUITE_TOOL_NAMES = ("list_suites", "run_suite")


def register_suite_tools(mcp: Any) -> None:
    mcp.tool()(list_suites)
    mcp.tool()(run_suite)
