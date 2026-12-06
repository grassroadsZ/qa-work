"""统一日志与响应脱敏工具（所有泳道共用）。"""

from __future__ import annotations

import re
from typing import Any

REDACTED = "***REDACTED***"

SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "token",
        "access_token",
        "refresh_token",
        "password",
        "passwd",
        "secret",
        "api_key",
        "apikey",
        "cookie",
        "set-cookie",
        "private_key",
    }
)

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_DB_URL_PWD_RE = re.compile(r"([a-zA-Z0-9+.-]+://[^:\s/@]+:)([^@\s/]+)(@)")


def redact_text(text: str) -> str:
    """对纯文本日志中的 Bearer Token、JWT 与数据库连接密码脱敏。"""
    if not text:
        return text
    masked = _BEARER_RE.sub(rf"\1{REDACTED}", text)
    masked = _JWT_RE.sub(REDACTED, masked)
    masked = _DB_URL_PWD_RE.sub(rf"\1{REDACTED}\3", masked)
    return masked


def redact_dict(data: Any) -> Any:
    """递归对字典/列表中的敏感键与敏感文本值脱敏。"""
    if isinstance(data, dict):
        result: dict[str, Any] = {}
        for key, value in data.items():
            if str(key).strip().lower() in SENSITIVE_KEYS:
                result[key] = REDACTED
            else:
                result[key] = redact_dict(value)
        return result
    if isinstance(data, list):
        return [redact_dict(item) for item in data]
    if isinstance(data, str):
        return redact_text(data)
    return data
