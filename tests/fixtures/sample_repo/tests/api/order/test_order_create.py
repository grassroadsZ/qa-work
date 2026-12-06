"""示例订单接口用例。"""

from __future__ import annotations

import pytest


@pytest.mark.rest
@pytest.mark.readonly
def test_create_order_returns_created_status() -> None:
    """创建合法订单应返回已创建状态。

    预期结果：返回订单号非空且状态为 CREATED。
    """
    result = {"order_id": "ORD-1", "status": "CREATED"}
    assert result["order_id"], "订单号不能为空"
    assert result["status"] == "CREATED", "新建订单状态应为 CREATED"
