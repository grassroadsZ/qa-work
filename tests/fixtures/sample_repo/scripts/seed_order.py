"""示例造数脚本：最后一行输出 JSON 供工作台提取字段。"""

from __future__ import annotations

import json
import sys


def main() -> None:
    amount = float(sys.argv[1]) if len(sys.argv) > 1 else 100.0
    print(f"[seed] preparing order with amount={amount}")
    print(json.dumps({"order_id": "ORD-20261206-0001", "amount": amount, "actual_channel": "vx"}))


if __name__ == "__main__":
    main()
