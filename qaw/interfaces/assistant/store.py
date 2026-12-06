"""聊天记录落盘：instance/chat/ 下按会话存 JSON 文件，不建表。

会话 ID 为 uuid；每条消息含 role / content / tool_calls（脱敏后）。
文件权限 0600，目录随 ``WorkbenchConfig.ensure_dirs`` 之外按需创建。
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from qaw.config import WorkbenchConfig
from qaw.core.redact import redact_dict

_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def chat_dir(config: WorkbenchConfig) -> Path:
    """聊天记录目录：instance/chat/。"""
    return config.data_dir / "chat"


def new_session_id() -> str:
    """生成会话 ID（uuid hex）。"""
    return uuid.uuid4().hex


def validate_session_id(session_id: str) -> str:
    """校验会话 ID，只允许安全字符，防路径穿越。"""
    value = (session_id or "").strip()
    if not _SESSION_ID_RE.match(value):
        raise ValueError(f"无效的会话 ID：{session_id!r}")
    return value


def session_path(config: WorkbenchConfig, session_id: str) -> Path:
    return chat_dir(config) / f"{validate_session_id(session_id)}.json"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def load_session(config: WorkbenchConfig, session_id: str) -> dict[str, Any]:
    """读会话；不存在返回空会话骨架（不抛异常）。"""
    path = session_path(config, session_id)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {
            "session_id": validate_session_id(session_id),
            "messages": [],
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
    if not isinstance(data, dict):
        return {
            "session_id": validate_session_id(session_id),
            "messages": [],
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
    data.setdefault("session_id", validate_session_id(session_id))
    data.setdefault("messages", [])
    data.setdefault("created_at", _now_iso())
    data.setdefault("updated_at", _now_iso())
    return data


def save_session(
    config: WorkbenchConfig,
    session_id: str,
    messages: list[dict[str, Any]],
) -> Path:
    """保存会话消息（写入前一律脱敏），文件权限 0600。"""
    directory = chat_dir(config)
    directory.mkdir(parents=True, exist_ok=True)
    existing = load_session(config, session_id)
    payload = {
        "session_id": validate_session_id(session_id),
        "messages": redact_dict(messages),
        "created_at": existing.get("created_at") or _now_iso(),
        "updated_at": _now_iso(),
    }
    path = session_path(config, session_id)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def append_message(
    config: WorkbenchConfig,
    session_id: str,
    message: dict[str, Any],
) -> Path:
    """向会话追加一条消息并落盘（追加内容先脱敏）。"""
    session = load_session(config, session_id)
    messages = list(session.get("messages") or [])
    messages.append(redact_dict(message))
    return save_session(config, session_id, messages)


def list_sessions(config: WorkbenchConfig) -> list[dict[str, Any]]:
    """列出已有会话（ID、首条用户消息预览、消息数、更新时间，按更新倒序）。"""
    directory = chat_dir(config)
    if not directory.is_dir():
        return []
    sessions: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        messages = data.get("messages") or []
        preview = ""
        for item in messages:
            if isinstance(item, dict) and item.get("role") == "user":
                preview = str(item.get("content") or "")[:60]
                break
        sessions.append(
            {
                "session_id": str(data.get("session_id") or path.stem),
                "preview": preview,
                "message_count": len(messages),
                "updated_at": str(data.get("updated_at") or ""),
            }
        )
    sessions.sort(key=lambda item: item["updated_at"], reverse=True)
    return sessions
