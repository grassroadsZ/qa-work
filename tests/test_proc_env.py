"""子进程代理环境清理（qaw/core/proc_env.py）的测试。

背景：沙箱的 NO_PROXY 含 httpx 无法解析的方括号 IPv6 条目（如 [::1]），
httpx 解析代理配置时会抛 InvalidURL，导致用 httpx 的用例在工作台里跑
就失败。清理后方括号条目应被去掉，其余代理配置原样保留。
"""

from __future__ import annotations

import os
import sys

from qaw.adapters.generic_pytest import _run_process
from qaw.core.proc_env import _clean_no_proxy, sanitized_child_env


def test_clean_no_proxy_drops_bracketed_ipv6_entries():
    raw = "localhost,127.0.0.1,::1,[::1],198.19.0.1,[fd8b:4f84:7d32:99::1]"
    assert _clean_no_proxy(raw) == "localhost,127.0.0.1,::1,198.19.0.1"


def test_clean_no_proxy_keeps_plain_entries_and_order():
    assert _clean_no_proxy("localhost, example.com ,10.0.0.1") == "localhost,example.com,10.0.0.1"


def test_clean_no_proxy_empty_or_all_bracketed():
    assert _clean_no_proxy("") == ""
    assert _clean_no_proxy("[::1],[fd8b::1]") == ""


def test_sanitized_child_env_cleans_both_casings(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "localhost,[::1],example.com")
    monkeypatch.setenv("no_proxy", "[::1],127.0.0.1")
    env = sanitized_child_env()
    assert env["NO_PROXY"] == "localhost,example.com"
    assert env["no_proxy"] == "127.0.0.1"
    # 其余代理变量原样保留，外部请求仍走代理
    if "HTTP_PROXY" in os.environ:
        assert env["HTTP_PROXY"] == os.environ["HTTP_PROXY"]


def test_sanitized_child_env_missing_keys_ok(monkeypatch):
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    env = sanitized_child_env()
    assert "NO_PROXY" not in env
    assert "no_proxy" not in env


def test_run_process_passes_sanitized_env(monkeypatch, tmp_path):
    """适配器派生的子进程看到的 NO_PROXY 里不应再有方括号条目。"""
    monkeypatch.setenv("NO_PROXY", "localhost,[::1]")
    monkeypatch.setenv("no_proxy", "localhost,[::1]")
    code = "import os; print(os.environ.get('NO_PROXY', ''))"
    completed = _run_process([sys.executable, "-c", code], cwd=tmp_path)
    assert completed.returncode == 0
    assert completed.stdout.strip() == "localhost"
    assert "[" not in completed.stdout
