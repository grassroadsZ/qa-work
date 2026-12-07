"""SSRF 白名单校验：请求目标 URL 只允许公网 http/https。

生成接口测试工程与平台执行前各校验一次请求目标，防止外部 agent
生成的用例把内网地址打出去。

拒绝规则（显式拒绝列表，不用 ``ipaddress.is_private`` / ``is_global``
做判断——本沙箱里公开 Swagger Petstore 解析到的 198.18.191.74
属于基准测试段 ``198.18.0.0/15``，``is_private`` 会误判为私网）：
- 只允许 http/https；
- 拒绝未指定地址、回环地址、RFC1918 私网、链路本地地址
  （含云元数据地址 169.254.169.254）、CGNAT 共享段、文档段、
  组播与保留地址；
- URL 里不允许携带用户名/密码；
- 主机名须能解析，解析出的全部 IP 都要过拒绝列表（防 DNS 指向内网）。

本地调试放行 localhost / 127.0.0.1 须显式开启，二选一：
- 调用时传 ``allow_localhost=True``；
- 或设置环境变量 ``QAW_ALLOW_LOCALHOST=1``（``true`` / ``yes`` / ``on``
  同效）。
默认不放行回环地址，且不写死放行任何生产内网地址。
"""

from __future__ import annotations

import ipaddress
import os
import socket
from urllib.parse import urlsplit

from qaw.core.errors import VALIDATION_ERROR, QawError

ALLOW_LOCALHOST_ENV = "QAW_ALLOW_LOCALHOST"

# 显式拒绝的地址段（IPv4 / IPv6 各自列出；198.18.0.0/15 基准测试段
# 不在其中，公开服务在本沙箱的出口解析到该段时仍可放行）。
_BLOCKED_NETWORKS: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (
    ipaddress.ip_network("0.0.0.0/8"),  # 未指定 / 本网络
    ipaddress.ip_network("10.0.0.0/8"),  # RFC1918 私网
    ipaddress.ip_network("100.64.0.0/10"),  # CGNAT 共享段
    ipaddress.ip_network("127.0.0.0/8"),  # 回环
    ipaddress.ip_network("169.254.0.0/16"),  # 链路本地（含云元数据 169.254.169.254）
    ipaddress.ip_network("172.16.0.0/12"),  # RFC1918 私网
    ipaddress.ip_network("192.0.0.0/24"),  # IETF 协议分配
    ipaddress.ip_network("192.0.2.0/24"),  # 文档段 TEST-NET-1
    ipaddress.ip_network("192.168.0.0/16"),  # RFC1918 私网
    ipaddress.ip_network("198.51.100.0/24"),  # 文档段 TEST-NET-2
    ipaddress.ip_network("203.0.113.0/24"),  # 文档段 TEST-NET-3
    ipaddress.ip_network("224.0.0.0/4"),  # 组播
    ipaddress.ip_network("240.0.0.0/4"),  # 保留地址
    ipaddress.ip_network("::/128"),  # 未指定
    ipaddress.ip_network("::1/128"),  # 回环
    ipaddress.ip_network("64:ff9b:1::/48"),  # 本地用 NAT64 前缀
    ipaddress.ip_network("100::/64"),  # 丢弃段
    ipaddress.ip_network("2001:db8::/32"),  # 文档段
    ipaddress.ip_network("fc00::/7"),  # 唯一本地地址
    ipaddress.ip_network("fe80::/10"),  # 链路本地
    ipaddress.ip_network("ff00::/8"),  # 组播
)
_LOOPBACK_NETWORKS: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
)


