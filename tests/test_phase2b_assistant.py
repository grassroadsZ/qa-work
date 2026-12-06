"""Phase 2B 2.6 线测试：Web 内嵌 AI 助手。

全部用 Fake 客户端 / httpx MockTransport，绝不用真实 Key、真实网络。
工具调用走真实注册表（call_tool），但只调只读 / 本地 DB 工具。
"""

from __future__ import annotations

import asyncio
import json
import stat
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

pytest.importorskip("mcp")

from qaw.config import WorkbenchConfig
from qaw.interfaces.assistant import (
    FORBIDDEN_TOOL_NAMES,
    PERMISSION_LEVELS,
    REGISTRY,
    TOOL_NAMES,
)
from qaw.interfaces.assistant.client import (
    ChatResponse,
    ModelClientError,
    OpenAICompatibleClient,
)
from qaw.interfaces.assistant.key_store import (
    key_status,
    load_api_key,
    mask_api_key,
    save_api_key,
)
from qaw.interfaces.assistant.service import (
    ChatResult,
    StepRecord,
    find_result_links,
    run_chat,
    stored_to_model_messages,
)
from qaw.interfaces.assistant.store import (
    list_sessions,
    load_session,
    new_session_id,
    save_session,
    validate_session_id,
)
from qaw.interfaces.assistant.tool_registry import (
    call_tool,
    list_tool_definitions,
    to_openai_tools,
)
from qaw.interfaces.mcp import server as mcp_server
from qaw.interfaces.web.app import create_app
from qaw.interfaces.web.routes import chat as chat_routes

SECRET_KEY = "sk-testkey1234"


# ---------------------------------------------------------------------------
# Fake 模型客户端
# ---------------------------------------------------------------------------


class FakeClient:
    """按脚本返回模型响应的 Fake 客户端；脚本耗尽后返回默认收尾回答。"""

    def __init__(self, responses: list[ChatResponse] | None = None) -> None:
        self._responses = list(responses or [])
        self.calls: list[tuple[list, list | None]] = []

    def chat(self, messages, tools=None):
        self.calls.append((messages, tools))
        if self._responses:
            return self._responses.pop(0)
        return ChatResponse(content="完成")

    def close(self) -> None:
        pass


def _tool_response(name: str, arguments: dict | None = None) -> ChatResponse:
    return ChatResponse(
        content=None,
        tool_calls=[{"id": "call-1", "name": name, "arguments": arguments or {}}],
    )


class AlwaysToolClient:
    """永远要求调 list_projects 的 Fake 客户端（用于 max_steps 上限测试）。"""

    def __init__(self) -> None:
        self.calls = 0

    def chat(self, messages, tools=None):
        self.calls += 1
        return _tool_response("list_projects")

    def close(self) -> None:
        pass


# ---------------------------------------------------------------------------
# 工具注册表与 MCP 一致性
# ---------------------------------------------------------------------------


def test_registry_matches_mcp_tool_set() -> None:
    tools = asyncio.run(mcp_server.mcp.list_tools())
    mcp_names = {tool.name for tool in tools}
    extension = set(mcp_server.SUITE_TOOL_NAMES) | set(mcp_server.APIFOX_TOOL_NAMES)
    assert set(TOOL_NAMES) == mcp_names
    assert extension <= mcp_names
    assert set(mcp_server.TOOL_NAMES) <= set(REGISTRY)
    assert len(TOOL_NAMES) == 21
    assert len(REGISTRY) == 21


def test_registry_shares_same_functions_as_mcp_server() -> None:
    """助手与 MCP 调同一套工具函数对象，不是复制粘贴的第二份定义。"""
    for name in TOOL_NAMES:
        assert REGISTRY[name].func is getattr(mcp_server, f"_{name}"), name


def test_registry_has_no_generic_file_or_shell_tools() -> None:
    assert not (set(REGISTRY) & FORBIDDEN_TOOL_NAMES)
    for name in REGISTRY:
        assert "file" not in name and "bash" not in name and "shell" not in name


def test_registry_definitions_have_schema_and_permission() -> None:
    for definition in list_tool_definitions():
        assert definition.description, definition.name
        assert definition.permission in PERMISSION_LEVELS
        assert definition.parameters["type"] == "object"
        assert isinstance(definition.parameters["properties"], dict)
        assert isinstance(definition.parameters["required"], list)
    assert REGISTRY["list_projects"].parameters["required"] == []
    assert REGISTRY["search_cases"].parameters["required"] == ["project_id"]
    assert REGISTRY["run_pytest_scope"].parameters["required"] == [
        "project_id",
        "env",
        "targets",
    ]
    assert REGISTRY["run_pytest_scope"].parameters["properties"]["targets"] == {
        "type": "array",
        "items": {"type": "string"},
    }
    assert REGISTRY["submit_draft"].permission == "write_repo"
    assert REGISTRY["run_recipe"].permission == "exec_test"
    assert REGISTRY["search_cases"].permission == "read"


