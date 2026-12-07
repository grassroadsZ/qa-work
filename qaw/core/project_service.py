"""项目注册与配置读取服务。"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from qaw.core.errors import NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.models import (
    DiscoveryConfig,
    EnvironmentConfig,
    GateConfig,
    ProjectConfig,
    ProjectOut,
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _project_from_row(row: sqlite3.Row) -> ProjectOut:
    config = project_config_from_row(row)
    return ProjectOut(
        id=row["id"],
        name=row["name"],
        root_path=row["root_path"],
        adapter_type=row["adapter_type"],
        config=config,
        last_synced_at=row["last_synced_at"],
        created_at=row["created_at"],
    )


def project_config_from_row(row: Any) -> ProjectConfig:
    """把 projects.config_json 解析成统一的 ProjectConfig。"""
    try:
        raw = json.loads(row["config_json"] or "{}")
        if isinstance(raw, dict) and "project" in raw:
            payload = {
                **raw.get("project", {}),
                "discovery": raw.get("discovery", {}),
                "environments": raw.get("environments", {}),
                "gates": raw.get("gates", {}),
            }
        else:
            payload = raw
        return ProjectConfig.model_validate(payload)
    except (KeyError, TypeError, ValueError) as exc:
        try:
            project_id = row["id"]
        except (KeyError, TypeError):
            project_id = "未知项目"
        raise QawError(
            VALIDATION_ERROR,
            f"项目配置解析失败: {project_id}",
            {"error": str(exc)},
        ) from exc


def _validation_message(exc: ValidationError) -> str:
    parts = []
    for item in exc.errors(include_url=False):
        location = ".".join(str(value) for value in item.get("loc", ()))
        message = item.get("msg", "配置值无效")
        parts.append(f"{location}: {message}" if location else str(message))
    return "；".join(parts)


def _load_config_file(
    config_path: Path,
    adapter_type: str | None,
) -> ProjectConfig:
    """读取并校验一份 .qaw/project.yaml，返回 ProjectConfig。"""
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"项目配置文件读取失败: {config_path}",
            {"error": str(exc)},
        ) from exc
    if not isinstance(raw, dict):
        raise QawError(VALIDATION_ERROR, "项目配置文件必须为 YAML 对象")
    project_raw = raw.get("project")
    if not isinstance(project_raw, dict):
        raise QawError(VALIDATION_ERROR, "项目配置缺少 project 段")

    payload = {
        **project_raw,
        "adapter": adapter_type or project_raw.get("adapter", "generic_pytest"),
        "discovery": raw.get("discovery", {}),
        "environments": raw.get("environments", {}),
        "gates": raw.get("gates", {}),
    }
    try:
        return ProjectConfig.model_validate(payload)
    except ValidationError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"项目配置校验失败: {_validation_message(exc)}",
            {"errors": [str(error) for error in exc.errors(include_url=False)]},
        ) from exc


def _infer_case_dirs(root: Path) -> list[str]:
    """按目录里实际存在的测试目录推断用例扫描目录。"""
    if (root / "tests").is_dir():
        return ["tests"]
    if (root / "test").is_dir():
        return ["test"]
    return ["tests"]


def _default_config_yaml_text(config: ProjectConfig) -> str:
    """把默认配置序列化为 .qaw/project.yaml 文本（与脚手架同格式）。"""
    payload = {
        "project": {
            "id": config.id,
            "name": config.name,
            "adapter": config.adapter,
            "python_bin": config.python_bin,
        },
        "discovery": {
            "case_dirs": config.discovery.case_dirs,
            "capability_dirs": config.discovery.capability_dirs,
            "recipe_dirs": config.discovery.recipe_dirs,
            "catalog_file": config.discovery.catalog_file,
        },
        "environments": {
            name: {
                "pytest_args": env.pytest_args,
                "default_exclude_markers": env.default_exclude_markers,
                "parallel_args": env.parallel_args,
                "allow_write": env.allow_write,
            }
            for name, env in config.environments.items()
        },
        "gates": {
            "ruff_enabled": config.gates.ruff_enabled,
            "collect_only": config.gates.collect_only,
            "forbid_raw_sleep": config.gates.forbid_raw_sleep,
            "require_docstring_title": config.gates.require_docstring_title,
            "require_assertion": config.gates.require_assertion,
        },
    }
    return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)


def _auto_generate_default_config(
    root: Path,
    config_path: Path,
    adapter_type: str | None,
) -> ProjectConfig:
    """为缺配置文件的普通 pytest 仓库写入默认配置，并写完即验。

    只在配置文件不存在时调用，绝不覆盖已有文件；写入后用同一份读取
    逻辑重新读回校验，读不回即报错，不静默失败。
    """
    from qaw.adapters.builtin_scaffold import slugify

    config = ProjectConfig(
        id=slugify(root.name),
        name=root.name,
        adapter=adapter_type or "generic_pytest",
        python_bin=sys.executable,
        discovery=DiscoveryConfig(
            case_dirs=_infer_case_dirs(root),
            capability_dirs=["services"] if (root / "services").is_dir() else [],
            recipe_dirs=[".qaw/recipes"],
            catalog_file=None,
        ),
        environments={"test": EnvironmentConfig(allow_write=True)},
        gates=GateConfig(),
    )
    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(_default_config_yaml_text(config), encoding="utf-8")
    except OSError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"无法写入默认项目配置: {config_path}，请检查目录写权限",
            {"error": str(exc)},
        ) from exc
    # 写完即验：生成的文件必须能被同一份读取逻辑读回。
    return _load_config_file(config_path, adapter_type)


def _register_project(
    conn: sqlite3.Connection,
    root_path: str,
    adapter_type: str | None = None,
) -> tuple[ProjectOut, bool]:
    """注册实现：返回 (项目, 配置是否本次自动生成)。"""
    root = Path(root_path).expanduser().resolve()
    if not root.is_dir():
        raise QawError(VALIDATION_ERROR, f"项目路径不存在或不是目录: {root}")
    config_path = root / ".qaw" / "project.yaml"
    auto_generated = False
    if config_path.is_file():
        config = _load_config_file(config_path, adapter_type)
    elif adapter_type == "testframework":
        from qaw.adapters.plugins.testframework import default_project_config

        config = default_project_config()
    elif adapter_type == "builtin_scaffold":
        from qaw.adapters.builtin_scaffold import default_project_config, slugify

        config = default_project_config(slugify(root.name), root.name)
    else:
        config = _auto_generate_default_config(root, config_path, adapter_type)
        auto_generated = True

    created_at = _now()
    with conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, name, root_path, adapter_type, config_json, last_synced_at, created_at
            ) VALUES (?, ?, ?, ?, ?, NULL, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                root_path = excluded.root_path,
                adapter_type = excluded.adapter_type,
                config_json = excluded.config_json
            """,
            (
                config.id,
                config.name,
                str(root),
                config.adapter,
                config.model_dump_json(),
                created_at,
            ),
        )
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (config.id,)).fetchone()
    return _project_from_row(row), auto_generated


