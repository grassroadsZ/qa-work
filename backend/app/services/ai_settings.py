from __future__ import annotations
"""Magpie 网关配置（设置页）：界面配置存平台数据库，优先级 界面 > 环境变量 > config.yaml。

api_key 复用敏感配置加密逻辑（环境变量密钥优先，未设置自动生成
data/.secret_key 600 权限密钥，永不明文入库）；对外只回脱敏掩码。
timeout_seconds 为单次模型调用超时（秒），同走界面 > 环境变量 > config.yaml。
"""
import json

from ..config import settings
from ..db import SessionLocal
from ..models import PlatformSetting
from . import apifox

_FIELDS = ("base_url", "api_key", "model", "reviewer_model")
_KEYS = {"base_url": "ai.base_url", "api_key": "ai.api_key_enc",
         "model": "ai.model", "reviewer_model": "ai.reviewer_model",
         "timeout_seconds": "ai.timeout_seconds"}
DEFAULT_TIMEOUT_SECONDS = 600
TIMEOUT_MIN, TIMEOUT_MAX = 10, 3600


def _parse_timeout(value) -> int | None:
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return None
    return n if TIMEOUT_MIN <= n <= TIMEOUT_MAX else None


def _ui_values() -> dict:
    """界面保存的配置（api_key 已解密）；表不存在/解密失败时按未配置处理并带 error。"""
    out = {f: "" for f in _FIELDS}
    out["timeout_seconds"] = ""
    try:
        with SessionLocal() as db:
            rows = {r.key: r.value for r in db.query(PlatformSetting)
                    .filter(PlatformSetting.key.in_(_KEYS.values())).all()}
    except Exception:
        return out
    for f in _FIELDS:
        raw = rows.get(_KEYS[f]) or ""
        if f == "api_key" and raw:
            try:
                raw = apifox.decrypt_password(raw)
            except Exception:
                raw = ""
        out[f] = raw
    out["timeout_seconds"] = rows.get(_KEYS["timeout_seconds"]) or ""
    return out


def effective_config() -> dict:
    """当前生效配置 + 每字段来源（ui/env/config_yaml/空）。"""
    ui = _ui_values()
    cfg, sources = {}, {}
    for f in _FIELDS:
        if ui[f]:
            cfg[f], sources[f] = ui[f], "ui"
        elif settings.ai_env[f]:
            cfg[f], sources[f] = settings.ai_env[f], "env"
        elif settings.ai_yaml[f]:
            cfg[f], sources[f] = settings.ai_yaml[f], "config_yaml"
        else:
            cfg[f], sources[f] = "", ""
    timeout = _parse_timeout(ui.get("timeout_seconds"))
    timeout_source = "ui" if timeout else ""
    if not timeout:
        timeout = _parse_timeout(settings.ai_env.get("timeout_seconds"))
        timeout_source = "env" if timeout else ""
    if not timeout:
        timeout = _parse_timeout(settings.ai_yaml.get("timeout_seconds"))
        timeout_source = "config_yaml" if timeout else "default"
    cfg["timeout_seconds"] = timeout or DEFAULT_TIMEOUT_SECONDS
    sources["timeout_seconds"] = timeout_source
    cfg["sources"] = sources
    # 整体来源：任一字段来自界面即界面配置；三要素齐全才谈得上 real
    cfg["source"] = ("ui" if "ui" in sources.values() else
                     "env" if "env" in sources.values() else
                     "config_yaml" if "config_yaml" in sources.values() else "mock")
    return cfg


def mask_key(key: str) -> str:
    if not key:
        return ""
    return f"{key[:3]}***{key[-4:]}" if len(key) > 8 else "***"


def public_config(ai_mode: str) -> dict:
    cfg = effective_config()
    ui = _ui_values()
    return {
        "base_url": cfg["base_url"], "model": cfg["model"],
        "reviewer_model": cfg["reviewer_model"],
        "api_key_set": bool(cfg["api_key"]), "api_key_masked": mask_key(cfg["api_key"]),
        "source": cfg["source"], "sources": cfg["sources"], "ai_mode": ai_mode,
        "timeout_seconds": cfg["timeout_seconds"],
        "agents": agents_public(),
        "ui_configured": any(ui.values()) or bool(_agent_overrides_raw()),
        "secret_key_configured": True,
        "secret_key_source": apifox.secret_key_source(),
        "secret_key_note": apifox.secret_key_note(),
        "warning": "",
    }


def save_config(base_url: str, api_key: str, model: str, reviewer_model: str,
                timeout_seconds: int | None = None) -> None:
    """保存界面配置；api_key 传空保留原值，timeout_seconds 传 None 保留原值。"""
    values = {"ai.base_url": (base_url or "").strip().rstrip("/"),
              "ai.model": (model or "").strip(),
              "ai.reviewer_model": (reviewer_model or "").strip()}
    if timeout_seconds is not None:
        parsed = _parse_timeout(timeout_seconds)
        if parsed is None:
            raise ValueError(f"模型调用超时须为 {TIMEOUT_MIN}-{TIMEOUT_MAX} 秒")
        values[_KEYS["timeout_seconds"]] = str(parsed)
    if api_key:
        values["ai.api_key_enc"] = apifox.encrypt_password(api_key.strip())
    with SessionLocal() as db:
        for k, v in values.items():
            row = db.get(PlatformSetting, k)
            if row:
                row.value = v
            else:
                db.add(PlatformSetting(key=k, value=v))
        db.commit()