def test_openai_tools_shape() -> None:
    tools = to_openai_tools()
    assert len(tools) == 21
    assert tools[0]["type"] == "function"
    assert tools[0]["function"]["name"] == "list_projects"


def test_call_tool_unknown_and_bad_arguments() -> None:
    result = call_tool("read_file", {"path": "/etc/passwd"})
    assert result["ok"] is False
    assert result["error"]["code"] == "UNKNOWN_TOOL"
    result = call_tool("list_projects", {"surprise": 1})
    assert result["ok"] is False
    assert result["error"]["code"] == "INVALID_ARGUMENTS"


def test_mcp_tools_still_behave(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    assert mcp_server.list_projects() == {"ok": True, "data": []}
    result = mcp_server.get_run_result("missing")
    assert result["ok"] is False
    assert result["error"]["code"] == "NOT_FOUND"


# ---------------------------------------------------------------------------
# 执行循环：max_steps / 连续失败中断
# ---------------------------------------------------------------------------


def test_max_steps_stops_after_eight(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    result = run_chat(AlwaysToolClient(), "列出项目")
    assert result.steps_used == 8
    assert len(result.steps) == 8
    assert result.stopped_reason == "max_steps"
    assert "8" in result.reply
    assert all(step.tool_name == "list_projects" for step in result.steps)


def test_repeated_same_tool_same_args_failure_interrupts(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    client = FakeClient(
        [
            _tool_response("get_run_result", {"run_id": "missing"}),
            _tool_response("get_run_result", {"run_id": "missing"}),
            ChatResponse(content="不该到达这里"),
        ]
    )
    result = run_chat(client, "查一个不存在的执行记录")
    assert result.stopped_reason == "repeated_tool_failure"
    assert result.steps_used == 2
    assert "连续" in result.reply and "失败" in result.reply
    assert "get_run_result" in result.reply
    assert len(client.calls) == 2  # 中断后不再调模型


def test_one_failure_then_success_resets_counter(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    client = FakeClient(
        [
            _tool_response("get_run_result", {"run_id": "missing"}),
            _tool_response("list_projects"),
            ChatResponse(content="查到了"),
        ]
    )
    result = run_chat(client, "先查错的，再列项目")
    assert result.stopped_reason is None
    assert result.reply == "查到了"
    assert result.steps_used == 2
    assert [step.ok for step in result.steps] == [False, True]


def test_different_arguments_failures_do_not_interrupt(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    client = FakeClient(
        [
            _tool_response("get_run_result", {"run_id": "missing-a"}),
            _tool_response("get_run_result", {"run_id": "missing-b"}),
            ChatResponse(content="都查不到"),
        ]
    )
    result = run_chat(client, "查两个不存在的执行记录")
    assert result.stopped_reason is None
    assert result.reply == "都查不到"
    assert result.steps_used == 2


def test_direct_answer_without_tools() -> None:
    result = run_chat(FakeClient([ChatResponse(content="你好")]), "你好")
    assert result.reply == "你好"
    assert result.steps_used == 0
    assert result.stopped_reason is None


def test_no_client_means_explicitly_unavailable() -> None:
    result = run_chat(None, "你好")
    assert result.stopped_reason == "no_api_key"
    assert "未配置模型，不可用" in result.reply


def test_step_records_are_redacted(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    client = FakeClient(
        [
            _tool_response("get_run_result", {"run_id": "missing"}),
            ChatResponse(content="done"),
        ]
    )
    result = run_chat(client, "查记录")
    assert result.steps[0].to_dict()["arguments"] == {"run_id": "missing"}
    assert result.steps[0].result["ok"] is False


# ---------------------------------------------------------------------------
# 模型客户端：超时 60s、错误处理、不泄露 Key
# ---------------------------------------------------------------------------


def test_client_timeout_is_60_seconds() -> None:
    client = OpenAICompatibleClient(SECRET_KEY)
    assert client.timeout.read == 60.0
    assert client.timeout.connect == 60.0
    custom = OpenAICompatibleClient(SECRET_KEY, timeout=5.0)
    assert custom.timeout.read == 5.0


def test_client_timeout_error_is_chinese_and_key_free() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("read timed out", request=request)

    client = OpenAICompatibleClient(
        SECRET_KEY, transport=httpx.MockTransport(_handler)
    )
    with pytest.raises(ModelClientError, match="超时"):
        client.chat([{"role": "user", "content": "hi"}])


def test_client_parses_tool_calls_and_never_returns_key() -> None:
    seen: dict[str, str] = {}

    def _handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("Authorization", "")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call-1",
                                    "type": "function",
                                    "function": {
                                        "name": "list_projects",
                                        "arguments": "{}",
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
        )

    client = OpenAICompatibleClient(
        SECRET_KEY, transport=httpx.MockTransport(_handler)
    )
    response = client.chat([{"role": "user", "content": "列出项目"}])
    assert seen["auth"] == f"Bearer {SECRET_KEY}"
    assert response.has_tool_calls
    assert response.tool_calls[0]["name"] == "list_projects"
    assert SECRET_KEY not in json.dumps(response.tool_calls, ensure_ascii=False)
    assert SECRET_KEY not in (response.content or "")


def test_client_keeps_execution_arguments_and_reports_invalid_json() -> None:
    responses = [
        '{"project_id":"demo","params":{"token":"fixture-value"}}',
        '{"project_id":',
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {
            "tool_calls": [{
                "id": "call-1",
                "function": {"name": "run_recipe", "arguments": responses.pop(0)},
            }],
        }}]})

    client = OpenAICompatibleClient(SECRET_KEY, transport=httpx.MockTransport(handler))
    try:
        response = client.chat([])
        assert response.tool_calls[0]["arguments"]["params"]["token"] == "fixture-value"
        response = client.chat([])
        assert response.tool_calls[0]["argument_error"]
    finally:
        client.close()


def test_tool_arguments_require_types_and_optional_schemas() -> None:
    assert REGISTRY["run_recipe"].parameters["properties"]["params"]["anyOf"] == [
        {"type": "object"}, {"type": "null"},
    ]
    assert REGISTRY["get_api_coverage_gaps"].parameters["properties"]["snapshot_id"]["anyOf"] == [
        {"type": "string"}, {"type": "null"},
    ]
    result = call_tool("run_pytest_scope", {"project_id": "demo", "env": "test", "targets": "tests"})
    assert result["error"]["code"] == "INVALID_ARGUMENTS"


def test_loop_refuses_model_supplied_confirmation(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path))
    client = FakeClient([
        _tool_response("run_recipe", {
            "project_id": "demo", "recipe_id": "dangerous", "env": "test", "confirmed": True,
        }),
        ChatResponse(content="请在执行页面确认"),
    ])
    result = run_chat(client, "执行清理")
    assert result.steps[0].result["error"]["code"] == "CONFIRMATION_REQUIRED"


def test_client_http_error_is_chinese() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "bad key"})

    client = OpenAICompatibleClient(
        SECRET_KEY, transport=httpx.MockTransport(_handler)
    )
    with pytest.raises(ModelClientError, match="401"):
        client.chat([{"role": "user", "content": "hi"}])


