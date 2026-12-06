"""示例订单业务 Service（供能力目录扫描验证）。"""

from __future__ import annotations


class OrderService:
    """订单核心业务封装。"""

    def create_order(self, sku_id: str, amount: float) -> dict[str, object]:
        """创建普通订单并返回订单详情。"""
        return {"order_id": "ORD-1", "sku_id": sku_id, "amount": amount, "status": "CREATED"}

    def recharge_with_fallback(
        self,
        amount: float,
        channel_order: list[str] | None = None,
    ) -> dict[str, object]:
        """造数前置容错：按渠道顺序尝试充值，主渠道不可用时降级到备选渠道。"""
        channels = channel_order or ["vx", "zfb"]
        return {"amount": amount, "actual_channel": channels[0], "status": "PAID"}