def clear_config() -> None:
    """删除界面配置，恢复到环境变量/config.yaml（都没有即 mock）。"""
    with SessionLocal() as db:
        db.query(PlatformSetting).filter(
            PlatformSetting.key.in_([*_KEYS.values(), _AGENTS_KEY])).delete(synchronize_session=False)
        db.commit()


# ---------- 每 Agent 模型覆盖（默认继承全局，reviewer 默认继承审稿模型） ----------
# 意图分流是后端状态机规则，不是 Agent，不在此列
AGENTS = [
    {"key": "requirement_analyst", "name": "需求分析", "duty": "读需求+历史需求+知识库，拆业务规则、列待确认项，输出功能用例生成计划", "role": "model"},
    {"key": "api_planner", "name": "接口规划", "duty": "根据功能用例查接口库，规划要用哪些接口、缺什么，输出接口用例生成计划", "role": "model"},
    {"key": "fc_writer", "name": "功能用例 writer", "duty": "根据需求规则生成/修订功能用例草案", "role": "model"},
    {"key": "fc_reviewer", "name": "功能用例 reviewer", "duty": "独立审稿功能用例：冗余、逻辑、覆盖缺口", "role": "reviewer"},
    {"key": "ac_writer", "name": "接口用例 writer", "duty": "根据功能用例+接口库生成/修订接口用例草案", "role": "model"},
    {"key": "ac_reviewer", "name": "接口用例 reviewer", "duty": "独立审稿接口用例：断言强度、假覆盖、编造字段", "role": "reviewer"},
    {"key": "change_sync", "name": "变更同步", "duty": "接口库/功能用例变更后最小修订受影响的接口用例", "role": "model"},
    {"key": "knowledge_qa", "name": "知识问答", "duty": "检索知识库与历史需求，带出处回答业务规则问题", "role": "model"},
    {"key": "knowledge_writer", "name": "知识 writer", "duty": "生成/修订知识条目草案，冲突标注不覆盖", "role": "model"},
    {"key": "task_agent", "name": "通用任务", "duty": "理解一句话任务、规划步骤、调度工具执行并汇总", "role": "model"},
    {"key": "failure_analyst", "name": "失败分析", "duty": "读脱敏执行报告，失败分流缺陷/用例问题/环境问题", "role": "model"},
]
_AGENTS_KEY = "ai.agents"


def _agent_overrides_raw() -> dict:
    try:
        with SessionLocal() as db:
            row = db.get(PlatformSetting, _AGENTS_KEY)
            return json.loads(row.value) if row and row.value else {}
    except Exception:
        return {}


def agent_config(key: str) -> dict:
    """某 Agent 生效配置：覆盖模型/网关/Key，未覆盖字段继承全局（reviewer 继承审稿模型）。"""
    cfg = effective_config()
    meta = next((a for a in AGENTS if a["key"] == key), {"role": "model"})
    default_model = (cfg["reviewer_model"] or cfg["model"]) if meta["role"] == "reviewer" else cfg["model"]
    ov = _agent_overrides_raw().get(key) or {}
    api_key = cfg["api_key"]
    if ov.get("api_key_enc"):
        try:
            api_key = apifox.decrypt_password(ov["api_key_enc"])
        except Exception:
            pass
    return {"model": ov.get("model") or default_model,
            "base_url": ov.get("base_url") or cfg["base_url"],
            "api_key": api_key, "timeout_seconds": cfg["timeout_seconds"],
            "overridden": bool(ov.get("model") or ov.get("base_url") or ov.get("api_key_enc"))}


def agents_public() -> list[dict]:
    cfg = effective_config()
    raw = _agent_overrides_raw()
    out = []
    for a in AGENTS:
        eff = agent_config(a["key"])
        ov = raw.get(a["key"]) or {}
        out.append({**a, "effective_model": eff["model"],
                    "override_model": ov.get("model", ""),
                    "override_base_url": ov.get("base_url", ""),
                    "override_api_key_set": bool(ov.get("api_key_enc")),
                    "overridden": eff["overridden"],
                    "inherits": "审稿模型" if a["role"] == "reviewer" and cfg["reviewer_model"] else "默认模型"})
    return out


def save_agent_overrides(agents: dict) -> None:
    """保存每 Agent 覆盖；某 Agent 三项全空 = 恢复默认；api_key 空 = 保留原覆盖 Key。"""
    raw = _agent_overrides_raw()
    valid = {a["key"] for a in AGENTS}
    for key, ov in (agents or {}).items():
        if key not in valid:
            continue
        ov = ov or {}
        model = (ov.get("model") or "").strip()
        base_url = (ov.get("base_url") or "").strip().rstrip("/")
        api_key = (ov.get("api_key") or "").strip()
        if not model and not base_url and not api_key and not ov.get("keep_api_key"):
            raw.pop(key, None)
            continue
        entry = {"model": model, "base_url": base_url}
        if api_key:
            entry["api_key_enc"] = apifox.encrypt_password(api_key)
        elif (raw.get(key) or {}).get("api_key_enc"):
            entry["api_key_enc"] = raw[key]["api_key_enc"]
        raw[key] = entry
    with SessionLocal() as db:
        row = db.get(PlatformSetting, _AGENTS_KEY)
        if row:
            row.value = json.dumps(raw, ensure_ascii=False)
        else:
            db.add(PlatformSetting(key=_AGENTS_KEY, value=json.dumps(raw, ensure_ascii=False)))
        db.commit()
