"""注册与 Web 助手共用的 Apifox 工具。"""

from typing import Any

from qaw.interfaces.assistant.tool_registry import get_apifox_config_status, sync_apifox

APIFOX_TOOL_NAMES = ("sync_apifox", "get_apifox_config_status")


def register_apifox_tools(mcp: Any) -> Any:
    mcp.tool()(sync_apifox)
    mcp.tool()(get_apifox_config_status)
    return mcp