def allow_localhost_enabled() -> bool:
    """环境变量 ``QAW_ALLOW_LOCALHOST`` 是否显式开启了本地调试放行。"""
    return os.environ.get(ALLOW_LOCALHOST_ENV, "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _is_loopback(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return any(ip in network for network in _LOOPBACK_NETWORKS)


def _blocked_reason(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str | None:
    """返回 IP 被拒绝的原因，未被拒绝时返回 None。"""
    if _is_loopback(ip):
        return "回环地址"
    for network in _BLOCKED_NETWORKS:
        if ip.version == network.version and ip in network:
            if network.compressed == "169.254.0.0/16":
                return "链路本地地址（云元数据地址段）"
            if network.compressed in {"10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"}:
                return "私网地址"
            if network.compressed == "0.0.0.0/8":
                return "未指定地址"
            if network.compressed in {"224.0.0.0/4", "ff00::/8"}:
                return "组播地址"
            if network.compressed in {"240.0.0.0/4"}:
                return "保留地址"
            return f"受限地址段 {network.compressed}"
    return None


def _reject(url: str, reason: str) -> QawError:
    return QawError(
        VALIDATION_ERROR,
        f"请求目标被 SSRF 白名单拒绝: {url}（{reason}），"
        "只允许访问公网 http/https 地址；本地调试请显式设置 "
        f"{ALLOW_LOCALHOST_ENV}=1",
        {"url": url},
    )


def _resolve_host(hostname: str, port: int) -> list[str]:
    try:
        infos = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError) as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"请求目标主机名无法解析: {hostname}（{exc}），已拒绝访问",
            {"url": hostname},
        ) from exc
    addresses: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0] not in addresses:
            addresses.append(str(sockaddr[0]))
    return addresses


def check_request_url(url: str, *, allow_localhost: bool | None = None) -> str:
    """校验单个请求目标 URL，通过时原样返回（去首尾空白），否则抛中文错。

    ``allow_localhost`` 不传时读环境变量 ``QAW_ALLOW_LOCALHOST``；
    显式传参优先于环境变量。
    """
    raw = (url or "").strip()
    if not raw:
        raise QawError(VALIDATION_ERROR, "请求目标 URL 不能为空", {"url": raw})
    if allow_localhost is None:
        allow_localhost = allow_localhost_enabled()
    try:
        parts = urlsplit(raw)
    except ValueError as exc:
        raise QawError(
            VALIDATION_ERROR, f"请求目标 URL 格式不正确: {raw}（{exc}）", {"url": raw}
        ) from exc
    if parts.scheme.lower() not in {"http", "https"}:
        raise _reject(raw, f"只允许 http/https 协议，实际为 {parts.scheme or '（无协议）'}")
    if parts.username or parts.password:
        raise _reject(raw, "URL 中不允许携带用户名/密码")
    hostname = (parts.hostname or "").strip().rstrip(".").lower()
    if not hostname:
        raise _reject(raw, "缺少主机名")
    port = parts.port or (443 if parts.scheme.lower() == "https" else 80)

    if hostname == "localhost" or hostname.endswith(".localhost"):
        if not allow_localhost:
            raise _reject(raw, "回环地址 localhost 未显式放行")
        return raw

    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        literal = None
    if literal is not None:
        if _is_loopback(literal):
            if not allow_localhost:
                raise _reject(raw, "回环地址未显式放行")
            return raw
        reason = _blocked_reason(literal)
        if reason is not None:
            raise _reject(raw, f"{reason} {literal}")
        return raw

    addresses = _resolve_host(hostname, port)
    if not addresses:
        raise QawError(
            VALIDATION_ERROR,
            f"请求目标主机名无法解析: {hostname}，已拒绝访问",
            {"url": raw},
        )
    for address in addresses:
        try:
            resolved = ipaddress.ip_address(address)
        except ValueError:
            raise _reject(raw, f"解析出非法 IP 地址 {address}") from None
        if _is_loopback(resolved):
            if not allow_localhost:
                raise _reject(raw, f"主机名解析到回环地址 {resolved}，未显式放行")
            continue
        reason = _blocked_reason(resolved)
        if reason is not None:
            raise _reject(raw, f"主机名解析到{reason} {resolved}")
    return raw


def check_request_urls(
    urls: list[str], *, allow_localhost: bool | None = None
) -> list[str]:
    """逐个校验一批请求目标 URL，全部通过时返回原列表，否则抛中文错。"""
    return [check_request_url(url, allow_localhost=allow_localhost) for url in urls]


__all__ = [
    "ALLOW_LOCALHOST_ENV",
    "allow_localhost_enabled",
    "check_request_url",
    "check_request_urls",
]
