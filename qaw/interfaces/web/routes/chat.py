"""AI 助手对话页面（/chat）：发送消息、选模型、展示 Tool Calling 明细。

薄调用层：对话循环在 ``qaw/interfaces/assistant/service.py``，Key 存取在
``key_store.py``，聊天记录落盘在 ``store.py``；路由只做表单解析、
会话落盘与页面跳转。Key 明文永不进日志与页面，只显示掩码。
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from qaw.config import WorkbenchConfig
from qaw.core import VALIDATION_ERROR, QawError
from qaw.interfaces.assistant import (
    OpenAICompatibleClient,
    default_base_url,
    default_model,
    key_status,
    list_sessions,
    load_api_key,
    load_session,
    new_session_id,
    run_chat,
    save_api_key,
    stored_to_model_messages,
    validate_session_id,
)
from qaw.interfaces.assistant.service import NO_API_KEY_MESSAGE
from qaw.interfaces.assistant.store import append_message
from qaw.interfaces.assistant.tool_registry import list_tool_definitions
from qaw.interfaces.web.common import DbConn, render_page, resolve_project

router = APIRouter(prefix="/chat", tags=["chat"])

#: 模型客户端构造入口（测试可 monkeypatch 为 Fake 客户端）。
build_client = OpenAICompatibleClient


def _config(request: Request) -> WorkbenchConfig:
    return request.app.state.config


@router.get("", response_class=HTMLResponse)
def chat_page(
    request: Request,
    conn: DbConn,
    session_id: str = "",
    key_saved: int = 0,
) -> HTMLResponse:
    cfg = _config(request)
    current_session_id = (session_id or "").strip()
    session = None
    if current_session_id:
        try:
            session = load_session(cfg, current_session_id)
        except ValueError:
            current_session_id = ""
    return render_page(
        request,
        conn,
        "chat.html",
        current_project=resolve_project(conn, request),
        key_status=key_status(cfg),
        sessions=list_sessions(cfg),
        session=session,
        session_id=current_session_id,
        base_url=default_base_url(),
        model=default_model(),
        tools=list_tool_definitions(),
        key_saved=key_saved,
    )


@router.post("", response_class=HTMLResponse)
async def send_message(request: Request) -> RedirectResponse:
    cfg = _config(request)
    form = await request.form()
    message = str(form.get("message") or "").strip()
    session_id = str(form.get("session_id") or "").strip() or new_session_id()
    try:
        validate_session_id(session_id)
    except ValueError as exc:
        raise QawError(VALIDATION_ERROR, "无效的会话 ID，请从助手页面新建会话") from exc
    base_url = str(form.get("base_url") or "").strip() or default_base_url()
    model = str(form.get("model") or "").strip() or default_model()
    if not message:
        return RedirectResponse(f"/chat?session_id={session_id}", status_code=303)
    append_message(cfg, session_id, {"role": "user", "content": message})
    api_key = load_api_key(cfg)
    if api_key is None:
        append_message(
            cfg,
            session_id,
            {"role": "assistant", "content": NO_API_KEY_MESSAGE, "tool_calls": []},
        )
        return RedirectResponse(f"/chat?session_id={session_id}", status_code=303)
    session = load_session(cfg, session_id)
    history = stored_to_model_messages(session.get("messages") or [])
    # 历史里最后一条就是刚追加的用户消息，run_chat 会自己再加一次，去掉它。
    if history and history[-1].get("role") == "user":
        history = history[:-1]
    client = build_client(api_key, base_url=base_url, model=model)
    try:
        result = await run_in_threadpool(run_chat, client, message, history=history, config=cfg)
    finally:
        close = getattr(client, "close", None)
        if callable(close):
            close()
    append_message(cfg, session_id, result.to_message())
    return RedirectResponse(f"/chat?session_id={session_id}", status_code=303)


@router.post("/key")
async def save_key(request: Request) -> RedirectResponse:
    cfg = _config(request)
    form = await request.form()
    api_key = str(form.get("api_key") or "").strip()
    if api_key:
        # 只写 instance/keys/ 下文件（0600），明文不记录、不回显。
        save_api_key(cfg, api_key)
        return RedirectResponse("/chat?key_saved=1", status_code=303)
    return RedirectResponse("/chat", status_code=303)
