"""受控 HTTP 客户端与断言辅助。"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any, Self

import httpx

from qaw.core.redact import redact_text

logger = logging.getLogger("qaw.http")


def _preview(value: str, limit: int = 1000) -> str:
    redacted = redact_text(value)
    return redacted if len(redacted) <= limit else f"{redacted[:limit]}..."


class HttpClient:
    """带脱敏交换日志的极简 httpx 客户端。"""

    def __init__(
        self,
        base_url: str = "",
        *,
        headers: Mapping[str, str] | None = None,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
        follow_redirects: bool = True,
    ) -> None:
        self.last_request_preview = ""
        self.last_response_preview = ""
        self._client = httpx.Client(
            base_url=base_url,
            headers=dict(headers or {}),
            timeout=timeout,
            transport=transport,
            follow_redirects=follow_redirects,
        )

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """发送一次 HTTP 请求并记录脱敏后的请求/响应预览。"""
        response = self._client.request(method, url, **kwargs)
        request_body = response.request.content.decode("utf-8", errors="replace")
        self.last_request_preview = _preview(request_body)
        self.last_response_preview = _preview(response.text)
        logger.debug(
            "HTTP %s %s -> %s request=%s response=%s",
            method.upper(),
            redact_text(str(response.request.url)),
            response.status_code,
            self.last_request_preview,
            self.last_response_preview,
        )
        return response

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def put(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("PUT", url, **kwargs)

    def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("DELETE", url, **kwargs)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()


def assert_status(
    response: httpx.Response,
    expected: int | Iterable[int] = 200,
    message: str = "",
) -> httpx.Response:
    """断言响应状态码命中预期值，失败信息包含脱敏响应预览。"""
    expected_codes = {expected} if isinstance(expected, int) else set(expected)
    if response.status_code in expected_codes:
        return response
    codes = ", ".join(str(code) for code in sorted(expected_codes))
    prefix = f"{message}；" if message else ""
    actual = _preview(response.text)
    raise AssertionError(
        f"{prefix}HTTP 状态码应为 [{codes}]，实际 {response.status_code}，响应: {actual}"
    )


def assert_success(response: httpx.Response, message: str = "") -> httpx.Response:
    """断言响应状态码为 2xx。"""
    if 200 <= response.status_code < 300:
        return response
    prefix = f"{message}；" if message else ""
    raise AssertionError(
        f"{prefix}HTTP 请求失败，状态码 {response.status_code}，响应: {_preview(response.text)}"
    )


def _contains(actual: Any, expected: Any) -> bool:
    if isinstance(expected, Mapping):
        return isinstance(actual, Mapping) and all(
            key in actual and _contains(actual[key], value)
            for key, value in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) >= len(expected)
            and all(_contains(item, wanted) for item, wanted in zip(actual, expected))
        )
    return actual == expected


def assert_json_contains(
    response: httpx.Response,
    expected: Any,
    message: str = "",
) -> httpx.Response:
    """断言响应的 JSON 内容包含预期子结构。"""
    try:
        actual = response.json()
    except ValueError as exc:
        raise AssertionError(f"响应不是合法 JSON: {_preview(response.text)}") from exc
    if _contains(actual, expected):
        return response
    prefix = f"{message}；" if message else ""
    raise AssertionError(
        f"{prefix}响应 JSON 未包含预期内容，实际: {_preview(response.text)}"
    )
