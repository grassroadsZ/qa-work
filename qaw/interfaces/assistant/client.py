"""OpenAI 兼容模型客户端（httpx，单请求超时 60s）。

只做协议层：POST ``{base_url}/chat/completions``，解析
``choices[0].message`` 的文本与 ``tool_calls``。Key 只出现在
``Authorization`` 请求头里，永不进返回值、日志与异常信息。
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any

import httpx

from qaw.core.redact import redact_text

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"

#: 单请求超时（秒），硬性要求 60s。
REQUEST_TIMEOUT_SECONDS = 60.0


def default_base_url() -> str:
    return os.environ.get("QAW_MODEL_BASE_URL", DEFAULT_BASE_URL).strip() or DEFAULT_BASE_URL


def default_model() -> str:
    return os.environ.get("QAW_MODEL_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


class ModelClientError(Exception):
    """模型调用失败（超时、HTTP 错误、响应解析失败等），消息为中文且不含 Key。"""


@dataclass
class ChatResponse:
    """一次模型调用的解析结果（不含任何凭证）。"""

    content: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)


class OpenAICompatibleClient:
    """OpenAI 兼容 Chat Completions 客户端。

    ``transport`` 仅供测试注入 ``httpx.MockTransport``；生产不传。
    """

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not (api_key or "").strip():
            raise ValueError("调用模型需要先配置模型 Key")
        self._api_key = api_key.strip()
        self.base_url = (base_url or default_base_url()).rstrip("/")
        self.model = (model or default_model()).strip()
        self.timeout = httpx.Timeout(timeout)
        # 不继承进程代理环境变量：沙箱 no_proxy 含 httpx 无法解析的
        # IPv6 写法时默认 Client() 会直接崩溃；模型直连不需要它。
        self._client = httpx.Client(timeout=self.timeout, transport=transport, trust_env=False)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> ChatResponse:
        """发送一次 Chat Completions 请求并解析文本 / tool_calls。"""
        payload: dict[str, Any] = {"model": self.model, "messages": messages}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        try:
            response = self._client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            logger.warning("模型请求超时（%s 秒）", REQUEST_TIMEOUT_SECONDS)
            raise ModelClientError(
                f"模型请求超时（{REQUEST_TIMEOUT_SECONDS:.0f} 秒），请稍后重试或检查模型服务"
            ) from exc
        except httpx.HTTPStatusError as exc:
            logger.warning("模型请求失败：HTTP %s", exc.response.status_code)
            raise ModelClientError(
                f"模型请求失败：HTTP {exc.response.status_code}，请检查 base_url / 模型名 / Key 是否正确"
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning("模型请求失败：%s", type(exc).__name__)
            raise ModelClientError(f"模型请求失败：{redact_text(str(exc)) or '网络错误'}") from exc
        try:
            body = response.json()
            message = body["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelClientError("模型返回无法解析，请检查 base_url 是否为 OpenAI 兼容服务") from exc
        tool_calls: list[dict[str, Any]] = []
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            raw_args = function.get("arguments") or "{}"
            argument_error = ""
            try:
                arguments = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except json.JSONDecodeError:
                arguments = {}
                argument_error = "工具参数必须为合法 JSON 对象"
            if not isinstance(arguments, dict):
                arguments = {}
                argument_error = "工具参数必须为合法 JSON 对象"
            tool_calls.append(
                {
                    "id": str(call.get("id") or ""),
                    "name": str(function.get("name") or ""),
                    "arguments": arguments,
                    "argument_error": argument_error,
                }
            )
        content = message.get("content")
        if content is not None and not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False, default=str)
        return ChatResponse(content=content, tool_calls=tool_calls)

    def close(self) -> None:
        self._client.close()
