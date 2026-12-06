"""泳道 A 标准测试原语测试。"""

from __future__ import annotations

import re
from datetime import date

import httpx
import pytest

from qaw.core import REDACTED
from qaw.primitives import (
    HttpClient,
    assert_json_contains,
    assert_status,
    assert_success,
    fake_bank_card,
    fake_id_card,
    fake_mobile,
    fake_name,
    wait_until,
)


def _valid_id_card(value: str) -> bool:
    if not re.fullmatch(r"\d{17}[\dX]", value):
        return False
    weights = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
    checks = "10X98765432"
    return value[-1] == checks[sum(int(char) * weight for char, weight in zip(value[:17], weights)) % 11]


def _valid_luhn(value: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(value)):
        digit = int(char)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def test_faker_cn_generates_valid_compliant_values() -> None:
    for _ in range(20):
        id_card = fake_id_card()
        assert _valid_id_card(id_card)
        birth = date.fromisoformat(f"{id_card[6:10]}-{id_card[10:12]}-{id_card[12:14]}")
        assert date(1960, 1, 1) <= birth <= date(2005, 12, 31)

        mobile = fake_mobile()
        assert re.fullmatch(r"1[3-9]\d{9}", mobile)

        name = fake_name()
        assert re.fullmatch(r"[\u4e00-\u9fff]{2,3}", name)

        bank_card = fake_bank_card()
        assert len(bank_card) in {16, 19}
        assert bank_card.startswith("62")
        assert _valid_luhn(bank_card)


def test_wait_until_polls_until_accept_and_recovers_retryable_errors() -> None:
    attempts = {"value": 0}

    def probe() -> int:
        attempts["value"] += 1
        if attempts["value"] < 3:
            raise ValueError("temporary")
        return attempts["value"]

    result = wait_until(
        probe,
        timeout=0.5,
        interval=0.001,
        accept=lambda value: value >= 3,
        retry_exceptions=(ValueError,),
    )
    assert result == 3

    with pytest.raises(RuntimeError, match="fatal"):
        wait_until(
            lambda: (_ for _ in ()).throw(RuntimeError("fatal")),
            timeout=0.1,
            interval=0.001,
        )

    with pytest.raises(TimeoutError):
        wait_until(
            lambda: False,
            timeout=0.01,
            interval=0.002,
        )

    with pytest.raises(ValueError, match="timeout"):
        wait_until(lambda: True, timeout=-1)


def test_http_client_previews_are_redacted_and_assertions_work() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.content.decode("utf-8")
        return httpx.Response(
            200,
            json={
                "ok": True,
                "secret": "Bearer abc.def.ghi",
                "nested": {"id": 7},
            },
        )

    with HttpClient(
        "https://qa.local",
        headers={"Authorization": "Bearer abc.def.ghi"},
        transport=httpx.MockTransport(handler),
    ) as client:
        response = client.post("/orders", json={"sku": "S1"})
        assert seen["body"] == '{"sku":"S1"}'
        assert assert_status(response) is response
        assert assert_status(response, [200, 201]) is response
        assert assert_success(response) is response
        assert assert_json_contains(response, {"nested": {"id": 7}}) is response
        assert "abc.def.ghi" not in client.last_response_preview
        assert REDACTED in client.last_response_preview

        rejected = client.get("/rejected")
        assert rejected.status_code == 200

    def unauthorized(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="Bearer secret.token.value")

    with HttpClient("https://qa.local", transport=httpx.MockTransport(unauthorized)) as client:
        response = client.get("/private")
        with pytest.raises(AssertionError, match="401") as exc_info:
            assert_status(response, 200, "鉴权失败")
        assert "secret.token.value" not in str(exc_info.value)
        assert REDACTED in str(exc_info.value)
        with pytest.raises(AssertionError, match="JSON"):
            assert_json_contains(response, {"ok": True})
