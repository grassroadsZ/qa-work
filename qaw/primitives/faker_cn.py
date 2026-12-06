"""合规中国测试数据生成器。"""

from __future__ import annotations

import random
from datetime import date

_SURNAMES = (
    "赵",
    "钱",
    "孙",
    "李",
    "周",
    "吴",
    "郑",
    "王",
    "冯",
    "陈",
    "褚",
    "卫",
    "蒋",
    "沈",
    "韩",
    "杨",
    "朱",
    "秦",
    "尤",
    "许",
    "何",
    "吕",
    "施",
    "张",
    "孔",
    "曹",
    "严",
    "华",
    "金",
    "魏",
    "陶",
    "姜",
)
_GIVEN_CHARS = (
    "伟",
    "芳",
    "娜",
    "敏",
    "静",
    "丽",
    "强",
    "磊",
    "军",
    "洋",
    "勇",
    "艳",
    "杰",
    "娟",
    "涛",
    "明",
    "超",
    "秀",
    "霞",
    "平",
    "刚",
    "桂",
    "文",
    "辉",
    "晨",
    "宁",
    "佳",
    "欣",
    "宇",
    "涵",
)
_MOBILE_PREFIXES = (
    "130",
    "131",
    "132",
    "133",
    "135",
    "136",
    "137",
    "138",
    "139",
    "150",
    "151",
    "152",
    "155",
    "156",
    "157",
    "158",
    "159",
    "166",
    "177",
    "180",
    "181",
    "182",
    "183",
    "185",
    "186",
    "187",
    "188",
    "189",
    "199",
)
_AREA_CODES = (
    "110101",
    "110105",
    "310101",
    "310104",
    "440106",
    "440305",
    "510107",
    "330106",
    "320102",
    "420102",
    "610113",
    "370202",
)
_BANK_PREFIXES = ("622202", "622848", "621226", "622588", "622622", "621700")
_ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
_ID_CHECK_CODES = "10X98765432"


def _luhn_check_digit(body: str) -> str:
    total = 0
    for index, char in enumerate(reversed(body)):
        digit = int(char)
        if index % 2 == 0:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return str((10 - total % 10) % 10)


def generate_name() -> str:
    """生成随机中文姓名。"""
    given_length = random.choice((1, 2))
    given = "".join(random.choice(_GIVEN_CHARS) for _ in range(given_length))
    return f"{random.choice(_SURNAMES)}{given}"


def generate_mobile() -> str:
    """生成格式合法的 11 位中国手机号。"""
    prefix = random.choice(_MOBILE_PREFIXES)
    return f"{prefix}{random.randint(0, 99_999_999):08d}"


def generate_id_card() -> str:
    """生成带合法 GB 11643 校验码的 18 位身份证号。"""
    area_code = random.choice(_AREA_CODES)
    birth = date.fromordinal(
        random.randint(
            date(1960, 1, 1).toordinal(),
            date(2005, 12, 31).toordinal(),
        )
    )
    sequence = f"{random.randint(1, 999):03d}"
    body = f"{area_code}{birth:%Y%m%d}{sequence}"
    check = _ID_CHECK_CODES[sum(int(char) * weight for char, weight in zip(body, _ID_WEIGHTS)) % 11]
    return f"{body}{check}"


def generate_bank_card() -> str:
    """生成 Luhn 校验合法的中国银联测试卡号。"""
    total_length = random.choice((16, 19))
    prefix = random.choice(_BANK_PREFIXES)
    body = prefix + "".join(str(random.randint(0, 9)) for _ in range(total_length - len(prefix) - 1))
    return f"{body}{_luhn_check_digit(body)}"


def fake_name() -> str:
    """生成随机中文姓名。"""
    return generate_name()


def fake_mobile() -> str:
    """生成格式合法的手机号。"""
    return generate_mobile()


def fake_phone() -> str:
    """生成格式合法的手机号。"""
    return generate_mobile()


def fake_id_card() -> str:
    """生成带合法校验码的身份证号。"""
    return generate_id_card()


def fake_bank_card() -> str:
    """生成 Luhn 校验合法的银行卡号。"""
    return generate_bank_card()
