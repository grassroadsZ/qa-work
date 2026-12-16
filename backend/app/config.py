from __future__ import annotations
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
_cfg_file = ROOT / "config.yaml"
_cfg = yaml.safe_load(_cfg_file.read_text(encoding="utf-8")) if _cfg_file.exists() else {}


def _get(path, default):
    cur = _cfg
    for k in path.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


class Settings:
    host = os.environ.get("QA_WORK_HOST", _get("server.host", "127.0.0.1"))
    port = int(os.environ.get("QA_WORK_PORT", _get("server.port", 8000)))
    data_dir = Path(os.environ.get("QA_WORK_DATA_DIR", _get("data_dir", str(ROOT / "data"))))
    # 敏感配置加密密钥：环境变量优先，未设置时自动生成 data/.secret_key（600），见 services/apifox
    secret_key = os.environ.get("QA_WORK_SECRET_KEY", "")
    # AI 配置分来源保存：界面配置（数据库）> 环境变量 > config.yaml，见 services/ai_settings
    ai_env = {"base_url": os.environ.get("MAGPIE_BASE_URL", ""),
              "api_key": os.environ.get("MAGPIE_API_KEY", ""),
              "model": os.environ.get("MAGPIE_MODEL", ""),
              "reviewer_model": os.environ.get("MAGPIE_REVIEWER_MODEL", ""),
              "timeout_seconds": os.environ.get("MAGPIE_TIMEOUT_SECONDS", "")}
    ai_yaml = {"base_url": _get("ai.base_url", "") or "",
               "api_key": _get("ai.api_key", "") or "",
               "model": _get("ai.model", "") or "",
               "reviewer_model": _get("ai.reviewer_model", "") or "",
               "timeout_seconds": _get("ai.timeout_seconds", "") or ""}
    ai_base_url = ai_env["base_url"] or ai_yaml["base_url"]
    ai_api_key = ai_env["api_key"] or ai_yaml["api_key"]
    ai_model = ai_env["model"] or ai_yaml["model"]
    # M6 上下文组装预算（字符）：本轮需求>@引用>知识检索>历史需求，超限从低优先级截断
    context_budget_chars = int(os.environ.get("QA_WORK_CONTEXT_BUDGET", _get("context.budget_chars", 12000)))
    ai_reviewer_model = ai_env["reviewer_model"] or ai_yaml["reviewer_model"]


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
(settings.data_dir / "reports").mkdir(exist_ok=True)
(settings.data_dir / "backups").mkdir(exist_ok=True)
