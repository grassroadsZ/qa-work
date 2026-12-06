"""模型 Key 配置：只存 instance/keys/ 下文件（0600）或环境变量。

- 绝不存库、不进日志；读取与展示一律经掩码或 ``qaw.core.redact``。
- 优先级：环境变量 ``QAW_MODEL_API_KEY``（回落 ``OPENAI_API_KEY``）
  高于 Key 文件；文件默认名为 ``model.key``。
- 掩码格式示例：``sk-****1234``（前 3 位 + ``****`` + 后 4 位）。
"""

from __future__ import annotations

import os
from pathlib import Path

from qaw.config import WorkbenchConfig

DEFAULT_KEY_NAME = "model"
ENV_KEY_VARS = ("QAW_MODEL_API_KEY", "OPENAI_API_KEY")


def key_file_path(config: WorkbenchConfig, name: str = DEFAULT_KEY_NAME) -> Path:
    """Key 文件路径（文件名只允许安全字符，防止路径穿越）。"""
    safe = "".join(ch for ch in name if ch.isalnum() or ch in ("-", "_")) or DEFAULT_KEY_NAME
    return config.keys_dir / f"{safe}.key"


def mask_api_key(api_key: str | None) -> str:
    """掩码展示 Key；空 Key 返回空串，短 Key 全掩码。"""
    if not api_key:
        return ""
    key = str(api_key).strip()
    if len(key) <= 8:
        return "****"
    return f"{key[:3]}****{key[-4:]}"


def load_api_key(
    config: WorkbenchConfig,
    name: str = DEFAULT_KEY_NAME,
    env: dict[str, str] | None = None,
) -> str | None:
    """读 Key：先环境变量，后 Key 文件；都没有返回 None（不抛异常）。"""
    environ = os.environ if env is None else env
    for var in ENV_KEY_VARS:
        value = (environ.get(var) or "").strip()
        if value:
            return value
    path = key_file_path(config, name)
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return value or None


def key_source(
    config: WorkbenchConfig,
    name: str = DEFAULT_KEY_NAME,
    env: dict[str, str] | None = None,
) -> str | None:
    """Key 来源：``env`` / ``file`` / ``None``。"""
    environ = os.environ if env is None else env
    for var in ENV_KEY_VARS:
        if (environ.get(var) or "").strip():
            return "env"
    return "file" if key_file_path(config, name).is_file() else None


def key_status(
    config: WorkbenchConfig,
    name: str = DEFAULT_KEY_NAME,
    env: dict[str, str] | None = None,
) -> dict[str, str | bool | None]:
    """Key 配置状态（只含掩码，永不含明文）。"""
    api_key = load_api_key(config, name, env=env)
    return {
        "configured": api_key is not None,
        "source": key_source(config, name, env=env),
        "masked": mask_api_key(api_key) if api_key else None,
        "key_file": str(key_file_path(config, name)),
    }


def save_api_key(
    config: WorkbenchConfig,
    api_key: str,
    name: str = DEFAULT_KEY_NAME,
) -> Path:
    """把 Key 写进 instance/keys/ 下文件，权限 0600，目录 0700。

    调用方不得记录 ``api_key`` 明文；返回值只是路径。
    """
    key = str(api_key).strip()
    if not key:
        raise ValueError("模型 Key 不能为空")
    config.ensure_dirs()
    path = key_file_path(config, name)
    path.write_text(key + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path