def register_project(
    conn: sqlite3.Connection,
    root_path: str,
    adapter_type: str | None = None,
) -> ProjectOut:
    """注册或刷新挂载项目配置（读取 .qaw/project.yaml 并持久化）。

    缺配置文件时自动生成默认配置并写入 .qaw/project.yaml（见
    ``register_project_with_notice``）；已有配置文件时行为不变。
    """
    project, _ = _register_project(conn, root_path, adapter_type)
    return project


def register_project_with_notice(
    conn: sqlite3.Connection,
    root_path: str,
    adapter_type: str | None = None,
) -> tuple[ProjectOut, bool]:
    """与 ``register_project`` 相同，额外返回配置是否本次自动生成。"""
    return _register_project(conn, root_path, adapter_type)


def init_scaffold_project(
    conn: sqlite3.Connection,
    root_path: str,
    *,
    project_id: str | None = None,
    name: str | None = None,
) -> ProjectOut:
    """为空目录一键初始化 builtin_scaffold 脚手架并挂载为项目。

    只在目标目录内写新文件（见 ``create_scaffold``）；目录已有
    ``.qaw/project.yaml`` 时拒绝，避免覆盖已有项目。
    """
    from qaw.adapters.builtin_scaffold import create_scaffold, default_project_config, slugify

    root = Path(root_path).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    if not root.is_dir():
        raise QawError(VALIDATION_ERROR, f"项目路径不是目录: {root}")
    clean_id = slugify(project_id.strip()) if project_id and project_id.strip() else slugify(root.name)
    config = default_project_config(clean_id, (name or root.name).strip() or root.name)
    create_scaffold(root, config)
    return register_project(conn, str(root))


def list_projects(conn: sqlite3.Connection) -> list[ProjectOut]:
    """列出全部已挂载项目。"""
    rows = conn.execute(
        "SELECT * FROM projects ORDER BY created_at, id",
    ).fetchall()
    return [_project_from_row(row) for row in rows]


def get_project(conn: sqlite3.Connection, project_id: str) -> ProjectOut:
    """按 project_id 获取项目详情，不存在时抛出 QawError(NOT_FOUND)。"""
    row = conn.execute(
        "SELECT * FROM projects WHERE id = ?",
        (project_id,),
    ).fetchone()
    if row is None:
        raise QawError(
            NOT_FOUND,
            f"项目不存在: {project_id}",
            {"project_id": project_id},
        )
    return _project_from_row(row)
