"""有界条件轮询。"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def wait_until(
    fn: Callable[[], T],
    *,
    timeout: float = 10.0,
    interval: float = 0.1,
    accept: Callable[[T], bool] | None = None,
    retry_exceptions: tuple[type[BaseException], ...] = (),
) -> T:
    """在超时边界内轮询函数结果，满足接受条件后立即返回。"""
    if timeout < 0:
        raise ValueError("timeout 不能小于 0")
    if interval <= 0:
        raise ValueError("interval 必须大于 0")
    accepts = accept or bool
    deadline = time.monotonic() + timeout
    last_result: T | None = None
    last_exception: BaseException | None = None
    while True:
        try:
            result = fn()
        except retry_exceptions as exc:
            last_exception = exc
        else:
            last_result = result
            if accepts(result):
                return result
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(interval, remaining))
    if last_exception is not None:
        raise TimeoutError(f"等待超时，最后一次异常: {last_exception}") from last_exception
    raise TimeoutError(f"等待超时，最后一次结果未满足条件: {last_result!r}")
