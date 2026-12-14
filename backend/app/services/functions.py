"""内置函数注册表（§4.3）：{source: func, func: random_phone, args: {...}}。

pick_account 需要执行上下文（环境账号池），由执行引擎注入 ctx 后调用；
简单版进程内租约（同一账号同时只租给一次执行），正式租约表/TTL/等待留 M5。
"""
import hashlib
import random
import threading
import uuid as _uuid
from datetime import date, datetime, timedelta

_leases: dict[tuple, int] = {}  # (environment_id, pool, account_key) -> execution_id
_lease_lock = threading.Lock()


def _id_card_check(body17: str) -> str:
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    codes = "10X98765432"
    return codes[sum(int(d) * w for d, w in zip(body17, weights)) % 11]


def random_phone(prefix: str = "") -> str:
    head = prefix or random.choice(["130", "131", "135", "136", "137", "138", "139",
                                     "150", "151", "158", "159", "186", "188", "189"])
    return head + "".join(random.choices("0123456789", k=11 - len(head)))


def random_id_card(birth: str = "19900101", area: str = "420106") -> str:
    body = f"{area}{birth}{random.randint(100, 999)}"
    return body + _id_card_check(body)


def random_bank_card(prefix: str = "622202") -> str:
    body = prefix + "".join(random.choices("0123456789", k=15 - len(prefix)))
    total = 0
    for i, ch in enumerate(reversed(body)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return body + str((10 - total % 10) % 10)


def random_string(length: int = 8, prefix: str = "") -> str:
    return prefix + "".join(random.choices("abcdefghijklmnopqrstuvwxyz0123456789", k=int(length)))


def random_int(min: int = 1, max: int = 100) -> int:
    return random.randint(int(min), int(max))


def uuid() -> str:
    return str(_uuid.uuid4())


def timestamp() -> int:
    return int(datetime.now().timestamp())


def timestamp_ms() -> int:
    return int(datetime.now().timestamp() * 1000)


def today(format: str = "%Y%m%d") -> str:
    return date.today().strftime(format)


def now(format: str = "%Y-%m-%d %H:%M:%S") -> str:
    return datetime.now().strftime(format)


def date_offset(days: int = 0, format: str = "%Y%m%d") -> str:
    return (date.today() + timedelta(days=int(days))).strftime(format)


def next_trading_day(offset: int = 1, format: str = "%Y%m%d") -> str:
    """简单版交易日：跳过周末（节假日由项目自定义函数提供，M5）。"""
    d, left = date.today(), int(offset)
    step = 1 if left >= 0 else -1
    while left:
        d += timedelta(days=step)
        if d.weekday() < 5:
            left -= step
    return d.strftime(format)


def md5(text: str = "") -> str:
    return hashlib.md5(str(text).encode()).hexdigest()


def sha256(text: str = "") -> str:
    return hashlib.sha256(str(text).encode()).hexdigest()


def pick_account(ctx: dict, pool: str = "funded", field: str = ""):
    """从环境账号池取账号：同一执行内同池返回同一账号，跨执行简单租约防串号。"""
    pools = ctx.get("account_pool") or {}
    accounts = pools.get(pool)
    if not accounts:
        raise ValueError(f"账号池 {pool} 为空或未配置（环境 account_pool）")
    picked = ctx.setdefault("picked_accounts", {})
    if pool not in picked:
        env_id, exec_id = ctx.get("environment_id"), ctx.get("execution_id")
        chosen = None
        with _lease_lock:
            for acc in accounts:
                key = _account_key(acc)
                holder = _leases.get((env_id, pool, key))
                if holder in (None, exec_id):
                    _leases[(env_id, pool, key)] = exec_id
                    chosen = acc
                    break
        if chosen is None:
            raise ValueError(f"账号池 {pool} 全部被占用，环境资源不足")
        picked[pool] = chosen
        ctx.setdefault("leased", []).append((env_id, pool, _account_key(chosen)))
    acc = picked[pool]
    if isinstance(acc, dict):
        if field:
            if field not in acc:
                raise ValueError(f"账号池 {pool} 账号没有字段 {field}")
            return acc[field]
        for k in ("cust_id", "account", "id", "value", "username"):
            if k in acc:
                return acc[k]
        raise ValueError(f"账号池 {pool} 账号对象缺少 cust_id/account/id 字段")
    return acc


def _account_key(acc) -> str:
    if isinstance(acc, dict):
        for k in ("cust_id", "account", "id", "value", "username"):
            if k in acc:
                return str(acc[k])
        return str(sorted(acc.items()))
    return str(acc)


def release_leases(ctx: dict):
    with _lease_lock:
        for key in ctx.get("leased") or []:
            if _leases.get(key) == ctx.get("execution_id"):
                _leases.pop(key, None)


# name -> (函数, 说明, args 示例)；pick_account 特殊处理，不在普通表里
_REGISTRY = {
    "random_phone": (random_phone, "随机手机号", {"prefix": "138"}),
    "random_id_card": (random_id_card, "随机身份证号（校验位正确）", {"birth": "19900101"}),
    "random_bank_card": (random_bank_card, "随机银行卡号（Luhn 校验位正确）", {}),
    "random_string": (random_string, "随机字符串", {"length": 8, "prefix": ""}),
    "random_int": (random_int, "随机整数", {"min": 1, "max": 100}),
    "uuid": (uuid, "UUID", {}),
    "timestamp": (timestamp, "当前时间戳（秒）", {}),
    "timestamp_ms": (timestamp_ms, "当前时间戳（毫秒）", {}),
    "today": (today, "今天日期", {"format": "%Y%m%d"}),
    "now": (now, "当前时间", {"format": "%Y-%m-%d %H:%M:%S"}),
    "date_offset": (date_offset, "日期偏移", {"days": 1, "format": "%Y%m%d"}),
    "next_trading_day": (next_trading_day, "下一交易日（简单版跳周末）", {"offset": 1}),
    "md5": (md5, "MD5 签名", {"text": ""}),
    "sha256": (sha256, "SHA256 签名", {"text": ""}),
    "pick_account": (None, "从环境账号池取账号（简单版租约，正式租约留 M5）",
                     {"pool": "funded", "field": "cust_id"}),
}


def list_functions() -> list[dict]:
    return [{"name": name, "description": desc, "args": args, "source": "builtin"}
            for name, (_fn, desc, args) in _REGISTRY.items()]


def call_function(name: str, args: dict | None, ctx: dict):
    args = dict(args or {})
    if name == "pick_account":
        return pick_account(ctx, **args)
    entry = _REGISTRY.get(name)
    if not entry or entry[0] is None:
        raise ValueError(f"内置函数 {name} 不存在（可用: {', '.join(_REGISTRY)}）")
    return entry[0](**args)
