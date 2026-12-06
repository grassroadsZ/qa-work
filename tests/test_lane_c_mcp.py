"""泳道 C MCP 入口测试：导入、工具注册与结构化错误。"""

from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("mcp")

from qaw.interfaces.mcp import server


def test_mcp_exposes_all_core_tools() -> None:
    tools = asyncio.run(server.mcp.list_tools())
    registered = {tool.name for tool in tools}
    assert set(server.TOOL_NAMES) <= registered
    assert len(server.TOOL_NAMES) == 17


def test_mcp_list_projects_returns_envelope(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    result = server.list_projects()
    assert result == {"ok": True, "data": []}


def test_mcp_qaw_error_is_structured(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    result = server.get_run_result("missing")
    assert result["ok"] is False
    assert result["error"]["code"] == "NOT_FOUND"
    assert "执行记录不存在" in result["error"]["message"]


def test_mcp_draft_tool_never_raises(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    result = server.submit_draft(project_id="demo", draft_type="pytest_case", spec={})
    assert isinstance(result, dict)
    assert "ok" in result


def test_mcp_main_is_callable() -> None:
    assert callable(server.main)
