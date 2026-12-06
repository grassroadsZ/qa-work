"""MCP Server 接口包。"""

__all__ = ["main"]


def main() -> None:
    """以 stdio 传输启动 MCP Server（延迟导入避免包初始化时加载 mcp 依赖）。"""
    from .server import main as run_server

    run_server()
