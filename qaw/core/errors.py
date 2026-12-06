"""统一业务异常与错误码定义。"""

from __future__ import annotations

from typing import Any

NOT_FOUND = "NOT_FOUND"
VALIDATION_ERROR = "VALIDATION_ERROR"
ENV_FORBIDDEN = "ENV_FORBIDDEN"
GATE_FAILED = "GATE_FAILED"
LOCK_BUSY = "LOCK_BUSY"
ADAPTER_ERROR = "ADAPTER_ERROR"


class QawError(Exception):
    """工作台统一业务异常，所有接口层将其转换为可读中文错误，禁止泄漏原始堆栈。"""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }
