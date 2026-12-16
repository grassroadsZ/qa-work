from __future__ import annotations
"""设置页 API：Magpie 网关配置界面化（查看脱敏/保存热生效/删除恢复/测试连接）。"""
import time

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..services import ai, ai_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


class AiConfigIn(BaseModel):
    base_url: str = ""
    api_key: str = ""  # 留空 = 不改原值
    model: str = ""
    reviewer_model: str = ""
    timeout_seconds: int | None = None  # 单次模型调用超时（秒），None=不改
    agents: dict | None = None  # {agent_key: {model, base_url, api_key}}，全空恢复默认


@router.get("/ai")
def get_ai():
    return ai_settings.public_config(ai.ai_mode())


@router.put("/ai")
def put_ai(body: AiConfigIn):
    base_url = body.base_url.strip().rstrip("/")
    if base_url and not base_url.startswith(("http://", "https://")):
        raise HTTPException(422, "网关地址必须是 http(s) 地址，如 http://127.0.0.1:8080/v1")
    for key, ov in (body.agents or {}).items():
        url = ((ov or {}).get("base_url") or "").strip()
        if url and not url.startswith(("http://", "https://")):
            raise HTTPException(422, f"Agent {key} 的网关地址必须是 http(s) 地址")
    if body.timeout_seconds is not None and not (
            ai_settings.TIMEOUT_MIN <= body.timeout_seconds <= ai_settings.TIMEOUT_MAX):
        raise HTTPException(422, f"模型调用超时须为 {ai_settings.TIMEOUT_MIN}-"
                            f"{ai_settings.TIMEOUT_MAX} 秒")
    ai_settings.save_config(base_url, body.api_key, body.model, body.reviewer_model,
                            timeout_seconds=body.timeout_seconds)
    if body.agents is not None:
        ai_settings.save_agent_overrides(body.agents)
    ai.init_sdk()  # 热生效，不重启
    return ai_settings.public_config(ai.ai_mode())


@router.delete("/ai")
def delete_ai():
    ai_settings.clear_config()
    ai.init_sdk()
    return ai_settings.public_config(ai.ai_mode())


def _scrub(text: str, *keys: str) -> str:
    import re
    for k in keys:
        if k:
            text = text.replace(k, "***")
    # 网关错误体可能回显真 key，通用模式再扫一遍
    text = re.sub(r"(?i)(bearer\s+|api[_-]?key[\"'=:\s]+|sk-)[A-Za-z0-9._\-]{6,}", r"\1***", text)
    text = re.sub(r"(?i)[A-Za-z0-9._\-]*key[A-Za-z0-9._\-]*\d[A-Za-z0-9._\-]*", "***", text)
    return text


@router.post("/ai/test")
async def test_ai(body: AiConfigIn):
    """用表单值测连接（未保存也可测）；api_key 留空用当前生效配置的 key。"""
    cfg = ai_settings.effective_config()
    base_url = (body.base_url.strip().rstrip("/") or cfg["base_url"]).rstrip("/")
    key = body.api_key.strip() or cfg['api_key']
    model = body.model.strip() or cfg["model"]
    if not base_url:
        return {"ok": False, "error": "未填网关地址", "models": [], "latency_ms": 0}
    if not base_url.startswith(("http://", "https://")):
        return {"ok": False, "error": "网关地址必须是 http(s) 地址", "models": [], "latency_ms": 0}
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    candidates = [f"{base_url}/models"] if base_url.endswith("/v1") else \
        [f"{base_url}/v1/models", f"{base_url}/models"]
    started = time.monotonic()
    last_error = ""
    timed_out = False
    # 先走系统代理（公司网络/出站代理环境），失败再直连；两者都试。
    # 建连超时 5s、总超时 8s：地址填错/网关没起时快速失败，不让用户干等
    for trust_env in (True, False):
     async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=5.0),
                                  trust_env=trust_env) as client:
        for url in candidates:
            try:
                resp = await client.get(url, headers=headers)
            except Exception as e:  # 含代理环境变量解析失败等非 HTTPError
                raw = _scrub(str(e) or type(e).__name__, key, cfg['api_key'])
                hint = ("连不上这个地址，检查网关是否启动、地址和端口是否正确（地址要写到 /v1）"
                        if any(w in raw.lower() for w in ("connection", "connect", "timeout", "timed out"))
                        else "检查网关地址、API Key 和模型名")
                last_error = f"{hint}（原始错误：{raw}）"
                if isinstance(e, httpx.TimeoutException):
                    timed_out = True
                    break  # 已等满超时，换代理/直连再等一轮没有意义
                continue
            latency = int((time.monotonic() - started) * 1000)
            if resp.status_code == 200:
                try:
                    data = resp.json().get("data") or []
                    models = [str(m.get("id")) for m in data if isinstance(m, dict) and m.get("id")]
                except Exception:
                    models = []
                return {"ok": True, "error": "", "models": models, "latency_ms": latency,
                        "model_available": (model in models) if model and models else None}
            last_error = f"网关返回 HTTP {resp.status_code}: {_scrub(resp.text[:300], key, cfg['api_key'])}"
            if resp.status_code in (401, 403):
                break  # 认证失败换路径也没用
     if timed_out:
        break
    return {"ok": False, "error": last_error or "连接失败", "models": [],
            "latency_ms": int((time.monotonic() - started) * 1000)}
