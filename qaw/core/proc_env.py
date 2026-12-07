"""派生子进程用的环境变量处理。

工作台派生的子进程（pytest 用例、Recipe 脚本、门禁试跑）默认继承工作台
进程的环境变量。某些环境（如本沙箱）的 ``NO_PROXY``/``no_proxy`` 里含有
httpx 无法解析的方括号 IPv6 写法（如 ``[::1]``），httpx 在解析代理配置时
会直接抛 ``InvalidURL: Invalid port``，导致任何用 httpx 发请求的用例
在工作台里跑就失败——而同样的用例在代理配置干净的终端里能正常跑。

这里只做最小清理：去掉 ``NO_PROXY``/``no_proxy`` 中以 ``[`` 开头的
方括号条目，其余代理配置原样保留，外部请求仍走代理。
"""

from __future__ import annotations

import os

_NO_PROXY_KEYS = ("NO_PROXY", "no_proxy")


def _clean_no_proxy(value: str) -> str:
    parts = [part.strip() for part in value.split(",")]
    kept = [part for part in parts if part and not part.startswith("[")]
    return ",".join(kept)


def sanitized_child_env() -> dict[str, str]:
    """返回给子进程用的环境变量：复制当前环境并清理代理例外名单。"""
    env = dict(os.environ)
    for key in _NO_PROXY_KEYS:
        if key in env:
            env[key] = _clean_no_proxy(env[key])
    return env
