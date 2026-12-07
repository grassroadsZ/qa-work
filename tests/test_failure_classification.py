"""失败归因分类的回归测试。

背景：JUnit 失败文本后半段是用例源码，源码里的 ``timeout=15`` 会被
环境阻塞关键词子串匹配误判，导致普通断言失败被归类为 env_block。
修复后，环境阻塞关键词只看异常消息首行。
"""

from __future__ import annotations

from qaw.core.defect_service import _infer_category
from qaw.core.worker import _failure_kind
from qaw.models import RunCaseResultOut

DEMO_ASSERT_TEXT = (
    "AssertionError: assert '不存在的宠物' in ['Cachorrinho do Guichard', ...]\n"
    "    def test_find_pet_with_wrong_name_fails():\n"
    '        resp = httpx.get(f"{BASE_URL}/pet/findByStatus", params={"status": "available"}, timeout=15)\n'
    "        assert resp.status_code == 200\n"
)


def test_failure_kind_assertion_with_timeout_param_is_not_env_block():
    assert _failure_kind(DEMO_ASSERT_TEXT) == "assertion_fail"


def test_failure_kind_connection_error_is_env_block():
    assert _failure_kind("httpx.ConnectError: [Errno 111] Connection refused") == "env_block"


def test_failure_kind_timeout_is_env_block():
    assert _failure_kind("httpx.ReadTimeout: timed out") == "env_block"


def test_failure_kind_empty_text_is_unknown():
    assert _failure_kind("") == "unknown"


def _case(failure_kind, error_summary):
    return RunCaseResultOut(
        nodeid="tests/test_x.py::test_y",
        outcome="failed",
        duration_ms=10,
        failure_kind=failure_kind,
        error_summary=error_summary,
    )


def test_infer_category_assertion_with_timeout_param_is_bug():
    assert _infer_category(_case("assertion_fail", DEMO_ASSERT_TEXT)) == "bug"


def test_infer_category_connection_refused_is_env_block():
    assert _infer_category(_case("env_block", "connection refused")) == "env_block"