def test_client_requires_key() -> None:
    with pytest.raises(ValueError, match="Key"):
        OpenAICompatibleClient("")


# ---------------------------------------------------------------------------
# Key 存储与脱敏
# ---------------------------------------------------------------------------


def _cfg(tmp_path: Path) -> WorkbenchConfig:
    return WorkbenchConfig.from_env(tmp_path / "data")


def test_key_file_is_0600_and_masked(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = _cfg(tmp_path)
    path = save_api_key(cfg, SECRET_KEY)
    assert path.is_file()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert SECRET_KEY not in path.read_text(encoding="utf-8")
    assert load_api_key(cfg) == SECRET_KEY
    assert mask_api_key(SECRET_KEY) == "sk-****1234"
    assert SECRET_KEY not in mask_api_key(SECRET_KEY)
    status = key_status(cfg)
    assert status["configured"] is True
    assert status["source"] == "file"
    assert status["masked"] == "sk-****1234"
    assert SECRET_KEY not in json.dumps(status, ensure_ascii=False)


def test_legacy_model_key_is_migrated_and_master_key_is_required(tmp_path, monkeypatch) -> None:
    from qaw.core import QawError

    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = _cfg(tmp_path)
    cfg.ensure_dirs()
    path = cfg.keys_dir / "model.key"
    path.write_text(SECRET_KEY, encoding="utf-8")
    assert load_api_key(cfg) == SECRET_KEY
    assert SECRET_KEY not in path.read_text(encoding="utf-8")
    master = cfg.keys_dir / "master.key"
    assert stat.S_IMODE(master.stat().st_mode) == 0o600
    master.unlink()
    with pytest.raises(QawError, match="主密钥"):
        load_api_key(cfg)
    assert not master.exists()


def test_key_env_takes_precedence_over_file(tmp_path, monkeypatch) -> None:
    cfg = _cfg(tmp_path)
    save_api_key(cfg, "sk-filekey9999")
    monkeypatch.setenv("QAW_MODEL_API_KEY", "sk-envkey0000")
    assert load_api_key(cfg) == "sk-envkey0000"
    assert key_status(cfg)["source"] == "env"
    assert key_status(cfg)["masked"] == "sk-****0000"


def test_key_status_unconfigured(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = _cfg(tmp_path)
    assert load_api_key(cfg) is None
    assert key_status(cfg) == {
        "configured": False,
        "source": None,
        "masked": None,
        "key_file": str(cfg.keys_dir / "model.key"),
    }


def test_save_empty_key_rejected(tmp_path) -> None:
    with pytest.raises(ValueError, match="不能为空"):
        save_api_key(_cfg(tmp_path), "   ")


def test_mask_short_key() -> None:
    assert mask_api_key("abc") == "****"
    assert mask_api_key("") == ""
    assert mask_api_key(None) == ""


def test_chat_history_file_redacts_sensitive_values(tmp_path) -> None:
    cfg = _cfg(tmp_path)
    session_id = new_session_id()
    save_session(
        cfg,
        session_id,
        [
            {"role": "user", "content": "hi"},
            {
                "role": "assistant",
                "content": "done",
                "tool_calls": [
                    {
                        "tool_name": "search_cases",
                        "arguments": {"api_key": SECRET_KEY, "project_id": "demo"},
                        "result": {"ok": True},
                    }
                ],
            },
        ],
    )
    path = cfg.data_dir / "chat" / f"{session_id}.json"
    assert path.is_file()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert SECRET_KEY not in path.read_text(encoding="utf-8")
    assert load_session(cfg, session_id)["messages"][1]["tool_calls"][0]["arguments"][
        "api_key"
    ] == "***REDACTED***"


# ---------------------------------------------------------------------------
# 会话存储与结果链接
# ---------------------------------------------------------------------------


def test_session_id_is_uuid_and_validated() -> None:
    session_id = new_session_id()
    assert len(session_id) == 32
    assert validate_session_id(session_id) == session_id
    with pytest.raises(ValueError, match="无效的会话 ID"):
        validate_session_id("../escape")
    with pytest.raises(ValueError, match="无效的会话 ID"):
        validate_session_id("")


def test_session_roundtrip_and_listing(tmp_path) -> None:
    cfg = _cfg(tmp_path)
    session_id = new_session_id()
    save_session(cfg, session_id, [{"role": "user", "content": "列出项目"}])
    assert load_session(cfg, session_id)["messages"][0]["content"] == "列出项目"
    assert load_session(cfg, "0" * 32)["messages"] == []
    sessions = list_sessions(cfg)
    assert len(sessions) == 1
    assert sessions[0]["session_id"] == session_id
    assert sessions[0]["preview"] == "列出项目"


def test_find_result_links() -> None:
    steps = [
        StepRecord(
            step=1,
            tool_name="submit_draft",
            arguments={},
            result={"ok": True, "data": {"id": "draft-1"}},
            ok=True,
        ),
        StepRecord(
            step=2,
            tool_name="run_recipe",
            arguments={},
            result={"ok": True, "data": {"id": "run-9"}},
            ok=True,
        ),
        StepRecord(
            step=3,
            tool_name="get_run_result",
            arguments={},
            result={"ok": True, "data": {"run_id": "run-9"}},
            ok=True,
        ),
    ]
    links = find_result_links(steps)
    assert {"kind": "draft", "id": "draft-1", "url": "/drafts/draft-1"} in links
    assert {"kind": "run", "id": "run-9", "url": "/runs/run-9"} in links
    assert len(links) == 2  # run-9 去重


def test_stored_to_model_messages_roundtrip() -> None:
    stored = [
        {"role": "user", "content": "列出项目"},
        {
            "role": "assistant",
            "content": "已列出",
            "tool_calls": [
                {
                    "tool_name": "list_projects",
                    "arguments": {},
                    "result": {"ok": True, "data": []},
                    "call_id": "call-1",
                }
            ],
        },
    ]
    messages = stored_to_model_messages(stored)
    assert [m["role"] for m in messages] == ["user", "assistant", "tool"]
    assert messages[1]["tool_calls"][0]["function"]["name"] == "list_projects"


# ---------------------------------------------------------------------------
# Web /chat 页面
# ---------------------------------------------------------------------------


@pytest.fixture()
def chat_client(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("QAW_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("QAW_MODEL_BASE_URL", raising=False)
    monkeypatch.delenv("QAW_MODEL_MODEL", raising=False)
    cfg = WorkbenchConfig.from_env(tmp_path / "data")
    cfg.ensure_dirs()
    app = create_app(cfg, start_worker=False)
    app.include_router(chat_routes.router)
    with TestClient(app) as test_client:
        yield test_client, cfg


def test_chat_page_200_and_unavailable_without_key(chat_client) -> None:
    test_client, _ = chat_client
    response = test_client.get("/chat")
    assert response.status_code == 200
    assert "AI 助手" in response.text
    assert "未配置模型，不可用" in response.text


def test_chat_save_key_masks_and_0600(chat_client) -> None:
    test_client, cfg = chat_client
    response = test_client.post(
        "/chat/key", data={"api_key": SECRET_KEY}, follow_redirects=False
    )
    assert response.status_code == 303
    key_file = cfg.keys_dir / "model.key"
    assert key_file.is_file()
    assert stat.S_IMODE(key_file.stat().st_mode) == 0o600
    page = test_client.get("/chat")
    assert "sk-****1234" in page.text
    assert SECRET_KEY not in page.text


def test_chat_post_without_key_shows_unavailable(chat_client) -> None:
    test_client, cfg = chat_client
    response = test_client.post(
        "/chat", data={"message": "列出项目"}, follow_redirects=False
    )
    assert response.status_code == 303
    page = test_client.get(response.headers["location"])
    assert "未配置模型，不可用" in page.text
    sessions = list_sessions(cfg)
    assert len(sessions) == 1
    messages = load_session(cfg, sessions[0]["session_id"])["messages"]
    assert messages[0]["content"] == "列出项目"
    assert "未配置模型，不可用" in messages[1]["content"]


def test_chat_post_with_fake_client(chat_client, monkeypatch) -> None:
    test_client, cfg = chat_client
    save_api_key(cfg, SECRET_KEY)
    monkeypatch.setenv("QAW_DATA_DIR", str(cfg.data_dir))
    monkeypatch.setattr(
        chat_routes,
        "build_client",
        lambda api_key, base_url=None, model=None: FakeClient(
            [
                _tool_response("list_projects"),
                ChatResponse(content="已列出 0 个项目"),
            ]
        ),
    )
    response = test_client.post(
        "/chat", data={"message": "列出项目"}, follow_redirects=False
    )
    assert response.status_code == 303
    page = test_client.get(response.headers["location"])
    assert page.status_code == 200
    assert "已列出 0 个项目" in page.text
    assert "list_projects" in page.text
    sessions = list_sessions(cfg)
    assert len(sessions) == 1
    stored = load_session(cfg, sessions[0]["session_id"])["messages"]
    assert stored[1]["tool_calls"][0]["tool_name"] == "list_projects"
    assert SECRET_KEY not in json.dumps(stored, ensure_ascii=False)


def test_chat_tools_use_app_config_instead_of_process_default(chat_client, tmp_path, monkeypatch) -> None:
    test_client, cfg = chat_client
    save_api_key(cfg, SECRET_KEY)
    monkeypatch.setenv("QAW_DATA_DIR", str(tmp_path / "unrelated"))
    from qaw.core.project_service import register_project
    from qaw.db import connect

    conn = connect(cfg.db_path)
    try:
        register_project(conn, str(Path(__file__).parent / "fixtures" / "sample_repo"))
    finally:
        conn.close()
    monkeypatch.setattr(chat_routes, "build_client", lambda *args, **kwargs: FakeClient([
        _tool_response("list_projects"), ChatResponse(content="已查询"),
    ]))
    response = test_client.post("/chat", data={"message": "列出项目"})
    assert response.status_code == 200
    session = list_sessions(cfg)[0]
    stored = load_session(cfg, session["session_id"])["messages"]
    projects = stored[1]["tool_calls"][0]["result"]["data"]
    assert [project["id"] for project in projects] == ["sample-shop"]


def test_chat_rejects_invalid_session_id(chat_client) -> None:
    test_client, _cfg = chat_client
    response = test_client.post("/chat", data={"message": "你好", "session_id": "../escape"})
    assert response.status_code == 400
    assert "会话 ID" in response.text


def test_chat_result_dataclass_helpers() -> None:
    result = ChatResult(reply="hi", stopped_reason=None)
    assert result.interrupted is False
    assert result.to_message()["content"] == "hi"
    assert ChatResult(reply="x", stopped_reason="max_steps").interrupted is True
