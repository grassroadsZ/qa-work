from __future__ import annotations
"""敏感数据脱敏（§15/§16）：报告与 API 返回前统一过一遍。

字段名黑名单（password/token/authorization/secret/api_key/身份证/银行卡等）
整值打码；普通字符串里的身份证号、银行卡号、Bearer token 用正则打码。
`${ENV_XXX}` 环境变量引用本身不是密钥，保留可见，方便核对配置。
"""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

MASK = "***"
_SENSITIVE = ("password", "passwd", "pwd", "token", "authorization", "secret",
              "api_key", "apikey", "access_key", "private_key", "credential",
              "id_card", "idcard", "identity_card", "bank_card", "card_no",
              "card_number", "session_id", "cookie")
_ENV_REF = re.compile(r"^\$\{ENV_[A-Za-z0-9_]+\}$")
_ID_CARD = re.compile(r"(?<!\d)\d{17}[\dXx](?![\dXx])")
_BANK_CARD = re.compile(r"(?<![\d.])(?:\d[ -]?){15,18}\d(?![\d.])")
_BEARER = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{6,}")
_SK_KEY = re.compile(r"\bsk-[A-Za-z0-9._\-]{6,}")  # OpenAI 形态 API Key 裸出现也打码
_KV_SECRET = re.compile(r"(?i)\b(password|passwd|pwd|token|secret|api[_-]?key|auth|session|cookie)\b(\s*[:=]\s*)[^\s,;\"']+")


def is_sensitive_key(key) -> bool:
    k = str(key or "").lower().replace("-", "_")
    if k.endswith("_path") or k in ("header_name", "header_prefix"):
        return False  # token_path 是提取路径配置，不是密钥本身
    if k in ("api_key", "api_keys"):
        return False  # 本平台 api_key 是接口标识（服务+方法+路径），不是凭据；X-Api-Key 等仍打码
    parts = set(k.split("_"))
    if parts & {"auth", "session"}:  # X-Custom-Auth / session 字段；author 不误伤
        return True
    return any(s in k for s in _SENSITIVE)


def mask_text(text: str) -> str:
    if not isinstance(text, str):
        return text
    if _ENV_REF.match(text.strip()):
        return text
    text = _SK_KEY.sub(MASK, _BEARER.sub(r"\1" + MASK, text))
    text = _KV_SECRET.sub(lambda m: m.group(1) + m.group(2) + MASK, text)
    text = _ID_CARD.sub(lambda m: m.group(0)[:4] + "********" + m.group(0)[-4:], text)

    def _bank(m):
        digits = re.sub(r"\D", "", m.group(0))
        if not 16 <= len(digits) <= 19:
            return m.group(0)
        return digits[:4] + "********" + digits[-4:]

    return _BANK_CARD.sub(_bank, text)


def mask_value(value, key=None):
    """递归脱敏 dict/list/str。key 命中黑名单时整值打码（ENV 引用除外）。"""
    if is_sensitive_key(key):
        if isinstance(value, str) and _ENV_REF.match(value.strip()):
            return value
        return MASK if value not in (None, "") else value
    if isinstance(value, dict):
        return {k: (MASK if str(k).lower() == "code" and isinstance(v, str)
                    and len(v) >= 12 else mask_value(v, k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask_value(v) for v in value]
    if isinstance(value, str):
        if key in ("message", "description"):  # 排查信息里的长数字别当银行卡打码
            return _KV_SECRET.sub(lambda m: m.group(1) + m.group(2) + MASK,
                                  _BEARER.sub(r"\1" + MASK, value))
        return mask_text(value)
    return value


def mask_url(url):
    """webhook 等 URL：query 里的 token/key/secret 参数打码。"""
    if not url:
        return url
    try:
        parts = urlsplit(str(url))
        query = [(k, MASK if is_sensitive_key(k) or k.lower() in ("key", "sign", "signature", "code", "auth", "session") else v)
                 for k, v in parse_qsl(parts.query, keep_blank_values=True)]
        netloc = parts.netloc
        if parts.password:
            userinfo = parts.username or ""
            host = parts.hostname or ""
            if parts.port:
                host += f":{parts.port}"
            netloc = f"{userinfo}:{MASK}@{host}"
        return urlunsplit(parts._replace(netloc=netloc, query=urlencode(query)))
    except ValueError:
        return mask_text(str(url))
